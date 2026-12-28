"""Record the lead's explicit decision against the same snapshot used for admission."""

import re
from pathlib import Path

from . import transaction
from .acceptance import analysis_for
from .execution import checkpoint
from .state import StateError
from .storage import _regular
from .trace import _visible_lines


def _recorded(record, line, task, version):
    lines = record.splitlines()
    for number, text in _visible_lines(record, prose=True, inline_placeholder="`…`", skip_indented=True):
        if lines[number-1] == line and re.fullmatch(rf"Verified {re.escape(task)}: {version} .+\S", text):
            return True
    return False


def complete(reader, args):
    root = reader.project.planning
    change, task = args["change"], args["task"]
    build, proof = args.get("build"), args["evidence"]
    if (args["decision"] != "verified" or proof.strip() != proof or not 2 <= len(proof) <= 1024
            or len(proof.splitlines()) != 1 or not proof.isprintable()
            or any(token in proof for token in ("<", ">", "TBD", "\x00"))):
        raise ValueError("Укажите подтверждённое основание в одной строке")
    with transaction.writing(root):
        selection, analyses = reader._selection(change, build)
        analysis = analyses.get(change) or analysis_for(reader.project.read(change), reader.project)
        state = analysis.state
        cp = checkpoint(state, task)
        if not cp or analysis.version != args["revision"]:
            raise StateError("Сверьте задачу и редакцию плана")
        review_name = f"openspec/changes/{change}/acceptance/spec-review.md"
        review = _regular(root, review_name).read_bytes()
        line = f"Verified {task}: {analysis.version} {proof}"
        record = review.decode()
        if cp["done"]:
            if not _recorded(record, line, task, analysis.version):
                raise StateError("Задача уже отмечена с другим основанием")
            state.check_current()
            return dict(complete=True, changed=[], task=task, already_done=True, authorized=False)
        gate = reader._action(state, change, "implement", task, task, build, selection, {},
                              analysis=analysis)
        if (task not in gate["candidates"] or gate["issues"] or gate.get("checkpoint") != cp
                or cp["source_revision"] != args["source_revision"]):
            raise StateError(f"Допуск или строка задачи изменились. Проверьте implement для {task}.")
        name = Path(cp["sourcePath"]).relative_to(root).as_posix()
        before = _regular(root, name).read_bytes()
        lines = before.decode().splitlines(keepends=True)
        index = cp["line"] - 1
        lines[index] = lines[index].replace("[ ]", "[x]", 1)
        newline = "\r\n" if b"\r\n" in review else "\n"
        updated = record + ("" if record.endswith("\n") else newline) + line + newline
        if not _recorded(updated, line, task, analysis.version):
            raise StateError("Свидетельство скрыто разметкой заключения")
        state.check_current()
        for other in analyses.values():
            other.state.check_current()
        result = transaction.commit_or_rollback(root, [
            (name, before, "".join(lines)), (review_name, review, updated)
        ])
        result.update(task=task, revision=analysis.version, authorized=False)
        try:
            selection, analyses = reader._selection(change, build)
            fresh = analyses.get(change) or analysis_for(reader.project.read(change), reader.project)
            current = fresh.state
            after = reader._action(current, change, "implement", None, None, build, selection, {},
                                   analysis=fresh)
            done = checkpoint(current, task)
            if (not done or not done["done"] or done["description"] != cp["description"]
                    or after["revision"] != analysis.version or not current.valid
                    or sum(t["done"] for t in current.apply["tasks"]) != 1 + sum(t["done"] for t in state.apply["tasks"])):
                raise StateError("Изменился пакет или результат отметки задачи")
            result.update(candidates=after["candidates"], progress=after["progress"],
                          issues=after["issues"], blockers=after["blockers"])
        except (ValueError, OSError) as exc:
            result.update(complete=False, recorded=True, issues=[str(exc)])
        return result

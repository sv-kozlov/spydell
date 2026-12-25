"""Small, source-linked views of an unranked backlog. Never select work."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations

from . import constraints, trace
from .discovery import _legacy_areas, _lines, _section
from .focus import HEADER, areas, overlaps, plan_line
from .task_metadata import dependencies, graph_description
from .graph import _START, analyze
from .readiness import assess
from .state import _BOX, task_paragraph


def _clip(text, limit):
    return text if len(text) <= limit else text[:limit] + "…"


def _terms(text):
    # Prefix matching also covers common inflections. Used only for reading order.
    return {
        word[:5] for word in re.findall(r"\w{4,}", text.casefold().replace("ё", "е"))
    }


@dataclass(frozen=True)
class _Match:
    change: str
    source: str
    number: str
    scope: tuple
    outcome: set
    hits: set
    source_path: str = 'tasks.md'

    def rank(self, frequency):
        return (
            *self.scope,
            -len(self.outcome),
            -len(self.hits),
            sum(frequency[word] for word in self.hits),
        )


def _scope_words(text):
    # Keep product identifiers distinct even when their first five letters agree.
    return set(re.findall(r"[^\W_]{4,}", text.casefold().replace("ё", "е")))


def _task_terms(text):
    # Keep common genitive plurals (гостей / гость, статей / статью)
    # together without relaxing all words to a four-letter prefix.
    return _terms(re.sub(r"\b([а-яё]{4})ей\b", r"\1ь", text, flags=re.I))


def _passages(path, lines, terms, count, *, window=4):
    """Rank short contiguous windows, never bridge examples or hidden comments."""
    hits = []
    heading = ""
    for i, (n, line) in enumerate(lines):
        if line.startswith("#") or re.match(r"^- \*\*.*\d{4}-\d\d-\d\d", line):
            heading = _clip(line.split("** ", 1)[0].strip("# -*"), 90)
        if not line or line.startswith("#"):
            continue
        chunk = [line]
        for j, text in lines[i + 1 : i + window]:
            if (
                line.startswith("|")
                or j != n + len(chunk)
                or not text
                or text.startswith(("#", "- **", "|"))
            ):
                break
            chunk.append(text)
        # Rank the start of the passage and include the following outcome or caveat.
        score = len(terms & _terms(_clip(" ".join(chunk[:4]), 360)))
        if score:
            quote = _clip(" ".join(chunk), 520)
            label = f"[{heading}] " if heading and heading not in quote else ""
            hits.append((-score, n, n + len(chunk) - 1, label + quote))
    chosen = []
    for _, start, end, quote in sorted(hits):
        if any(start <= b and a <= end for a, b, _ in chosen):
            continue
        chosen.append((start, end, quote))
        if len(chosen) == count:
            break
    return [
        f"{path}:{a}–{b} {q}" if a != b else f"{path}:{a} {q}"
        for a, b, q in sorted(chosen)
    ]


_PREDECESSOR_ALIASES = {"Предпосылка": "Prerequisite", "Нужно": "Needed", "Граница": "Boundary"}


def _predecessors(lines, item):
    section = item["prerequisites"]
    if not section:
        return []
    start = int(section["source"].rsplit(":", 1)[1])
    rows = []
    table = False
    for n, line in lines:
        if n <= start:
            continue
        if line.startswith("#"):
            break
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not line.startswith("|"):
            table = False
            if line:
                rows.append(f"{n} {_clip(line, 215)}")
        elif [_PREDECESSOR_ALIASES.get(c, c) for c in cells[:3]] == ["Prerequisite", "Needed", "Boundary"]:
            table = True
        elif table and len(cells) == 4 and re.search(r"\w", cells[0]):
            rows.append(f"{n} {cells[0]} → {cells[2]} ({_clip(cells[3], 56)})")
    if rows:
        return rows[:10] + (["…"] if len(rows) > 10 else [])
    return [f"{start} {_clip(section['excerpt'], 220)}"]


def _backlog(directory, item, goal, matches, scopes, sources, plans):
    name = directory.name
    terms = _task_terms(goal)
    words = _scope_words(goal)
    positive = _task_terms(re.sub(r"\bбез\s+\w+", "", goal, flags=re.I))
    roots = item.get("declared") or item["initiatives"]
    package = _scope_words(" ".join(roots) if roots else name)
    report = {
        key: item[key]
        for key in ("declared", "epics", "conflicts", "archives", "issues")
        if item.get(key)
    }
    report["links"] = {k: v[0] for k, v in item["initiatives"].items()}
    report["open"] = f"{item['remaining']}/{item['total']}"
    if item["hold"]:
        return report
    proposal = sources.get(directory / "proposal.md", [])
    if requirements := _predecessors(proposal, item):
        report["proposal.md"] = requirements

    tasks = []
    context = {}
    all_lines = []
    for relative in item.get('task_files', ['tasks.md']):
        path = directory / relative
        lines = sources.get(path, [])
        all_lines.extend((relative, n, line) for n, line in lines)
        visible = dict(lines)
        contents = [visible.get(n, "") for n in range(1, max(visible, default=0) + 1)]
        initiative, epic = package, set()
        for n, text in lines:
            if heading := HEADER.fullmatch(plan_line(text)):
                title = _scope_words(heading[3] + " " + heading[4])
                if heading[2] == "Initiative":
                    initiative, epic = title, set()
                elif heading[2] == "Epic":
                    epic = title
            elif _BOX.match(text):
                context[relative, n] = (words & initiative, words & epic)
                done, description, _ = task_paragraph(contents, n)
                tasks.append({"sourcePath": relative, "line": n, "done": done, "description": description})
    headers = constraints.group_headers(directory, tasks)
    graph = analyze(tasks, headers=headers)
    if graph["issues"]:
        report.setdefault("issues", []).extend(graph["issues"])
        # A partial index is for finding evidence only. Keep the full diagnostics
        # and never pass this reduced graph to readiness, migration or execution.
        numbered = [t for t in tasks if _START.match(t["description"])]
        if len(numbered) != len(tasks):
            graph = analyze(numbered, headers=headers)
    if graph["unconfirmed"]:
        report["unconfirmed"] = graph["unconfirmed"]
    plans[name] = (tasks, graph, headers)
    opened = set()
    details = []
    for task in tasks:
        if task["done"]:
            continue
        text = task["description"]
        if not _START.match(text):
            continue
        number = text.split()[0]
        group = number.partition(".")[0]
        opened.add(group)
        source = f"{task['line']} {_clip(text, 115)}"
        initiative_hits, epic_hits = context[task['sourcePath'], task["line"]]
        # A product name in a review or a path is not a deliverable.
        subject = _task_terms(" ".join(initiative_hits))
        hits = (terms - subject) & _task_terms(text)
        if hits and not item["archives"] and not graph["issues"]:
            label = re.split(
                r"\b(?:проверка|проверки|qa|verification):", text, maxsplit=1, flags=re.I
            )[0]
            outcome = positive & hits & _task_terms(label)
            scope = (-len(initiative_hits), -len(epic_hits))
            matches.append(_Match(name, source, number, scope, outcome, hits, task['sourcePath']))
        if (
            len(details) < 2
            or len(hits) >= 2
            or "blocked-by:" in text.lower()
            or dependencies(graph_description(text)[0])
            or "allowed-paths:" in text.lower()
        ):
            details.append(source if task['sourcePath'] == 'tasks.md' else task['sourcePath'] + ':' + source)
        field = _legacy_areas(headers, number, task)
        paths = areas(field or text)
        repos = {
            m[1]
            for line in constraints.annotations(headers, number, task)
            if (m := re.search(r"\brepository:\s*`?([\w./-]+)`?(?=\s|[;)]|$)", line))
        }
        if paths and len(repos) == 1:
            key = (
                number
                if "allowed-paths:" in text.lower()
                or not field
                or headers.get((task['sourcePath'], task["line"]))
                else group
            )
            scopes[repos.pop()][f"{name}:{key}"].update(paths)

    groups = []
    for relative, n, line in all_lines:
        m = re.match(r"^#{1,4} (?:Task [\w.-]+ — )?(\d+)\.?\s+", plan_line(line))
        if (
            m
            and m[1] in opened
            and ("blocked-by:" in line.lower() or "repository:" in line.lower())
        ):
            groups.append(f"{relative}:{n} {line.lstrip('# ')}" if relative != 'tasks.md' else f"{n} {line.lstrip('# ')}")
    if groups:
        report["groups"] = groups
    if details:
        report["tasks.md"] = details[:8] + (["…"] if len(details) > 8 else [])
    if not report["links"] and not item.get("declared"):
        report["impact"] = _section(
            proposal,
            {"## Impact"},
            "proposal.md",
        )
    return report


def _conflicts(scopes):
    conflicts = []
    for repo, entries in scopes.items():
        for (prior, left), (label, right) in combinations(entries.items(), 2):
            pair = next(
                ((a, b) for a in sorted(left) for b in sorted(right) if overlaps(a, b)),
                None,
            )
            if pair:
                conflicts.append(f"{repo}: {prior} {pair[0]} ↔ {label} {pair[1]}")
                if len(conflicts) == 20:
                    return [*conflicts, "…"]
    return conflicts


def _initiative_evidence(root, sources, terms, initiatives):
    """Keep source statements separate from the task graph and its gates."""
    decisions, relations = [], []
    for path, lines in sources.items():
        if path.name not in ("roadmap.md", "map.md"):
            continue
        if initiatives and path.parent.name not in initiatives:
            continue
        source = path.relative_to(root).as_posix()
        section = ""
        for n, line in lines:
            if line.startswith("#"):
                section = line.lstrip("# ").casefold()
                continue
            if not line or re.fullmatch(r"[| :\-]+", line):
                continue
            if path.name == "map.md":
                if not re.search(
                    r"замен[яеё]|уточн[её]н|вместо|больше не|\bобязател|\bдолж(ен|на|но|ны)\b",
                    line,
                    re.IGNORECASE,
                ):
                    continue
                score = len(terms & _terms(line))
                if score >= 2:
                    dated = bool(re.search(r"\d{4}-\d\d-\d\d", line))
                    decisions.append(((-dated, -score), source, n, _clip(line, 560)))
            elif re.search(r"\b(зависимост|dependencies)", section):
                # Preserve the boundary (start, integration, acceptance) in each row.
                score = len(terms & _terms(line))
                relations.append((-score, source, n, _clip(line, 220)))

    evidence = []
    for rows, limit in ((decisions, 2), (relations, 16)):
        selected = sorted(rows)[:limit]
        for _, source, n, line in sorted(selected, key=lambda row: row[1:3]):
            evidence.append(f"{source}:{n} {line}")
        if len(rows) > limit:
            evidence.append("…")
    return evidence


def _progress_context(lines, name, initiatives):
    """Keep delivered work and the linked change's progress distinct."""
    sections = {}
    heading = None
    for n, text in lines:
        if text.startswith("#"):
            heading = (n, text.lstrip("# "))
        elif heading and text:
            sections.setdefault(heading, []).append(text)
    found = {}
    for (n, title), body in sections.items():
        text = " ".join(body)
        if f"openspec/changes/{name}/" in text and re.search(
            r"реализац|приёмк|проверка|implementation", title, re.IGNORECASE
        ):
            found.setdefault(
                "change", f"docs/PROGRESS.md:{n} [{title}] {_clip(text, 380)}"
            )
        if any(key in text for key in initiatives) and re.search(
            r"выпущ|релиз|release", title, re.IGNORECASE
        ):
            found.setdefault(
                "release", f"docs/PROGRESS.md:{n} [{title}] {_clip(text, 150)}"
            )
    return list(found.values())


def _path(target, tasks, graph, headers):
    """Trace the current local prerequisites up to and including checked rows."""
    indexed = {m[1]: t for t in tasks if (m := _START.match(t["description"]))}
    path = {}
    pending = [target]
    while pending:
        number = pending.pop()
        if number in path:
            continue
        task = indexed[number]
        parents = graph["dependencies"][number]
        node = path[number] = {
            "line": task["line"],
            "done": task["done"],
            "requires": parents,
            "text": _clip(
                task["description"][len(number) :].lstrip(),
                320 if number == target else 130,
            ),
        }
        external = [
            v
            for v in constraints.fields(headers, number, task)
            if not re.fullmatch(r"\d+(?:\.\d+)*", v)
        ]
        if external:
            node["external"] = external
        if not task["done"]:
            pending.extend(reversed(parents))
    return path


def _scenario_numbers(field, path):
    """Only expand ranges within one group, intersecting with the known path."""
    result = set()
    for token in field.split(","):
        token = token.strip().strip("`")
        if token in path:
            result.add(token)
        elif m := re.fullmatch(
            r"(\d+(?:\.\d+)*)\.(\d{1,9})\s*[-–—]\s*\1\.(\d{1,9})", token
        ):
            low, high = int(m[2]), int(m[3])
            result.update(
                n
                for n in path
                if n.rpartition(".")[0] == m[1]
                and len(n.rpartition(".")[2]) <= 9
                and low <= int(n.rpartition(".")[2]) <= high
            )
    return result


def _split_review(directory, target, path):
    """Propose a split only where two scenarios overlap across a declared edge."""
    if len(path) < 3:
        return None
    matrix = directory / "acceptance/spec-matrix.md"
    scenarios = []
    for source, row in trace._rows(matrix, [], lines=_lines(matrix)):
        field = row.get("tasks", "")
        title = row.get("scenario", "")
        numbers = _scenario_numbers(field, path)
        if title and len(numbers) >= 2:
            scenarios.append((numbers, f"acceptance/{source} {_clip(title, 120)}"))
    for scope, scenario in scenarios:
        if target not in scope:
            continue
        for task, node in path.items():
            if task not in scope or node["done"]:
                continue
            # Follow one unambiguous chain. A fork needs the lead's judgement.
            skipped = []
            cursor = task
            while not path[cursor]["done"] and not path[cursor].get("external"):
                parents = [n for n in path[cursor]["requires"] if not path[n]["done"]]
                if len(parents) != 1:
                    break
                cursor = parents[0]
                if cursor in scope:
                    for other, label in scenarios:
                        if (
                            task in other
                            and target not in other
                            and other.intersection(skipped)
                        ):
                            return {
                                "task": task,
                                "after": cursor,
                                "retain": skipped[0],
                                "mvp": scenario,
                                "integration": label,
                                "proposal": (
                                    f"Покажи вариант разделения {task} на две части. "
                                    f"Для первого сценария — после {cursor}, для второго сохрани зависимость от {skipped[0]}. "
                                    "Назови содержание обеих частей, проверку и условия параллельности. "
                                    "До согласования действуют исходные связи. "
                                    "Предложение не задерживает независимые проверки."
                                ),
                            }
                    break
                skipped.append(cursor)
    return None


def summarize(catalog, queue, goal, build, sources, *, criterion=None, constraints=None):
    project = catalog.project
    if "draft" not in queue:
        raise ValueError("Очередь уже задана. Используйте check next без --brief")
    draft = queue["draft"]
    terms = _terms(goal)
    matches = []
    scopes = defaultdict(lambda: defaultdict(set))
    plans = {}
    changes = {
        name: _backlog(
            project.planning / "openspec/changes" / name,
            item,
            goal,
            matches,
            scopes,
            sources,
            plans,
        )
        for name, item in draft["changes"].items()
    }
    evidence = [f"{s['source']} {s['text']}" for s in draft["signals"]]
    evidence += _passages(
        "docs/PROGRESS.md",
        sources.get(project.planning / "docs/PROGRESS.md", []),
        terms,
        3,
    )
    brief = {
        "user_goal": goal,
        "criterion": criterion,
        "constraints": constraints,
        "goals": draft["goals"],
        "roadmaps": {k: v["source"] for k, v in draft["roadmaps"].items()},
        "changes": changes,
        "overlaps": _conflicts(scopes),
        "match": None,
        "evidence": evidence,
    }
    initiatives = set()
    if matches:
        frequency = Counter(term for match in matches for term in match.hits)

        def rank(candidate):
            return candidate.rank(frequency)

        best = min(matches, key=rank)
        name, source, number = best.change, best.source, best.number
        initiatives.update(changes[name]["links"])
        evidence += _progress_context(
            sources.get(project.planning / "docs/PROGRESS.md", []), name, initiatives
        )
        equal = [
            f"{entry.change}/{entry.source_path}:{entry.source}"
            for entry in matches
            if rank(entry) == rank(best)
        ]
        if len(equal) > 1:
            brief["ties"] = equal[:5] + (["…"] if len(equal) > 5 else [])
        brief["match"] = f"{name}/{best.source_path}:{source}"
        # A legacy list with no declared edges calls for a resource check.
        # This is a question for the planner, never an executable batch.
        unknown = changes[name].get("unconfirmed", [])
        if number in unknown and len(unknown) > 1:
            peers = [other for other in unknown if other != number]
            brief["parallel_review"] = {
                "change": name,
                "task": number,
                "compare": peers[:5],
                "question": (
                    "Какие из этих задач можно вести одновременно с первой? "
                    "Сверь зависимости по смыслу. Для независимых укажи оба варианта "
                    "при отдельных и при общих ресурсах."
                ),
            }
        state = project.read(name, catalog=catalog)
        review = assess(state, build=build)
        checks = review["issues"]
        brief["checks"] = checks[:5]
        if len(checks) > 5:
            brief["checks"].append(
                f"… ещё {len(checks) - 5}. Полный список — check readiness --change {name}"
            )
        brief["dependencies"] = _path(number, *plans[name])
        if split := _split_review(state.directory, number, brief["dependencies"]):
            brief["split_review"] = split
        prefix = f"openspec/changes/{name}/"
        evidence += _passages(
            prefix + "proposal.md",
            sources.get(state.directory / "proposal.md", []),
            terms,
            1,
            window=6,
        )
        qa = "acceptance/qa-plan.md"
        evidence += _passages(
            prefix + qa, _lines(state.directory / qa), terms, 2, window=6
        )
    orders = sorted(
        (v for v in draft["roadmaps"].values() if v["excerpt"]),
        key=lambda v: -len(terms & _terms(v["excerpt"])),
    )
    evidence += [f"{v['source']} {_clip(v['excerpt'], 395)}" for v in orders[:4]]
    if len(orders) > 4:
        evidence.append("…")
    evidence += _initiative_evidence(project.planning, sources, terms, initiatives)
    result = {k: v for k, v in queue.items() if k not in ("draft", "unranked", "next")}
    result["brief"] = brief
    result["decision"] = {
        **queue["decision"],
        "question": "Что первым даст указанный результат и что можно вести параллельно внутри пакета и между инициативами?",
    }
    result["next"] = (
        "Сверь user_goal с goals, условиями и открытыми задачами. "
        "Используй changes и evidence. Дочитай только пробелы, меняющие выбор или проверку."
    )
    if matches:
        result["next"] += (
            " match — подсказка, ties — равные варианты. Проверь зависимости, общие ресурсы "
            "и условия параллельности. Порядок строк не доказывает зависимость."
        )
    else:
        result["next"] += " Совпадений нет. Сверь исходную цель с результатами."
    if matches:
        state.check_current()
    else:
        catalog.check_current()
    if brief.get("split_review"):
        result["next"] += " Покажи split_review отдельно от действующего плана."
    return result

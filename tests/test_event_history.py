import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from spydell.state import Project


class History(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.home / "main"
        self.root.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Developer A")
        self.git("config", "user.email", "developer@example.org")
        (self.root / "docs/.spydell/topic").mkdir(parents=True)
        (self.root / "docs/.spydell/topic/map.md").write_text("### R1_Q1\nYes.")
        self.commit("Начало")
        self.project = Project(self.root)
        self.event = dict(initiative="topic", kind="implementation", summary="Сохранили совместимость",
                          refs=[dict(kind="task", change="demo", id="1.1")])

    def git(self, *args, root=None):
        return subprocess.run(["git", *args], cwd=root or self.root, check=True,
                              text=True, capture_output=True).stdout.strip()

    def commit(self, title, root=None):
        self.git("add", "--", "docs/.spydell/topic", root=root)
        self.git("commit", "-m", title, root=root)
        return self.git("rev-parse", "HEAD", root=root)

    def call(self, action, project=None, **options):
        from spydell.history import run
        return run(project or self.project, action, **options)

    def record(self, project=None, **fields):
        plan = self.call("preview", project, event=dict(self.event, **fields))
        result = self.call("record", project, event=plan["event"])
        self.assertTrue(result["created"])
        return result

    def test_create_once(self):
        event = self.record()
        self.assertFalse(self.call("record", event=event["event"])["created"])
        with self.assertRaises(ValueError):
            self.call("record", event=dict(event["event"], summary="Другой факт"))
        self.assertEqual(self.call("list", change="demo")["events"][0]["state"], "untracked")
        self.assertEqual(self.call("list", ref="HEAD")["events"], [])
        self.assertEqual(self.call("show", id=event["event"]["id"])["events"][0]["event"], event["event"])

    def test_branch_changed_during_read(self):
        from spydell import history
        read = history.local

        def switch(root):
            files = read(root)
            self.git("switch", "-c", "neighbor")
            return files

        with patch.object(history, "local", side_effect=switch), self.assertRaisesRegex(ValueError, "изменилась"):
            self.call("list")

    def test_interruption(self):
        from spydell import transaction
        with patch.object(transaction, "_finish", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.record()
        with self.assertRaises(ValueError):
            self.call("list")
        self.assertEqual(len(transaction.recover(self.project)["recovered"]), 1)
        self.assertFalse(self.call("list")["events"])

    def test_escape(self):
        (self.root / "docs/.spydell/topic/history").symlink_to(self.home)
        with self.assertRaises(ValueError):
            self.record()
        self.assertFalse(list(self.home.glob("EVT*")))

    def test_worktrees_and_competing_rollbacks(self):
        first = self.record()["event"]
        self.commit("Решение")
        side = self.home / "other"
        self.git("worktree", "add", "-b", "other", str(side))
        second = Project(side)
        self.git("config", "extensions.worktreeConfig", "true")
        self.git("config", "--worktree", "user.name", "Developer B", root=side)
        a = self.record()["event"]
        b = self.record(second)["event"]
        self.assertNotEqual(a["id"], b["id"])
        self.assertNotIn(a["id"], str(self.call("list", second)))
        self.commit("Первая работа")
        self.commit("Вторая работа", side)
        result = self.call("merge", left="main", right="other")
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["added_left"], [a["id"]])
        self.assertNotIn(b["id"], str(self.call("list")))
        self.assertIn(b["id"], str(self.call("list", ref="other")))
        rollback = self.record(kind="rollback", target=first["id"])["event"]
        other = self.record(second, kind="correction", target=first["id"])["event"]
        self.commit("Отмена")
        self.commit("Поправка", side)
        result = self.call("merge", left="main", right="other")
        self.assertEqual(result["issues"][0]["code"], "competing_changes")
        self.git("merge", "other", "--no-edit")
        self.assertFalse(self.call("check")["complete"])
        self.record(kind="resolution", supersedes=[rollback["id"], other["id"]])
        self.assertTrue(self.call("check")["complete"])

    def test_rebuild_no_trailers(self):
        import shutil
        first = self.record()["event"]
        second = self.record(related_to=[first["id"]])["event"]
        trailers = self.call("trailers", ids=[first["id"], second["id"]])["lines"]
        sha = self.commit("Работа\n\n" + "\n".join(trailers))
        self.git("commit", "--allow-empty", "-m", "Уточнение\n\n"+trailers[0])
        self.git("commit", "--allow-empty", "-m", "Тело\n\n"+trailers[1]+"\n\nЭто не маяк")
        self.git("commit", "--allow-empty", "-m", "Неверный формат\n\n"+trailers[0]+","+second["id"])
        result = self.call("list", navigate=True)
        explicit = [r for r in result["navigation"]["hits"] if r["kind"] == "explicit"]
        self.assertEqual(len(explicit), 3)
        self.assertEqual(len([r for r in explicit if r["sha"] == sha]), 2)
        export = self.home / "new"
        shutil.copytree(self.root / "docs", export / "docs")
        plain = self.call("list", Project(export), navigate=True)
        self.assertFalse(plain["navigation"]["complete"])
        self.git("init", root=export)
        self.git("add", "docs/.spydell/topic", root=export)
        self.git("-c", "user.name=Other", "-c", "user.email=t@example.org", "commit", "-m", "Снимок", root=export)
        rebuilt = self.call("list", Project(export), navigate=True)
        self.assertEqual(rebuilt["events"], result["events"])
        self.assertEqual([x["event"] for x in plain["events"]], [x["event"] for x in result["events"]])
        self.assertEqual({x["kind"] for x in rebuilt["navigation"]["hits"]}, {"recorded", "unresolved"})
        self.assertFalse(rebuilt["navigation"]["complete"])

    def test_revert_and_shallow(self):
        self.record()
        sha = self.commit("Запись")
        other = self.home / "shallow"
        self.git("clone", "--depth=1", self.root.as_uri(), str(other))
        self.assertIn("shallow", str(self.call("check", Project(other), navigate=True)))
        self.git("revert", "--no-edit", sha)
        self.assertIn("removed_event", str(self.call("check")))

    def test_detached_cherry_pick_and_rebase(self):
        base = self.git("rev-parse", "HEAD")
        first = self.record()["event"]
        sha = self.commit("Реализация\n\nSpydell: " + first["id"])
        self.git("checkout", "--detach", base)
        self.assertEqual(self.call("list")["total"], 0)
        self.git("switch", "-c", "pick")
        self.git("commit", "--allow-empty", "-m", "Новая база")
        self.git("cherry-pick", sha)
        result = self.call("list", navigate=True)
        self.assertEqual(result["events"][0]["event"], first)
        self.assertNotIn(sha, str(result["navigation"]))
        self.git("checkout", "-b", "next", base)
        self.git("commit", "--allow-empty", "-m", "Ещё одна база")
        self.git("rebase", "next", "main")
        self.assertEqual(self.call("list")["events"][0]["event"], first)
        self.assertTrue(self.call("merge", left="main", right="pick")["complete"])

    def test_separate_planning_and_orphan(self):
        code = self.home / "code"
        self.git("init", str(code))
        project = Project(code, self.root)
        key = self.call("new")["id"]
        orphan = self.call("new")["id"]
        self.git("-c", "user.name=Code", "-c", "user.email=dev@example.org", "commit",
                 "--allow-empty", "-m", f"Код\n\nSpydell: {key}\nSpydell: {orphan}", root=code)
        self.record(project, id=key)
        result = self.call("list", project, navigate=True, code_ref="HEAD")
        self.assertIn("orphan_trailer", str(result))
        self.assertEqual(result["navigation"]["hits"][0]["repo"], "code")
        self.assertFalse((code / "docs").exists())

    def test_collision_and_cycle(self):
        from spydell import events
        start = self.git("rev-parse", "HEAD")
        first = self.record()["event"]
        self.commit("Первый")
        self.git("switch", "-c", "other", start)
        self.record(id=first["id"], summary="Другой смысл")
        self.commit("Второй")
        self.assertIn("id_collision", str(self.call("merge", left="main", right="other")))
        a, b = events.new_id(), events.new_id()
        self.record(id=a, invalidates=[b])
        self.assertIn("missing_target", str(self.call("check")))
        self.record(id=b, supersedes=[a])
        self.assertIn("cycle", str(self.call("check")))

    def test_preview_paging_and_dashboard(self):
        from spydell.dashboard_data import collect
        from spydell.semantic import compare
        first = self.record()["event"]
        advice = self.call("preview", event=self.event)
        self.assertEqual(advice["similar"], [first["id"]])
        self.assertEqual(advice["existing"], 1)
        self.record()
        page = self.call("list", limit=1)
        self.assertEqual((page["total"], page["next_offset"]), (2, 1))
        self.assertEqual(self.call("list", subject="1.2")["total"], 0)
        data = collect(self.root/"docs/.spydell/topic", [self.root], False)
        self.assertEqual(data["eventCount"], 2)
        self.assertEqual(len(compare(self.root)["history"]["events"]), 2)

    def test_permissions(self):
        from spydell.core import Reader
        from spydell.mcp_adapter import dispatch
        from spydell.mcp_access import Policy
        reader = Reader(self.project)
        def run(key, **args):
            return dispatch(reader, "execute", dict(operation=key, arguments=args))
        plan = run("history.query", action="preview", event=self.event)
        with self.assertRaisesRegex(ValueError, "access_denied"):
            run("history.record", event=plan["event"])
        with patch("spydell.mcp_access.load", return_value=Policy("test", deny=frozenset({"ask"}))):
            for key, args in [("history.query", {"action":"list"}), ("git.diff", {}), ("knowledge", {"change":"demo"})]:
                with self.assertRaisesRegex(ValueError, "access_denied"):
                    run(key, **args)

    def test_invalid_payloads(self):
        for fields in [dict(initiative="../demo"), dict(summary="/Users/dev/private"),
                       dict(kind="rollback"), dict(kind="resolution"),
                       dict(refs=[dict(kind="scenario", change="demo", id="Old title")]),
                       dict(refs=[dict(kind="task", change="demo", id="1", source="../../file")])]:
            with self.assertRaises(ValueError):
                self.call("preview", event=dict(self.event, **fields))

    def test_allowed_mcp_write_and_repeat_preview(self):
        from contextlib import nullcontext
        from spydell.core import Reader
        from spydell.mcp_access import Policy
        from spydell.mcp_adapter import dispatch
        reader = Reader(self.project)
        plan = self.call("preview", event=self.event)
        policy = Policy("test", mode="full")
        with patch("spydell.mcp_access.load", return_value=policy), patch("spydell.mcp_access.locked", return_value=nullcontext(policy)):
            result = dispatch(reader, "execute", {"operation":"history.record", "arguments":{"event":plan["event"]}})
            self.assertTrue(result["created"])
            replay = dispatch(reader, "execute", {"operation":"history.record", "arguments":{"event":plan["event"]}})
            self.assertFalse(replay["created"])
            self.assertEqual(result["event"], replay["event"])

    def test_git_marker_collision(self):
        start = self.git("rev-parse", "HEAD")
        for branch, c in [("main", "a"), ("other", "b")]:
            if branch == "other":
                self.git("switch", "-c", branch, start)
            file = self.root / "openspec/changes/demo/tasks.md"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("<!-- spydell:resource:" + c*64 + ":1.1 -->\n- [ ] 1.1 test\n")
            self.git("add", "openspec")
            self.commit("Новая задача")
        result = self.call("merge", left="main", right="other")
        self.assertIn("object_collision", str(result))

    def test_interrupted_creation_cannot_replace_published_event(self):
        from spydell import transaction, events
        first = self.record()
        path = self.root / first["path"]
        old = path.read_bytes()
        with transaction.writing(self.root):
            with self.assertRaises(ValueError):
                transaction.commit(self.root, [(first["path"], old, "bad")])
            new_path = first["path"].replace(first["event"]["id"], events.new_id())
            with self.assertRaises(ValueError):
                transaction.commit(self.root, [(new_path, None, old.decode())])
            with self.assertRaises(ValueError):
                transaction.commit(self.root, [("docs/.spydell/topic/history/index.yaml", None, "[]")])
        self.assertEqual(path.read_bytes(), old)

    def test_checkout_change_during_write(self):
        from spydell import transaction
        original = transaction.commit
        def switch(*args, **kwargs):
            self.git("switch", "-c", "another")
            return original(*args, **kwargs)
        with patch.object(transaction, "commit", side_effect=switch), self.assertRaises(ValueError):
            self.record()
        self.assertEqual(self.call("list")["total"], 0)

    def test_merge_requires_one_base(self):
        self.git("switch", "--orphan", "new")
        self.git("commit", "--allow-empty", "-m", "Новый проект")
        result = self.call("merge", left="main", right="new")
        self.assertFalse(result["complete"])
        self.assertEqual(result["issues"][0]["code"], "uncertain_base")

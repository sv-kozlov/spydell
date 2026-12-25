"""Verify the frozen tasks, direct matrix links and experience excerpts against Git."""

import re
import subprocess
from functools import cache

from evaluate import read

REVISION = "d7017da64405a28492defb989919f14a2c51d1e1"


@cache
def lines(path):
    return subprocess.check_output(
        ["git", "show", REVISION + ":" + path], text=True
    ).splitlines()


def clean(text):
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\*\*|`", "", text)
    return " ".join(text.split())


def check():
    tasks = {}
    for x in read("cli"):
        path = "openspec/changes/" + x["pkg"] + "/"
        task = x["tid"]
        assert "- [x] " + task + " " + x["task"] in lines(path + "tasks.md")
        tasks[x["pkg"] + "/" + task] = clean(
            re.split(r"Зависит от|\[profiles:", x["task"])[0]
        )
        refs = [
            j
            for j, s in enumerate(lines(path + "acceptance/spec-matrix.md"), 1)
            if s.startswith("|")
            and task in re.findall(r"\b\d+\.\d+\b", s.strip("|").split("|")[-1])
        ]
        assert refs == x["links"] == x["refs"]
    for group in ("context", "experience"):
        for case in read(group):
            assert tasks[case["task"]] == case["query"]
    for card in read("experience-pool"):
        name, j = card["ref"].split(":")
        raw = lines("docs/.spydell/agent-workflow/" + name + ".md")[int(j) - 1]
        assert card["text"] in clean(raw), card["ref"]
    print("Verified tasks, links and experience excerpts at", REVISION)


if __name__ == "__main__":
    check()

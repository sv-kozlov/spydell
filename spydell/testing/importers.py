"""Lossless name matching at the CI boundary. Never derive tests from a total."""

import xml.etree.ElementTree as ET

from ..formats import decode_json
from .schema import require


def junit(raw):
    require(
        "<!" not in raw
        or all(s.startswith(("--", "[CDATA[")) for s in raw.split("<!")[1:]),
        "junit.declaration",
    )
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        raise ValueError("junit.xml") from error
    require(root.tag in ("testsuite", "testsuites"), "junit.root")
    results = {}
    failures = 0
    queue = [(root, [])]
    while queue:
        node, parents = queue.pop()
        require(len(parents) < 40, "junit.depth")
        for counter, tag in (
            ("tests", "testcase"),
            ("errors", "error"),
            ("failures", "failure"),
        ):
            if counter in node.attrib:
                require(
                    int(node.get(counter)) == sum(1 for _ in node.iter(tag)),
                    "junit.incomplete",
                )
        require(
            int(node.get("skipped", "0")) == 0 and int(node.get("disabled", "0")) == 0,
            "junit.skipped",
        )
        prefix = parents + (
            [node.get("name")] if node.tag == "testsuite" and node.get("name") else []
        )
        for child in node:
            if child.tag in ("system-out", "system-err", "properties"):
                continue
            if child.tag == "testsuite":
                queue.append((child, prefix))
                continue
            require(child.tag == "testcase" and child.get("name"), "junit.testcase")
            require(
                child.get("status", "run") in ("run", "passed", "failed")
                and child.get("result", "completed") == "completed",
                "junit.notrun",
            )
            require(
                child.get("status") != "failed"
                or any(c.tag in ("failure", "error") for c in child),
                "junit.unparsed",
            )
            key = ".".join(
                prefix + [v for v in (child.get("classname"), child.get("name")) if v]
            )
            require(
                key not in results and len(child.findall("skipped")) == 0,
                "junit.duplicate_or_skipped",
            )
            require(
                all(
                    c.tag
                    in ("system-out", "system-err", "failure", "error", "properties")
                    for c in child
                ),
                "junit.unparsed",
            )
            failed = any(c.tag in ("failure", "error") for c in child)
            results[key] = "fail" if failed else "pass"
            failures += int(failed)
    require(
        results and not any(int(n.get("skipped", "0")) for n in root.iter("testsuite")),
        "junit.missing",
    )
    if "tests" in root.attrib:
        require(int(root.attrib["tests"]) == len(results), "junit.incomplete")
    if "errors" in root.attrib or "failures" in root.attrib:
        require(
            int(root.get("errors", 0)) + int(root.get("failures", 0)) == failures,
            "junit.unparsed",
        )
    return {"exit": int(bool(failures)), "results": results}


def normalize(state, args, raw, receipt):
    facts = junit(raw) if args["format"] == "junit" else decode_json(raw)
    require(
        isinstance(facts, dict)
        and type(facts.get("exit")) is int
        and isinstance(facts.get("results"), dict)
        and facts["results"],
        "named.results",
    )
    env = args.get("environment")
    require(env, "environment")
    bindings = state["catalog"]["bindings"]
    attempts = []
    for name, status in facts["results"].items():
        require(status in ("pass", "fail"), "named.status")
        matched = []
        for row in state["obligations"]:
            check = state["plan"]["checks"][row["check_id"]]
            binding = bindings.get(check.get("binding"), {})
            if row["environment"] == env and binding.get("test") == name:
                matched.append((row, binding))
        require(len(matched) == 1, "named.unmapped_or_ambiguous")
        row, binding = matched[0]
        require(not row["case"] and row["executor"] == "runner", "named.requires_steps")
        attempts.append(
            dict(
                attempt_id=name,
                execution_id=(args.get("run_id") or "unknown") + ":" + name,
                check_id=row["check_id"],
                environment=env,
                stage=row["stage"],
                method=row["method"],
                executor="runner",
                adapter=binding["runner"],
                test=name,
                status="passed" if status == "pass" else "failed",
                observed=status,
                proof="artifact:" + (args.get("run_id") or "unknown") + "#" + name,
            )
        )
    return dict(
        schema="spydell.run/v1",
        project=state["project"],
        change=state["change"],
        revision=state["revision"],
        build=args["build"],
        run_id=args.get("run_id"),
        versions=receipt.get("versions", {}),
        command={"status": "completed", "exit": facts["exit"]},
        cleanup=receipt.get("cleanup", "unknown"),
        attempts=attempts,
    )

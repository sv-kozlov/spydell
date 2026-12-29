"""Document identities and relationship vocabulary. No I/O or adapter dependencies."""

import re

RELATIONS = ("rule", "req", "evid", "nav", "based_on", "implements", "verifies", "depends_on",
             "supersedes", "contradicts", "invalidates", "evidence_for", "related_to")
SCENARIO = re.compile(r"^(SC-[a-zA-Z0-9][a-zA-Z0-9_.-]*)(?=\s|$)")


def scenario_id(title):
    match = SCENARIO.match(title)
    return match[1] if match else None


MARK = re.compile(r'<!-- spydell:resource:([0-9a-f]{64}):([A-Za-z0-9.-]+) -->')
TASK = re.compile(r'^\s*(?:[-*+]|\d{1,9}[.)])\s*\[(?:\s*[^\]\s]?\s*\](?![([])|\s+\])\s*(\d+(?:\.\d+)*)(?=\s|$)')
REQ = re.compile(r'^### Requirement:\s*([A-Za-z]+)(\d+)\b')
QA = re.compile(r'^\|\s*(Q(?:A-)?\d+)\s*\|', re.I)

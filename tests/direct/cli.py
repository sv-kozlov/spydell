"""Проверка плана через установленную команду из корня репозитория."""

import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4


card = json.load(sys.stdin)
revision = "sha256:fe59a0317ffadfd8be0d1c37de5b0e199f73434325828ecad03643d2b95eb60e"
if (
    card["case"] != "records.retry"
    or card["case_revision"] != revision
    or [s["id"] for s in card["steps"]] != ["plan"]
    or card["environment"] != "lab-cli"
):
    sys.exit("stale_card")

root = Path(sys.argv[1])
command = [
    sys.executable, "-m", "spydell", "--root", str(root),
    "test", "plan", "--change", "retry-save",
]
result = subprocess.run(command, timeout=10, text=True, capture_output=True)
execution = uuid4().hex
proof = execution + ".json"
(root / proof).write_text(result.stdout)
result.check_returncode()
ids = sorted(row["check_id"] for row in json.loads(result.stdout)["obligations"])
if ids != ["Q01", "test_retry_e2e"]:
    sys.exit("unexpected_checks")

step = dict(id="plan", status="passed", proof=proof,
            observed=f"{result.returncode} · {', '.join(ids)}")
print(json.dumps(dict(
    attempt_id=execution, execution_id=execution, check_id=card["check_id"],
    environment=card["environment"], stage=card["stage"], case_revision=revision,
    method="direct_cli", adapter="commands", test="records.plan",
    executor="runner", channel="cli", status="passed", steps=[step],
)))

#!/usr/bin/env bash
set -uo pipefail

mkdir -p /logs/verifier
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd /app

cp "$SCRIPT_DIR/test_feature_mutually_exclusive_options.py" "/app/tests/test_feature_mutually_exclusive_options.py"

python3 - <<'PY' "$SCRIPT_DIR/fail_to_pass.json" "$SCRIPT_DIR/pass_to_pass.json"
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

f2p_tests = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
p2p_targets = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))

def run_pytest(targets: list[str], xml_path: Path) -> tuple[int, int, int]:
    cmd = ["pytest", "-q", f"--junitxml={xml_path}", *targets]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)
    if not xml_path.is_file():
        return (0, 1, proc.returncode)
    tree = ET.parse(xml_path)
    root = tree.getroot()
    total = 0
    failed = 0
    for suite in root.iter("testsuite"):
        total += int(suite.attrib.get("tests", 0))
        failed += int(suite.attrib.get("failures", 0)) + int(suite.attrib.get("errors", 0))
    return (total, failed, proc.returncode)

reg_total, reg_failed, reg_rc = run_pytest(p2p_targets, Path("/tmp/p2p.xml"))
feat_total, feat_failed, feat_rc = run_pytest(f2p_tests, Path("/tmp/f2p.xml"))

if reg_failed > 0 or (reg_rc not in (0,) and reg_total == 0):
    reward = 0.0
elif feat_total == 0:
    reward = 0.0
elif feat_failed == 0 and feat_rc == 0:
    reward = 1.0
else:
    passed = max(0, feat_total - feat_failed)
    reward = round(passed / feat_total, 6)

Path("/logs/verifier/reward.txt").write_text(f"{reward}\n", encoding="utf-8")
print(f"VERIFIER_REWARD={reward} (reg={reg_total - reg_failed}/{reg_total}, feat={feat_total - feat_failed}/{feat_total})")
PY

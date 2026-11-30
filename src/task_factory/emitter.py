"""Deterministic Harbor 0.25.x task package emitter."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from task_factory.analyzer import RepoMetadata
from task_factory.config import RepoConfig
from task_factory.patcher import build_unified_patch
from task_factory.specs.base import TaskSpec


def _write_lf(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    path.write_text(normalized, encoding="utf-8", newline="\n")


def _render_task_toml(spec: TaskSpec, repo_cfg: RepoConfig, meta: RepoMetadata) -> str:
    tags_toml = ", ".join(json.dumps(t) for t in spec.tags)
    return f"""schema_version = {json.dumps(repo_cfg.harbor_schema_version)}

[task]
name = {json.dumps(f"click-factory/{spec.slug}")}
description = {json.dumps(spec.summary)}

[metadata]
repository = {json.dumps(repo_cfg.repo_url)}
tag = {json.dumps(repo_cfg.tag)}
base_commit = {json.dumps(repo_cfg.base_commit)}
license = {json.dumps(meta.license_id)}
category = {json.dumps(spec.category)}
difficulty = {json.dumps(spec.difficulty)}
tags = [{tags_toml}]

[agent]
timeout_sec = 600.0

[verifier]
timeout_sec = 300.0

[environment]
cpus = 2
memory_mb = 2048
storage_mb = 4096
"""


def _render_dockerfile(repo_cfg: RepoConfig) -> str:
    return f"""FROM {repo_cfg.python_image}

RUN apt-get update && apt-get install -y --no-install-recommends git \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git clone {repo_cfg.repo_url}.git /app \\
    && git checkout {repo_cfg.base_commit} \\
    && pip install --no-cache-dir -e . pytest==9.2.0
"""


def _render_solve_sh() -> str:
    return """#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd /app
git apply "$SCRIPT_DIR/solution.patch"
"""


def _render_test_sh(feature_test_filename: str) -> str:
    return f"""#!/usr/bin/env bash
set -uo pipefail

mkdir -p /logs/verifier
SCRIPT_DIR="$(cd "$(dirname "${{BASH_SOURCE[0]}}")" && pwd)"
cd /app

cp "$SCRIPT_DIR/{feature_test_filename}" "/app/tests/{feature_test_filename}"

python3 - <<'PY' "$SCRIPT_DIR/fail_to_pass.json" "$SCRIPT_DIR/pass_to_pass.json"
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

f2p_tests = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
p2p_targets = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))

def run_pytest(targets: list[str], xml_path: Path) -> tuple[int, int, int]:
    cmd = ["pytest", "-q", f"--junitxml={{xml_path}}", *targets]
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

Path("/logs/verifier/reward.txt").write_text(f"{{reward}}\\n", encoding="utf-8")
print(f"VERIFIER_REWARD={{reward}} (reg={{reg_total - reg_failed}}/{{reg_total}}, feat={{feat_total - feat_failed}}/{{feat_total}})")
PY
"""


def emit_task_package(
    spec: TaskSpec,
    output_dir: Path,
    repo_root: Path,
    repo_cfg: RepoConfig,
    meta: RepoMetadata,
) -> Path:
    """Emit a single reproducible Harbor 0.25.x task package directory."""
    for reg_file in spec.regression_test_files:
        if reg_file not in meta.test_files:
            raise ValueError(
                f"Regression test file {reg_file!r} for task {spec.slug!r} not found in repo."
            )

    task_dir = output_dir / spec.slug
    if task_dir.exists():
        shutil.rmtree(task_dir)
    task_dir.mkdir(parents=True, exist_ok=True)

    feature_test_filename = f"test_feature_{spec.slug.replace('-', '_')}.py"
    patch_text = build_unified_patch(repo_root, list(spec.edits))

    _write_lf(task_dir / "instruction.md", spec.instruction_md)
    _write_lf(task_dir / "task.toml", _render_task_toml(spec, repo_cfg, meta))
    _write_lf(task_dir / "environment" / "Dockerfile", _render_dockerfile(repo_cfg))
    _write_lf(task_dir / "solution" / "solution.patch", patch_text)
    _write_lf(task_dir / "solution" / "solve.sh", _render_solve_sh())
    _write_lf(task_dir / "tests" / "test.sh", _render_test_sh(feature_test_filename))
    _write_lf(task_dir / "tests" / feature_test_filename, spec.feature_test_code)
    _write_lf(
        task_dir / "tests" / "fail_to_pass.json",
        json.dumps(list(spec.feature_test_names), indent=2, sort_keys=True),
    )
    _write_lf(
        task_dir / "tests" / "pass_to_pass.json",
        json.dumps(list(spec.regression_test_files), indent=2, sort_keys=True),
    )

    return task_dir

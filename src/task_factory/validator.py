"""Validation and mutation-testing runner for generated Harbor task packages."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from task_factory.patcher import apply_edits_to_dir
from task_factory.specs.base import TaskSpec


def _run_pytest_in_copy(
    repo_copy: Path,
    pytest_exe: str,
    targets: list[str],
    xml_path: Path,
) -> tuple[int, int, int, str]:
    cmd = [pytest_exe, "-q", f"--junitxml={xml_path}", *targets]
    proc = subprocess.run(cmd, cwd=repo_copy, capture_output=True, text=True)
    output = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    if not xml_path.is_file():
        return (0, 1, proc.returncode, output)
    tree = ET.parse(xml_path)
    root = tree.getroot()
    total = 0
    failed = 0
    for suite in root.iter("testsuite"):
        total += int(suite.attrib.get("tests", 0))
        failed += int(suite.attrib.get("failures", 0)) + int(
            suite.attrib.get("errors", 0)
        )
    return (total, failed, proc.returncode, output)


def _compute_reward(
    reg_total: int,
    reg_failed: int,
    reg_rc: int,
    feat_total: int,
    feat_failed: int,
    feat_rc: int,
) -> float:
    if reg_failed > 0 or (reg_rc != 0 and reg_total == 0):
        return 0.0
    if feat_total == 0:
        return 0.0
    if feat_failed == 0 and feat_rc == 0:
        return 1.0
    return round(max(0, feat_total - feat_failed) / feat_total, 6)


def validate_task_locally(
    spec: TaskSpec,
    task_dir: Path,
    clean_repo: Path,
    pytest_exe: str,
    evidence_dir: Path,
) -> dict[str, object]:
    """Run nop, oracle, and mutation checks against a clean click checkout."""
    task_evidence = evidence_dir / spec.slug
    task_evidence.mkdir(parents=True, exist_ok=True)

    feature_test_filename = f"test_feature_{spec.slug.replace('-', '_')}.py"
    f2p_tests = json.loads(
        (task_dir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8")
    )
    p2p_targets = json.loads(
        (task_dir / "tests" / "pass_to_pass.json").read_text(encoding="utf-8")
    )

    def evaluate_variant(variant_name: str, edits: tuple) -> dict[str, object]:
        with tempfile.TemporaryDirectory(prefix=f"ctf_{spec.slug}_{variant_name}_") as tmp:
            tmp_path = Path(tmp)
            repo_copy = tmp_path / "click"
            shutil.copytree(clean_repo, repo_copy)
            if edits:
                apply_edits_to_dir(repo_copy, list(edits))
            shutil.copy2(
                task_dir / "tests" / feature_test_filename,
                repo_copy / "tests" / feature_test_filename,
            )
            reg_total, reg_failed, reg_rc, reg_out = _run_pytest_in_copy(
                repo_copy, pytest_exe, p2p_targets, tmp_path / "p2p.xml"
            )
            feat_total, feat_failed, feat_rc, feat_out = _run_pytest_in_copy(
                repo_copy, pytest_exe, f2p_tests, tmp_path / "f2p.xml"
            )
            reward = _compute_reward(
                reg_total, reg_failed, reg_rc, feat_total, feat_failed, feat_rc
            )
            log_text = (
                f"=== VARIANT: {variant_name} ===\n"
                f"REWARD: {reward}\n"
                f"REGRESSION: {reg_total - reg_failed}/{reg_total} passed (rc={reg_rc})\n"
                f"FEATURE: {feat_total - feat_failed}/{feat_total} passed (rc={feat_rc})\n\n"
                f"--- REGRESSION OUTPUT ---\n{reg_out}\n\n"
                f"--- FEATURE OUTPUT ---\n{feat_out}\n"
            )
            (task_evidence / f"{variant_name}.log").write_text(
                log_text, encoding="utf-8"
            )
            return {
                "variant": variant_name,
                "reward": reward,
                "reg_passed": reg_total - reg_failed,
                "reg_total": reg_total,
                "feat_passed": feat_total - feat_failed,
                "feat_total": feat_total,
            }

    nop_res = evaluate_variant("nop", ())
    oracle_res = evaluate_variant("oracle", spec.edits)

    mutant_results = []
    for mutant in spec.mutants:
        m_res = evaluate_variant(f"mutant_{mutant.name}", mutant.edits)
        m_res["description"] = mutant.description
        mutant_results.append(m_res)

    summary = {
        "task": spec.slug,
        "nop": nop_res,
        "oracle": oracle_res,
        "mutants": mutant_results,
    }
    (task_evidence / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def run_harbor_lint(task_dir: Path) -> tuple[int, str]:
    """Run `harbor lint` on a generated task directory."""
    proc = subprocess.run(
        ["harbor", "lint", str(task_dir)],
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stdout + proc.stderr


def docker_available() -> bool:
    """Return True if docker CLI is present and daemon responds."""
    if shutil.which("docker") is None:
        return False
    proc = subprocess.run(["docker", "info"], capture_output=True, text=True)
    return proc.returncode == 0

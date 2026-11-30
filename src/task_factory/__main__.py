"""Command-line interface for the Click Harbor 0.25.x task factory."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from task_factory.analyzer import analyze_repo
from task_factory.config import DEFAULT_REPO_CONFIG
from task_factory.emitter import emit_task_package
from task_factory.specs import ALL_TASK_SPECS
from task_factory.validator import docker_available, run_harbor_lint, validate_task_locally


def _hash_tree(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = path.relative_to(root).as_posix()
        hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def cmd_generate(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo).resolve()
    output_dir = Path(args.output).resolve()
    meta = analyze_repo(repo_root)

    for spec in ALL_TASK_SPECS:
        task_dir = emit_task_package(
            spec=spec,
            output_dir=output_dir,
            repo_root=repo_root,
            repo_cfg=DEFAULT_REPO_CONFIG,
            meta=meta,
        )
        print(f"Generated {spec.slug} -> {task_dir}")
    return 0


def cmd_verify_repro(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo).resolve()
    output_dir = Path(args.output).resolve()
    meta = analyze_repo(repo_root)

    for spec in ALL_TASK_SPECS:
        emit_task_package(spec, output_dir, repo_root, DEFAULT_REPO_CONFIG, meta)
    first = _hash_tree(output_dir)

    for spec in ALL_TASK_SPECS:
        emit_task_package(spec, output_dir, repo_root, DEFAULT_REPO_CONFIG, meta)
    second = _hash_tree(output_dir)

    if first != second:
        print("REPRODUCIBILITY CHECK FAILED: file hashes differ.", file=sys.stderr)
        return 1
    print(f"Reproducibility verified: {len(first)} files identical across two runs.")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo).resolve()
    output_dir = Path(args.output).resolve()
    evidence_dir = Path(args.evidence).resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)

    results = []
    all_ok = True
    for spec in ALL_TASK_SPECS:
        task_dir = output_dir / spec.slug
        lint_rc, lint_out = run_harbor_lint(task_dir)
        (evidence_dir / spec.slug).mkdir(parents=True, exist_ok=True)
        (evidence_dir / spec.slug / "harbor_lint.log").write_text(
            lint_out, encoding="utf-8"
        )

        res = validate_task_locally(
            spec=spec,
            task_dir=task_dir,
            clean_repo=repo_root,
            pytest_exe=args.pytest,
            evidence_dir=evidence_dir,
        )
        res["harbor_lint_rc"] = lint_rc
        results.append(res)

        nop_ok = res["nop"]["reward"] == 0.0
        oracle_ok = res["oracle"]["reward"] == 1.0
        mutants_ok = all(m["reward"] < 1.0 for m in res["mutants"])
        if not (lint_rc == 0 and nop_ok and oracle_ok and mutants_ok):
            all_ok = False
        print(
            f"[{spec.slug}] lint={lint_rc} nop={res['nop']['reward']} "
            f"oracle={res['oracle']['reward']} "
            f"mutants={[m['reward'] for m in res['mutants']]}"
        )

    if args.harbor_docker and docker_available():
        for spec in ALL_TASK_SPECS:
            task_dir = output_dir / spec.slug
            for agent in ("nop", "oracle"):
                out_dir = evidence_dir / spec.slug / f"harbor_{agent}"
                subprocess.run(
                    [
                        "harbor",
                        "run",
                        "-p",
                        str(task_dir),
                        "-a",
                        agent,
                        "-k",
                        "1",
                        "-o",
                        str(out_dir),
                        "--no-delete",
                        "-y",
                    ],
                    check=False,
                )
    elif args.harbor_docker:
        print("Docker not available; skipped `harbor run` container execution.")

    (evidence_dir / "all_results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    return 0 if all_ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="task_factory")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("generate", "verify-repro"):
        p = sub.add_parser(name)
        p.add_argument("--repo", required=True, help="Path to clean click checkout")
        p.add_argument("--output", default="tasks", help="Output tasks directory")

    p_val = sub.add_parser("validate")
    p_val.add_argument("--repo", required=True, help="Path to clean click checkout")
    p_val.add_argument("--output", default="tasks", help="Generated tasks directory")
    p_val.add_argument("--evidence", default="evidence", help="Evidence output dir")
    p_val.add_argument("--pytest", default="pytest", help="Path to pytest executable")
    p_val.add_argument(
        "--harbor-docker",
        action="store_true",
        help="Also run `harbor run` if Docker is available",
    )

    args = parser.parse_args(argv)
    if args.command == "generate":
        return cmd_generate(args)
    if args.command == "verify-repro":
        return cmd_verify_repro(args)
    if args.command == "validate":
        return cmd_validate(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

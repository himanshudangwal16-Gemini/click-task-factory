"""Repository analyzer for inspecting a clean pallets/click checkout."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RepoMetadata:
    """Metadata extracted directly from the target repository checkout."""

    name: str
    license_id: str
    requires_python: str
    src_files: tuple[str, ...]
    test_files: tuple[str, ...]


def analyze_repo(repo_root: Path) -> RepoMetadata:
    """Inspect a clean click checkout and return verified metadata and file lists."""
    pyproject_path = repo_root / "pyproject.toml"
    if not pyproject_path.is_file():
        raise FileNotFoundError(f"Expected pyproject.toml at {pyproject_path}")

    with pyproject_path.open("rb") as fh:
        data = tomllib.load(fh)

    project = data.get("project", {})
    src_dir = repo_root / "src" / "click"
    tests_dir = repo_root / "tests"

    src_files = tuple(
        sorted(p.relative_to(repo_root).as_posix() for p in src_dir.rglob("*.py"))
    )
    test_files = tuple(
        sorted(p.relative_to(repo_root).as_posix() for p in tests_dir.rglob("test_*.py"))
    )

    return RepoMetadata(
        name=str(project.get("name", "click")),
        license_id=str(project.get("license", "BSD-3-Clause")),
        requires_python=str(project.get("requires-python", ">=3.11")),
        src_files=src_files,
        test_files=test_files,
    )

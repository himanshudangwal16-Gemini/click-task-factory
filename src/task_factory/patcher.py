"""Deterministic patch synthesis and verification utilities."""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TextEdit:
    """A single exact-match replacement in a repository file."""

    rel_path: str
    target: str
    replacement: str


def apply_edits_to_text(original: str, edits: list[TextEdit]) -> str:
    """Apply ordered exact-match edits to a file's text, failing on ambiguity."""
    updated = original.replace("\r\n", "\n")
    for edit in edits:
        target = edit.target.replace("\r\n", "\n")
        replacement = edit.replacement.replace("\r\n", "\n")
        count = updated.count(target)
        if count != 1:
            raise ValueError(
                f"Expected exactly 1 match for edit in {edit.rel_path}, found {count}:\n{target[:120]}"
            )
        updated = updated.replace(target, replacement, 1)
    return updated


def build_unified_patch(repo_root: Path, edits: list[TextEdit]) -> str:
    """Generate a deterministic git-style unified diff from clean checkout + edits."""
    by_file: dict[str, list[TextEdit]] = {}
    for edit in edits:
        by_file.setdefault(edit.rel_path, []).append(edit)

    chunks: list[str] = []
    for rel_path in sorted(by_file):
        file_path = repo_root / rel_path
        original = file_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        modified = apply_edits_to_text(original, by_file[rel_path])

        orig_lines = original.splitlines(keepends=True)
        mod_lines = modified.splitlines(keepends=True)
        diff_lines = list(
            difflib.unified_diff(
                orig_lines,
                mod_lines,
                fromfile=f"a/{rel_path}",
                tofile=f"b/{rel_path}",
                n=3,
            )
        )
        if not diff_lines:
            raise ValueError(f"Edit produced empty diff for {rel_path}")
        chunks.append(f"diff --git a/{rel_path} b/{rel_path}\n" + "".join(diff_lines))

    patch = "".join(chunks)
    if not patch.endswith("\n"):
        patch += "\n"
    return patch


def apply_edits_to_dir(repo_root: Path, edits: list[TextEdit]) -> None:
    """Apply edits directly to a temporary copy of the repository."""
    by_file: dict[str, list[TextEdit]] = {}
    for edit in edits:
        by_file.setdefault(edit.rel_path, []).append(edit)

    for rel_path, file_edits in sorted(by_file.items()):
        file_path = repo_root / rel_path
        original = file_path.read_text(encoding="utf-8")
        modified = apply_edits_to_text(original, file_edits)
        file_path.write_text(modified, encoding="utf-8", newline="\n")

"""Declarative specification models for generated feature-development tasks."""

from __future__ import annotations

from dataclasses import dataclass

from task_factory.patcher import TextEdit


@dataclass(frozen=True)
class MutantSpec:
    """A deliberately broken implementation used to verify test suite sensitivity."""

    name: str
    description: str
    edits: tuple[TextEdit, ...]


@dataclass(frozen=True)
class TaskSpec:
    """Complete declarative blueprint for one Harbor feature-development task."""

    slug: str
    title: str
    summary: str
    category: str
    difficulty: str
    tags: tuple[str, ...]
    instruction_md: str
    edits: tuple[TextEdit, ...]
    feature_test_code: str
    feature_test_names: tuple[str, ...]
    regression_test_files: tuple[str, ...]
    mutants: tuple[MutantSpec, ...]

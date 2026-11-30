"""Pinned repository and Harbor configuration for the Click task factory."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RepoConfig:
    """Configuration for the target repository and Harbor task metadata."""

    repo_url: str = "https://github.com/pallets/click"
    tag: str = "8.5.1"
    base_commit: str = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
    license_id: str = "BSD-3-Clause"
    python_image: str = "python:3.12-slim"
    harbor_schema_version: str = "1.4"


DEFAULT_REPO_CONFIG = RepoConfig()

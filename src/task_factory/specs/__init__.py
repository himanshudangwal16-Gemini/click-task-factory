"""Registry of all task specifications produced by the factory."""

from __future__ import annotations

from task_factory.specs.base import TaskSpec
from task_factory.specs.config_defaults import TASK_SPEC as CONFIG_DEFAULTS_SPEC
from task_factory.specs.duration_type import TASK_SPEC as DURATION_TYPE_SPEC
from task_factory.specs.group_aliases import TASK_SPEC as GROUP_ALIASES_SPEC
from task_factory.specs.help_json import TASK_SPEC as HELP_JSON_SPEC
from task_factory.specs.mutually_exclusive import TASK_SPEC as MUTUALLY_EXCLUSIVE_SPEC

ALL_TASK_SPECS: tuple[TaskSpec, ...] = (
    MUTUALLY_EXCLUSIVE_SPEC,
    GROUP_ALIASES_SPEC,
    DURATION_TYPE_SPEC,
    HELP_JSON_SPEC,
    CONFIG_DEFAULTS_SPEC,
)

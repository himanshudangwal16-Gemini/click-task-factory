"""Task 3 specification: Duration parameter type parsing and bounds validation."""

from __future__ import annotations

from task_factory.patcher import TextEdit
from task_factory.specs.base import MutantSpec, TaskSpec

INSTRUCTION_MD = """# Feature Request: `click.Duration` Parameter Type

## Summary
Add a `DurationParamType` (exported as `click.Duration` and singleton `click.DURATION`) to `click.types` and `click` that parses human-readable duration strings into `datetime.timedelta` objects.

## Requirements
1. **Exports**
   - Define `DurationParamType(ParamType[timedelta])` in `src/click/types.py` with `name = "duration"`.
   - Alias `Duration = DurationParamType` and define `DURATION: t.Final[DurationParamType] = DurationParamType()` in `src/click/types.py`.
   - Export `Duration` and `DURATION` from `src/click/__init__.py`.

2. **Constructor & Bounds**
   - `DurationParamType(min_value: timedelta | None = None, max_value: timedelta | None = None, allow_negative: bool = False)`
   - If `value` is already a `datetime.timedelta`, validate it against `allow_negative`, `min_value`, and `max_value` and return it.

3. **String Parsing**
   - Accept case-insensitive composite duration strings made of one or more `<number><unit>` tokens (with optional whitespace between tokens and optional leading `+` or `-` sign), such as:
     - `"30s"`, `"5m"`, `"2h30m"`, `"1d"`, `"1w 2d"`, `"500ms"`, `"1.5h"`, `"-10s"` (when `allow_negative=True`)
   - Supported units:
     - `ms`, `millisecond`, `milliseconds` -> `milliseconds`
     - `s`, `sec`, `secs`, `second`, `seconds` -> `seconds`
     - `m`, `min`, `mins`, `minute`, `minutes` -> `minutes`
     - `h`, `hr`, `hrs`, `hour`, `hours` -> `hours`
     - `d`, `day`, `days` -> `days`
     - `w`, `wk`, `wks`, `week`, `weeks` -> `weeks`
   - Reject empty/whitespace-only strings, bare numbers without units, unknown units, or malformed tokens with `self.fail(...)`.

4. **Validation**
   - If the parsed duration is negative (`< timedelta(0)`) and `allow_negative` is `False`, call `self.fail(...)`.
   - If `min_value` is set and the parsed duration is `< min_value`, call `self.fail(...)`.
   - If `max_value` is set and the parsed duration is `> max_value`, call `self.fail(...)`.

5. **Compatibility**
   - All existing Click tests must continue to pass.
"""

_TYPES_IMPORT_TARGET = """import os
import stat
import sys
import typing as t
import uuid
from datetime import datetime"""

_TYPES_IMPORT_REPLACEMENT = """import os
import re
import stat
import sys
import typing as t
import uuid
from datetime import datetime
from datetime import timedelta"""

_TYPES_BODY_TARGET = """#: A UUID parameter.
UUID: t.Final[UUIDParameterType] = UUIDParameterType()"""

_TYPES_BODY_REPLACEMENT = """#: A UUID parameter.
UUID: t.Final[UUIDParameterType] = UUIDParameterType()


_DURATION_TOKEN_RE = re.compile(r"(\\d+(?:\\.\\d+)?)\\s*([a-zA-Z]+)")
_DURATION_UNIT_SECONDS: dict[str, float] = {
    "ms": 0.001,
    "millisecond": 0.001,
    "milliseconds": 0.001,
    "s": 1.0,
    "sec": 1.0,
    "secs": 1.0,
    "second": 1.0,
    "seconds": 1.0,
    "m": 60.0,
    "min": 60.0,
    "mins": 60.0,
    "minute": 60.0,
    "minutes": 60.0,
    "h": 3600.0,
    "hr": 3600.0,
    "hrs": 3600.0,
    "hour": 3600.0,
    "hours": 3600.0,
    "d": 86400.0,
    "day": 86400.0,
    "days": 86400.0,
    "w": 604800.0,
    "wk": 604800.0,
    "wks": 604800.0,
    "week": 604800.0,
    "weeks": 604800.0,
}


class DurationParamType(ParamType[timedelta]):
    \"\"\"Convert human-readable duration strings into ``datetime.timedelta``.\"\"\"

    name = "duration"

    def __init__(
        self,
        min_value: timedelta | None = None,
        max_value: timedelta | None = None,
        allow_negative: bool = False,
    ) -> None:
        self.min_value = min_value
        self.max_value = max_value
        self.allow_negative = allow_negative

    def _validate_bounds(
        self, td: timedelta, param: Parameter | None, ctx: Context | None
    ) -> timedelta:
        if not self.allow_negative and td < timedelta(0):
            self.fail(f"{td} cannot be negative.", param, ctx)
        if self.min_value is not None and td < self.min_value:
            self.fail(f"{td} is smaller than minimum {self.min_value}.", param, ctx)
        if self.max_value is not None and td > self.max_value:
            self.fail(f"{td} is larger than maximum {self.max_value}.", param, ctx)
        return td

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> timedelta:
        if isinstance(value, timedelta):
            return self._validate_bounds(value, param, ctx)

        if not isinstance(value, str):
            self.fail(f"{value!r} is not a valid duration.", param, ctx)

        text = value.strip()
        if not text:
            self.fail(f"{value!r} is not a valid duration.", param, ctx)

        sign = 1.0
        if text[0] in "+-":
            if text[0] == "-":
                sign = -1.0
            text = text[1:].strip()

        if not text:
            self.fail(f"{value!r} is not a valid duration.", param, ctx)

        pos = 0
        total_seconds = 0.0
        matched = False
        for match in _DURATION_TOKEN_RE.finditer(text):
            if text[pos : match.start()].strip():
                self.fail(f"{value!r} is not a valid duration.", param, ctx)
            num_str, unit_str = match.group(1), match.group(2).lower()
            multiplier = _DURATION_UNIT_SECONDS.get(unit_str)
            if multiplier is None:
                self.fail(f"Unknown duration unit {unit_str!r} in {value!r}.", param, ctx)
            total_seconds += float(num_str) * multiplier
            pos = match.end()
            matched = True

        if not matched or text[pos:].strip():
            self.fail(f"{value!r} is not a valid duration.", param, ctx)

        td = timedelta(seconds=sign * total_seconds)
        return self._validate_bounds(td, param, ctx)


Duration = DurationParamType
DURATION: t.Final[DurationParamType] = DurationParamType()"""

_INIT_IMPORT_TARGET = """from .types import DateTime as DateTime"""
_INIT_IMPORT_REPLACEMENT = """from .types import DateTime as DateTime
from .types import Duration as Duration
from .types import DURATION as DURATION"""

FEATURE_TEST_CODE = '''from datetime import timedelta
import click


def test_duration_basic_and_composite(runner):
    @click.command()
    @click.option("--timeout", type=click.DURATION)
    def cmd(timeout):
        click.echo(f"{int(timeout.total_seconds())}")

    for raw, expected in [("30s", "30"), ("5m", "300"), ("2h30m", "9000"), ("1d 2h", "93600")]:
        res = runner.invoke(cmd, ["--timeout", raw])
        assert res.exit_code == 0
        assert res.output.strip() == expected


def test_duration_milliseconds_and_fractional(runner):
    @click.command()
    @click.option("--delay", type=click.Duration())
    def cmd(delay):
        click.echo(f"{delay.total_seconds():.3f}")

    res1 = runner.invoke(cmd, ["--delay", "500ms"])
    assert res1.exit_code == 0
    assert res1.output.strip() == "0.500"

    res2 = runner.invoke(cmd, ["--delay", "1.5h"])
    assert res2.exit_code == 0
    assert res2.output.strip() == "5400.000"


def test_duration_bounds_and_negative(runner):
    @click.command()
    @click.option(
        "--ttl",
        type=click.Duration(min_value=timedelta(seconds=10), max_value=timedelta(minutes=5)),
    )
    def cmd(ttl):
        click.echo("ok")

    assert runner.invoke(cmd, ["--ttl", "5s"]).exit_code == 2
    assert runner.invoke(cmd, ["--ttl", "10m"]).exit_code == 2
    assert runner.invoke(cmd, ["--ttl", "-5s"]).exit_code == 2
    assert runner.invoke(cmd, ["--ttl", "60s"]).exit_code == 0

    @click.command()
    @click.option("--ttl", type=click.DURATION)
    def cmd_default(ttl):
        click.echo("ok")

    assert runner.invoke(cmd_default, ["--ttl", "-5s"]).exit_code == 2


def test_duration_allow_negative_and_invalid(runner):
    @click.command()
    @click.option("--offset", type=click.Duration(allow_negative=True))
    def cmd(offset):
        click.echo(f"{int(offset.total_seconds())}")

    res_neg = runner.invoke(cmd, ["--offset", "-2m30s"])
    assert res_neg.exit_code == 0
    assert res_neg.output.strip() == "-150"

    for bad in ["", "42", "10lightyears", "10s xyz"]:
        res_bad = runner.invoke(cmd, ["--offset", bad])
        assert res_bad.exit_code == 2
'''

TASK_SPEC = TaskSpec(
    slug="duration-param-type",
    title="Add click.Duration parameter type",
    summary="Parse human-readable duration strings into datetime.timedelta with bounds.",
    category="parameter-types",
    difficulty="medium",
    tags=("click", "types", "timedelta", "parsing"),
    instruction_md=INSTRUCTION_MD,
    edits=(
        TextEdit("src/click/types.py", _TYPES_IMPORT_TARGET, _TYPES_IMPORT_REPLACEMENT),
        TextEdit("src/click/types.py", _TYPES_BODY_TARGET, _TYPES_BODY_REPLACEMENT),
        TextEdit("src/click/__init__.py", _INIT_IMPORT_TARGET, _INIT_IMPORT_REPLACEMENT),
    ),
    feature_test_code=FEATURE_TEST_CODE,
    feature_test_names=(
        "tests/test_feature_duration_param_type.py::test_duration_basic_and_composite",
        "tests/test_feature_duration_param_type.py::test_duration_milliseconds_and_fractional",
        "tests/test_feature_duration_param_type.py::test_duration_bounds_and_negative",
        "tests/test_feature_duration_param_type.py::test_duration_allow_negative_and_invalid",
    ),
    regression_test_files=(
        "tests/test_types/test_ParamType.py",
        "tests/test_types/test_convert_type.py",
        "tests/test_imports.py",
    ),
    mutants=(
        MutantSpec(
            name="allow-negative-always",
            description="Ignores allow_negative=False and allows negative durations.",
            edits=(
                TextEdit("src/click/types.py", _TYPES_IMPORT_TARGET, _TYPES_IMPORT_REPLACEMENT),
                TextEdit(
                    "src/click/types.py",
                    _TYPES_BODY_TARGET,
                    _TYPES_BODY_REPLACEMENT.replace(
                        "if not self.allow_negative and td < timedelta(0):",
                        "if False and not self.allow_negative and td < timedelta(0):",
                    ),
                ),
                TextEdit("src/click/__init__.py", _INIT_IMPORT_TARGET, _INIT_IMPORT_REPLACEMENT),
            ),
        ),
        MutantSpec(
            name="ignore-trailing-garbage",
            description="Accepts strings with trailing invalid tokens like '10s xyz'.",
            edits=(
                TextEdit("src/click/types.py", _TYPES_IMPORT_TARGET, _TYPES_IMPORT_REPLACEMENT),
                TextEdit(
                    "src/click/types.py",
                    _TYPES_BODY_TARGET,
                    _TYPES_BODY_REPLACEMENT.replace(
                        "if not matched or text[pos:].strip():",
                        "if not matched:",
                    ),
                ),
                TextEdit("src/click/__init__.py", _INIT_IMPORT_TARGET, _INIT_IMPORT_REPLACEMENT),
            ),
        ),
    ),
)

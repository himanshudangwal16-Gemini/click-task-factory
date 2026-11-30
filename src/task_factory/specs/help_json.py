"""Task 4 specification: Structured JSON help export via to_help_dict and --help-json."""

from __future__ import annotations

from task_factory.patcher import TextEdit
from task_factory.specs.base import MutantSpec, TaskSpec

INSTRUCTION_MD = """# Feature Request: Structured Help JSON Export (`to_help_dict` & `@click.help_json_option`)

## Summary
Add structured, machine-readable CLI help introspection via `Command.to_help_dict(ctx)` (and `Group.to_help_dict(ctx)`) plus a `@click.help_json_option()` decorator.

## Requirements
1. **`Command.to_help_dict(self, ctx: Context) -> dict[str, t.Any]` (`src/click/core.py`)**
   - Return a JSON-serializable dictionary describing the command:
     - `"name"`: `ctx.info_name or self.name`
     - `"help"`: `self.help`
     - `"short_help"`: `self.get_short_help_str()`
     - `"epilog"`: `self.epilog`
     - `"deprecated"`: `self.deprecated`
     - `"options"`: list of dicts for each non-hidden `Option` in `self.get_params(ctx)`:
       - `"name"`, `"opts"`, `"secondary_opts"`, `"type"` (`param.type.name`), `"required"`, `"default"` (JSON-safe: `None` if `UNSET` or callable, otherwise `list(default)` if tuple, else value if JSON-serializable or `str(default)`), `"is_flag"`, `"multiple"`, `"count"`, `"envvar"`, `"help"`
     - `"arguments"`: list of dicts for each `Argument` in `self.get_params(ctx)`:
       - `"name"`, `"type"` (`param.type.name`), `"required"`, `"nargs"`, `"default"` (same JSON-safe conversion)
   - Hidden options (`param.hidden is True`) must be omitted from `"options"`.

2. **`Group.to_help_dict(self, ctx: Context) -> dict[str, t.Any]` (`src/click/core.py`)**
   - Extend `super().to_help_dict(ctx)` with `"commands"`: a dict mapping each non-hidden subcommand name (from `self.list_commands(ctx)`) to `sub_cmd.to_help_dict(sub_ctx)`.
   - Hidden subcommands (`cmd.hidden is True`) must be omitted.

3. **`@click.help_json_option(*param_decls, **kwargs)` (`src/click/decorators.py`, exported in `src/click/__init__.py`)**
   - Pre-configured eager flag option defaulting to `("--help-json",)` (`is_flag=True`, `expose_value=False`, `is_eager=True`).
   - When enabled (and not `ctx.resilient_parsing`), prints `json.dumps(ctx.command.to_help_dict(ctx), indent=2)` via `echo(...)` and calls `ctx.exit()`.

4. **Compatibility**
   - All existing Click tests (including `test_info_dict.py`) must continue to pass.
"""

_CORE_TO_INFO_TARGET = """    def to_info_dict(self, ctx: Context) -> dict[str, t.Any]:
        return {
            "name": self.name,
            "params": [param.to_info_dict() for param in self.get_params(ctx)],
            "help": self.help,
            "epilog": self.epilog,
            "short_help": self.short_help,
            "hidden": self.hidden,
            "deprecated": self.deprecated,
        }"""

_CORE_TO_INFO_REPLACEMENT = """    def to_info_dict(self, ctx: Context) -> dict[str, t.Any]:
        return {
            "name": self.name,
            "params": [param.to_info_dict() for param in self.get_params(ctx)],
            "help": self.help,
            "epilog": self.epilog,
            "short_help": self.short_help,
            "hidden": self.hidden,
            "deprecated": self.deprecated,
        }

    def to_help_dict(self, ctx: Context) -> dict[str, t.Any]:
        def _safe_default(val: t.Any) -> t.Any:
            if val is UNSET or callable(val):
                return None
            if isinstance(val, tuple):
                return [_safe_default(v) for v in val]
            if isinstance(val, (str, int, float, bool)) or val is None:
                return val
            if isinstance(val, list):
                return [_safe_default(v) for v in val]
            if isinstance(val, dict):
                return {str(k): _safe_default(v) for k, v in val.items()}
            return str(val)

        options: list[dict[str, t.Any]] = []
        arguments: list[dict[str, t.Any]] = []
        for param in self.get_params(ctx):
            if isinstance(param, Option):
                if param.hidden:
                    continue
                options.append(
                    {
                        "name": param.name,
                        "opts": list(param.opts),
                        "secondary_opts": list(param.secondary_opts),
                        "type": param.type.name,
                        "required": param.required,
                        "default": _safe_default(param.default),
                        "is_flag": param.is_flag,
                        "multiple": param.multiple,
                        "count": param.count,
                        "envvar": param.envvar,
                        "help": param.help,
                    }
                )
            elif isinstance(param, Argument):
                arguments.append(
                    {
                        "name": param.name,
                        "type": param.type.name,
                        "required": param.required,
                        "nargs": param.nargs,
                        "default": _safe_default(param.default),
                    }
                )
        return {
            "name": ctx.info_name or self.name,
            "help": self.help,
            "short_help": self.get_short_help_str(),
            "epilog": self.epilog,
            "deprecated": self.deprecated,
            "options": options,
            "arguments": arguments,
        }"""

_GROUP_TO_INFO_TARGET = """        info_dict.update(commands=commands, chain=self.chain)
        return info_dict"""

_GROUP_TO_INFO_REPLACEMENT = """        info_dict.update(commands=commands, chain=self.chain)
        return info_dict

    def to_help_dict(self, ctx: Context) -> dict[str, t.Any]:
        help_dict = super().to_help_dict(ctx)
        commands: dict[str, dict[str, t.Any]] = {}
        for name in self.list_commands(ctx):
            command = self.get_command(ctx, name)
            if command is None or command.hidden:
                continue
            sub_ctx = ctx._make_sub_context(command)
            with sub_ctx.scope(cleanup=False):
                commands[name] = command.to_help_dict(sub_ctx)
        help_dict["commands"] = commands
        return help_dict"""

_DECORATORS_IMPORT_TARGET = """import inspect
import typing as t"""

_DECORATORS_IMPORT_REPLACEMENT = """import inspect
import json
import typing as t"""

_DECORATORS_HELP_TARGET = """    kwargs.setdefault("callback", show_help)

    return option(*param_decls, **kwargs)"""

_DECORATORS_HELP_REPLACEMENT = """    kwargs.setdefault("callback", show_help)

    return option(*param_decls, **kwargs)


def help_json_option(*param_decls: str, **kwargs: t.Any) -> t.Callable[[FC], FC]:
    \"\"\"Pre-configured ``--help-json`` option that prints structured JSON help and exits.\"\"\"

    def show_help_json(ctx: Context, param: Parameter, value: bool) -> None:
        if value and not ctx.resilient_parsing:
            import json

            echo(json.dumps(ctx.command.to_help_dict(ctx), indent=2), color=ctx.color)
            ctx.exit()

    if not param_decls:
        param_decls = ("--help-json",)

    kwargs.setdefault("is_flag", True)
    kwargs.setdefault("expose_value", False)
    kwargs.setdefault("is_eager", True)
    kwargs.setdefault("help", _("Show help as JSON and exit."))
    kwargs.setdefault("callback", show_help_json)

    return option(*param_decls, **kwargs)"""

_INIT_EXPORT_TARGET = """from .decorators import help_option as help_option"""
_INIT_EXPORT_REPLACEMENT = """from .decorators import help_json_option as help_json_option
from .decorators import help_option as help_option"""

FEATURE_TEST_CODE = '''import json
import click


def test_help_json_option_command(runner):
    @click.command()
    @click.help_json_option()
    @click.option("--count", type=int, default=3, help="Number of items.")
    @click.option("--secret", hidden=True)
    @click.argument("target")
    def cli(count, secret, target):
        """Process TARGET."""

    res = runner.invoke(cli, ["--help-json"])
    assert res.exit_code == 0
    data = json.loads(res.output)
    assert data["name"] == "cli"
    assert data["help"] == "Process TARGET."
    opt_names = [o["name"] for o in data["options"]]
    assert "count" in opt_names
    assert "secret" not in opt_names
    assert data["arguments"][0]["name"] == "target"
    assert data["arguments"][0]["required"] is True


def test_help_json_option_group_recursive(runner):
    @click.group()
    @click.help_json_option()
    def cli():
        """Root CLI."""

    @cli.command()
    @click.option("--verbose", is_flag=True)
    def run(verbose):
        """Run job."""

    @cli.command(hidden=True)
    def internal():
        """Hidden cmd."""

    res = runner.invoke(cli, ["--help-json"])
    assert res.exit_code == 0
    data = json.loads(res.output)
    assert "run" in data["commands"]
    assert "internal" not in data["commands"]
    assert data["commands"]["run"]["options"][0]["name"] == "verbose"


def test_help_json_callable_default_is_safe(runner):
    @click.command()
    @click.help_json_option()
    @click.option("--token", default=lambda: "dyn")
    def cli(token):
        pass

    res = runner.invoke(cli, ["--help-json"])
    assert res.exit_code == 0
    data = json.loads(res.output)
    token_opt = next(o for o in data["options"] if o["name"] == "token")
    assert token_opt["default"] is None
'''

TASK_SPEC = TaskSpec(
    slug="help-json-export",
    title="Add to_help_dict and @click.help_json_option",
    summary="Export recursive structured CLI help metadata as JSON.",
    category="introspection",
    difficulty="medium",
    tags=("click", "help", "json", "introspection"),
    instruction_md=INSTRUCTION_MD,
    edits=(
        TextEdit("src/click/core.py", _CORE_TO_INFO_TARGET, _CORE_TO_INFO_REPLACEMENT),
        TextEdit("src/click/core.py", _GROUP_TO_INFO_TARGET, _GROUP_TO_INFO_REPLACEMENT),
        TextEdit("src/click/decorators.py", _DECORATORS_HELP_TARGET, _DECORATORS_HELP_REPLACEMENT),
        TextEdit("src/click/__init__.py", _INIT_EXPORT_TARGET, _INIT_EXPORT_REPLACEMENT),
    ),
    feature_test_code=FEATURE_TEST_CODE,
    feature_test_names=(
        "tests/test_feature_help_json_export.py::test_help_json_option_command",
        "tests/test_feature_help_json_export.py::test_help_json_option_group_recursive",
        "tests/test_feature_help_json_export.py::test_help_json_callable_default_is_safe",
    ),
    regression_test_files=(
        "tests/test_formatting.py",
        "tests/test_info_dict.py",
        "tests/test_imports.py",
    ),
    mutants=(
        MutantSpec(
            name="include-hidden-items",
            description="Includes hidden options and hidden subcommands in to_help_dict.",
            edits=(
                TextEdit(
                    "src/click/core.py",
                    _CORE_TO_INFO_TARGET,
                    _CORE_TO_INFO_REPLACEMENT.replace("if param.hidden:\n                    continue", "if False:\n                    continue"),
                ),
                TextEdit(
                    "src/click/core.py",
                    _GROUP_TO_INFO_TARGET,
                    _GROUP_TO_INFO_REPLACEMENT.replace("if command is None or command.hidden:", "if command is None:"),
                ),
                TextEdit("src/click/decorators.py", _DECORATORS_HELP_TARGET, _DECORATORS_HELP_REPLACEMENT),
                TextEdit("src/click/__init__.py", _INIT_EXPORT_TARGET, _INIT_EXPORT_REPLACEMENT),
            ),
        ),
        MutantSpec(
            name="crash-on-callable-default",
            description="Passes callable defaults straight into json.dumps without sanitization.",
            edits=(
                TextEdit(
                    "src/click/core.py",
                    _CORE_TO_INFO_TARGET,
                    _CORE_TO_INFO_REPLACEMENT.replace("if val is UNSET or callable(val):", "if val is UNSET:"),
                ),
                TextEdit("src/click/core.py", _GROUP_TO_INFO_TARGET, _GROUP_TO_INFO_REPLACEMENT),
                TextEdit("src/click/decorators.py", _DECORATORS_HELP_TARGET, _DECORATORS_HELP_REPLACEMENT),
                TextEdit("src/click/__init__.py", _INIT_EXPORT_TARGET, _INIT_EXPORT_REPLACEMENT),
            ),
        ),
    ),
)

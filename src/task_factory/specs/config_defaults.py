"""Task 5 specification: TOML/JSON config-file default_map loader decorator."""

from __future__ import annotations

from task_factory.patcher import TextEdit
from task_factory.specs.base import MutantSpec, TaskSpec

INSTRUCTION_MD = """# Feature Request: `@click.config_file_option` for TOML & JSON Defaults

## Summary
Add a `@click.config_file_option` decorator in `click.decorators` (exported as `click.config_file_option`) that loads default parameter values from a `.toml` or `.json` file into `ctx.default_map`.

## Requirements
1. **API Surface (`src/click/decorators.py`, exported in `src/click/__init__.py`)**
   - `config_file_option(*param_decls: str, section: str | None = None, **kwargs: t.Any) -> t.Callable[[FC], FC]`
   - Defaults `param_decls` to `("--config",)` if omitted.
   - Pre-configures an eager option (`is_eager=True`, `expose_value=False`, `type=Path(exists=True, dir_okay=False, readable=True)` unless overridden in `kwargs`).

2. **Config Loading & Section Lookup**
   - In the eager callback, if `value is None` or `ctx.resilient_parsing`, do nothing.
   - Load `.toml` files using stdlib `tomllib.loads` (UTF-8) and `.json` files using `json.loads` (UTF-8), matching suffix case-insensitively.
   - Raise `BadParameter` if:
     - the file extension is not `.toml` or `.json`,
     - TOML/JSON parsing fails,
     - the top-level parsed value (or resolved `section`) is not a `dict`.
   - If `section` is provided (e.g., `"tool.myapp"`), traverse dot-separated keys; if any key is missing, treat the loaded defaults as `{}`.

3. **`default_map` Merging & Precedence**
   - Deep-merge the loaded dictionary into `ctx.default_map` (preserving existing `ctx.default_map` keys not overridden by the config file, and recursively merging nested dicts for subcommands).
   - Because `ctx.default_map` is populated eagerly, Click's standard precedence must hold:
     `CLI option > environment variable > config file (DEFAULT_MAP) > code default`.

4. **Compatibility**
   - All existing Click tests must continue to pass.
"""

_DECORATORS_IMPORT_TARGET = """import inspect
import typing as t"""

_DECORATORS_IMPORT_REPLACEMENT = """import inspect
import json
import tomllib
import typing as t
from pathlib import Path as _FsPath"""

_DECORATORS_BODY_TARGET = """    kwargs.setdefault("callback", show_help)

    return option(*param_decls, **kwargs)"""

_DECORATORS_BODY_REPLACEMENT = """    kwargs.setdefault("callback", show_help)

    return option(*param_decls, **kwargs)


def _deep_merge_dicts(
    base: dict[str, t.Any], updates: dict[str, t.Any]
) -> dict[str, t.Any]:
    merged = dict(base)
    for key, val in updates.items():
        if isinstance(val, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge_dicts(merged[key], val)
        else:
            merged[key] = val
    return merged


def config_file_option(
    *param_decls: str,
    section: str | None = None,
    **kwargs: t.Any,
) -> t.Callable[[FC], FC]:
    \"\"\"Pre-configured ``--config`` option that loads TOML/JSON into ``ctx.default_map``.\"\"\"
    from .exceptions import BadParameter
    from .types import Path as ClickPath

    def load_config(ctx: Context, param: Parameter, value: t.Any) -> None:
        if value is None or ctx.resilient_parsing:
            return

        import json
        import tomllib
        from pathlib import Path as _FsPath

        path = _FsPath(value)
        suffix = path.suffix.lower()
        raw_text = path.read_text(encoding="utf-8")

        if suffix == ".toml":
            try:
                data: t.Any = tomllib.loads(raw_text)
            except tomllib.TOMLDecodeError as exc:
                raise BadParameter(
                    f"Invalid TOML config file {str(path)!r}: {exc}",
                    ctx=ctx,
                    param=param,
                ) from exc
        elif suffix == ".json":
            try:
                data = json.loads(raw_text)
            except json.JSONDecodeError as exc:
                raise BadParameter(
                    f"Invalid JSON config file {str(path)!r}: {exc}",
                    ctx=ctx,
                    param=param,
                ) from exc
        else:
            raise BadParameter(
                f"Unsupported config file format {suffix!r}. Expected .toml or .json.",
                ctx=ctx,
                param=param,
            )

        if not isinstance(data, dict):
            raise BadParameter(
                "Config file root must be a mapping.", ctx=ctx, param=param
            )

        if section:
            current: t.Any = data
            for part in section.split("."):
                if not isinstance(current, dict):
                    raise BadParameter(
                        f"Config section {section!r} is not a mapping.",
                        ctx=ctx,
                        param=param,
                    )
                if part not in current:
                    current = {}
                    break
                current = current[part]
            if not isinstance(current, dict):
                raise BadParameter(
                    f"Config section {section!r} must be a mapping.",
                    ctx=ctx,
                    param=param,
                )
            data = current

        existing = dict(ctx.default_map) if ctx.default_map else {}
        ctx.default_map = _deep_merge_dicts(existing, data)

    if not param_decls:
        param_decls = ("--config",)

    kwargs.setdefault(
        "type", ClickPath(exists=True, dir_okay=False, readable=True)
    )
    kwargs.setdefault("expose_value", False)
    kwargs.setdefault("is_eager", True)
    kwargs.setdefault("help", _("Read option defaults from a TOML or JSON config file."))
    kwargs.setdefault("callback", load_config)

    return option(*param_decls, **kwargs)"""

_INIT_EXPORT_TARGET = """from .decorators import confirmation_option as confirmation_option"""
_INIT_EXPORT_REPLACEMENT = """from .decorators import config_file_option as config_file_option
from .decorators import confirmation_option as confirmation_option"""

FEATURE_TEST_CODE = '''import json
import click


def test_config_file_toml_and_precedence(runner, tmp_path):
    cfg = tmp_path / "app.toml"
    cfg.write_text('host = "cfg.local"\\nport = 9000\\n', encoding="utf-8")

    @click.command()
    @click.config_file_option()
    @click.option("--host", default="default.local", envvar="APP_HOST")
    @click.option("--port", type=int, default=8000)
    def cli(host, port):
        click.echo(f"{host}:{port}")

    # Config overrides code default
    res_cfg = runner.invoke(cli, ["--config", str(cfg)])
    assert res_cfg.exit_code == 0
    assert res_cfg.output.strip() == "cfg.local:9000"

    # Envvar overrides config
    res_env = runner.invoke(cli, ["--config", str(cfg)], env={"APP_HOST": "env.local"})
    assert res_env.exit_code == 0
    assert res_env.output.strip() == "env.local:9000"

    # CLI overrides both envvar and config
    res_cli = runner.invoke(
        cli,
        ["--config", str(cfg), "--host", "cli.local", "--port", "7000"],
        env={"APP_HOST": "env.local"},
    )
    assert res_cli.exit_code == 0
    assert res_cli.output.strip() == "cli.local:7000"


def test_config_file_json_section_and_subcommands(runner, tmp_path):
    cfg = tmp_path / "pyproject.json"
    cfg.write_text(
        json.dumps({"tool": {"myapp": {"serve": {"workers": 4}}}}),
        encoding="utf-8",
    )

    @click.group()
    @click.config_file_option(section="tool.myapp")
    def cli():
        pass

    @cli.command()
    @click.option("--workers", type=int, default=1)
    def serve(workers):
        click.echo(f"workers={workers}")

    res = runner.invoke(cli, ["--config", str(cfg), "serve"])
    assert res.exit_code == 0
    assert res.output.strip() == "workers=4"


def test_config_file_invalid_format_and_syntax(runner, tmp_path):
    bad_ext = tmp_path / "app.yaml"
    bad_ext.write_text("host: x\\n", encoding="utf-8")

    bad_toml = tmp_path / "broken.toml"
    bad_toml.write_text("host = [unclosed\\n", encoding="utf-8")

    @click.command()
    @click.config_file_option()
    @click.option("--host", default="a")
    def cli(host):
        click.echo(host)

    assert runner.invoke(cli, ["--config", str(bad_ext)]).exit_code == 2
    assert runner.invoke(cli, ["--config", str(bad_toml)]).exit_code == 2


def test_config_file_is_eager_before_other_callbacks(runner, tmp_path):
    cfg = tmp_path / "eager.toml"
    cfg.write_text('host = "from-cfg"\\n', encoding="utf-8")

    def inspect_default(ctx, param, value):
        if value:
            click.echo(f"seen={ctx.lookup_default('host')}")
        return value

    @click.command()
    @click.option("--check", is_flag=True, callback=inspect_default)
    @click.config_file_option()
    @click.option("--host", default="fallback")
    def cli(check, host):
        pass

    res = runner.invoke(cli, ["--check", "--config", str(cfg)])
    assert res.exit_code == 0
    assert "seen=from-cfg" in res.output
'''

TASK_SPEC = TaskSpec(
    slug="toml-config-defaults",
    title="Add @click.config_file_option for TOML and JSON defaults",
    summary="Load TOML/JSON configuration files into ctx.default_map via an eager option.",
    category="configuration",
    difficulty="medium",
    tags=("click", "config", "toml", "json", "default_map"),
    instruction_md=INSTRUCTION_MD,
    edits=(
        TextEdit("src/click/decorators.py", _DECORATORS_BODY_TARGET, _DECORATORS_BODY_REPLACEMENT),
        TextEdit("src/click/__init__.py", _INIT_EXPORT_TARGET, _INIT_EXPORT_REPLACEMENT),
    ),
    feature_test_code=FEATURE_TEST_CODE,
    feature_test_names=(
        "tests/test_feature_toml_config_defaults.py::test_config_file_toml_and_precedence",
        "tests/test_feature_toml_config_defaults.py::test_config_file_json_section_and_subcommands",
        "tests/test_feature_toml_config_defaults.py::test_config_file_invalid_format_and_syntax",
        "tests/test_feature_toml_config_defaults.py::test_config_file_is_eager_before_other_callbacks",
    ),
    regression_test_files=(
        "tests/test_defaults.py",
        "tests/test_options.py",
        "tests/test_imports.py",
    ),
    mutants=(
        MutantSpec(
            name="not-eager-option",
            description="Sets is_eager=False so default_map is populated too late for other options.",
            edits=(
                TextEdit(
                    "src/click/decorators.py",
                    _DECORATORS_BODY_TARGET,
                    _DECORATORS_BODY_REPLACEMENT.replace(
                        'kwargs.setdefault("is_eager", True)',
                        'kwargs.setdefault("is_eager", False)',
                    ),
                ),
                TextEdit("src/click/__init__.py", _INIT_EXPORT_TARGET, _INIT_EXPORT_REPLACEMENT),
            ),
        ),
        MutantSpec(
            name="ignore-section-parameter",
            description="Ignores the dotted section parameter and uses the root config dict.",
            edits=(
                TextEdit(
                    "src/click/decorators.py",
                    _DECORATORS_BODY_TARGET,
                    _DECORATORS_BODY_REPLACEMENT.replace("if section:", "if False and section:"),
                ),
                TextEdit("src/click/__init__.py", _INIT_EXPORT_TARGET, _INIT_EXPORT_REPLACEMENT),
            ),
        ),
    ),
)

"""Task 1 specification: Mutually exclusive options with ParameterSource awareness."""

from __future__ import annotations

from task_factory.patcher import TextEdit
from task_factory.specs.base import MutantSpec, TaskSpec

INSTRUCTION_MD = """# Feature Request: Mutually Exclusive Options

## Summary
Add built-in support for declaring mutually exclusive options on `click.Option` (and `@click.option`).

## Requirements
1. **API Surface (`click.Option` / `@click.option`)**
   - Add an optional keyword parameter `mutually_exclusive: Sequence[str] | None = None` to `Option.__init__` (stored on `self.mutually_exclusive` as a `list[str]`, defaulting to `[]`).
   - Because `@click.option(...)` forwards `**attrs` to `Option`, `@click.option(..., mutually_exclusive=["other"])` must work seamlessly.

2. **Conflict Detection (`Command.parse_args`)**
   - During `Command.parse_args`, after all parameters are processed into `ctx.params`, check all `Option` parameters returned by `self.get_params(ctx)`.
   - Only consider an option "provided" if `ctx.get_parameter_source(param.name)` is one of:
     - `ParameterSource.COMMANDLINE`
     - `ParameterSource.ENVIRONMENT`
     - `ParameterSource.DEFAULT_MAP`
   - Options whose source is `ParameterSource.DEFAULT` or `None` must **not** trigger a mutual-exclusion conflict, even if they have a non-`None` default value (e.g., `default="text"` or `is_flag=True, default=False`).
   - If option `A` lists `B` in `A.mutually_exclusive` and both `A` and `B` were provided from non-default sources, raise `click.UsageError` with a clear message naming both conflicting options (e.g., `Illegal usage: option 'a' is mutually exclusive with 'b'.`).
   - Symmetry: if `A` declares `mutually_exclusive=["b"]`, passing both `--a` and `--b` must fail even if `B` does not list `"a"`.
   - Flag options (`is_flag=True`), `multiple=True` options, and envvar-sourced options must all be checked via `ParameterSource`.

3. **Compatibility**
   - Existing `Command.to_info_dict` output and all existing Click tests must remain unchanged and passing.
"""

_CORE_PARSE_TARGET = """        for name, value in ctx.params.items():
            if value is UNSET:
                ctx.params[name] = None"""

_CORE_PARSE_REPLACEMENT = """        for name, value in ctx.params.items():
            if value is UNSET:
                ctx.params[name] = None

        if not ctx.resilient_parsing:
            _explicit_sources = {
                ParameterSource.COMMANDLINE,
                ParameterSource.ENVIRONMENT,
                ParameterSource.DEFAULT_MAP,
            }
            _provided_names = {
                p.name
                for p in self.get_params(ctx)
                if p.name is not None
                and ctx.get_parameter_source(p.name) in _explicit_sources
            }
            for p in self.get_params(ctx):
                if (
                    isinstance(p, Option)
                    and p.name in _provided_names
                    and p.mutually_exclusive
                ):
                    for other in p.mutually_exclusive:
                        if other != p.name and other in _provided_names:
                            raise UsageError(
                                f"Illegal usage: option {p.name!r} is mutually exclusive with {other!r}.",
                                ctx=ctx,
                            )"""

_CORE_OPTION_ATTR_TARGET = """    show_choices: bool
    show_envvar: bool"""

_CORE_OPTION_ATTR_REPLACEMENT = """    show_choices: bool
    show_envvar: bool
    mutually_exclusive: list[str]"""

_CORE_OPTION_INIT_TARGET = """        show_choices: bool = True,
        show_envvar: bool = False,
        deprecated: bool | str = False,
        **attrs: t.Any,
    ) -> None:"""

_CORE_OPTION_INIT_REPLACEMENT = """        show_choices: bool = True,
        show_envvar: bool = False,
        deprecated: bool | str = False,
        mutually_exclusive: cabc.Sequence[str] | None = None,
        **attrs: t.Any,
    ) -> None:
        self.mutually_exclusive = list(mutually_exclusive) if mutually_exclusive else []"""

FEATURE_TEST_CODE = '''import click


def test_mutually_exclusive_cli_conflict(runner):
    @click.command()
    @click.option("--json", "as_json", is_flag=True, mutually_exclusive=["as_yaml"])
    @click.option("--yaml", "as_yaml", is_flag=True, mutually_exclusive=["as_json"])
    def cmd(as_json, as_yaml):
        click.echo(f"{as_json},{as_yaml}")

    res_ok = runner.invoke(cmd, ["--json"])
    assert res_ok.exit_code == 0
    assert res_ok.output.strip() == "True,False"

    res_err = runner.invoke(cmd, ["--json", "--yaml"])
    assert res_err.exit_code == 2
    assert "mutually exclusive" in res_err.output
    assert "as_json" in res_err.output
    assert "as_yaml" in res_err.output


def test_mutually_exclusive_defaults_do_not_conflict(runner):
    @click.command()
    @click.option("--host", default="localhost", mutually_exclusive=["socket"])
    @click.option("--socket", default="/tmp/app.sock")
    def cmd(host, socket):
        click.echo(f"{host}|{socket}")

    res_default = runner.invoke(cmd, [])
    assert res_default.exit_code == 0
    assert res_default.output.strip() == "localhost|/tmp/app.sock"

    res_one = runner.invoke(cmd, ["--host", "127.0.0.1"])
    assert res_one.exit_code == 0

    res_both = runner.invoke(cmd, ["--host", "127.0.0.1", "--socket", "/var/run/s"])
    assert res_both.exit_code == 2
    assert "mutually exclusive" in res_both.output


def test_mutually_exclusive_asymmetric_declaration(runner):
    @click.command()
    @click.option("--fast", is_flag=True, mutually_exclusive=["thorough"])
    @click.option("--thorough", is_flag=True)
    def cmd(fast, thorough):
        click.echo("ok")

    res = runner.invoke(cmd, ["--fast", "--thorough"])
    assert res.exit_code == 2
    assert "fast" in res.output
    assert "thorough" in res.output


def test_mutually_exclusive_with_envvar(runner):
    @click.command()
    @click.option("--token", envvar="APP_TOKEN", mutually_exclusive=["keyfile"])
    @click.option("--keyfile")
    def cmd(token, keyfile):
        click.echo("ok")

    res_env_only = runner.invoke(cmd, [], env={"APP_TOKEN": "secret"})
    assert res_env_only.exit_code == 0

    res_conflict = runner.invoke(
        cmd, ["--keyfile", "id.pem"], env={"APP_TOKEN": "secret"}
    )
    assert res_conflict.exit_code == 2
    assert "mutually exclusive" in res_conflict.output


def test_mutually_exclusive_with_default_map(runner):
    @click.command()
    @click.option("--a", mutually_exclusive=["b"])
    @click.option("--b")
    def cmd(a, b):
        click.echo("ok")

    res = runner.invoke(cmd, ["--b", "2"], default_map={"a": "1"})
    assert res.exit_code == 2
    assert "mutually exclusive" in res.output
'''

TASK_SPEC = TaskSpec(
    slug="mutually-exclusive-options",
    title="Add mutually_exclusive support to click.Option",
    summary="Support mutually_exclusive option constraints with ParameterSource awareness.",
    category="cli-validation",
    difficulty="medium",
    tags=("click", "options", "validation", "parameter-source"),
    instruction_md=INSTRUCTION_MD,
    edits=(
        TextEdit(
            rel_path="src/click/core.py",
            target=_CORE_PARSE_TARGET,
            replacement=_CORE_PARSE_REPLACEMENT,
        ),
        TextEdit(
            rel_path="src/click/core.py",
            target=_CORE_OPTION_ATTR_TARGET,
            replacement=_CORE_OPTION_ATTR_REPLACEMENT,
        ),
        TextEdit(
            rel_path="src/click/core.py",
            target=_CORE_OPTION_INIT_TARGET,
            replacement=_CORE_OPTION_INIT_REPLACEMENT,
        ),
    ),
    feature_test_code=FEATURE_TEST_CODE,
    feature_test_names=(
        "tests/test_feature_mutually_exclusive_options.py::test_mutually_exclusive_cli_conflict",
        "tests/test_feature_mutually_exclusive_options.py::test_mutually_exclusive_defaults_do_not_conflict",
        "tests/test_feature_mutually_exclusive_options.py::test_mutually_exclusive_asymmetric_declaration",
        "tests/test_feature_mutually_exclusive_options.py::test_mutually_exclusive_with_envvar",
        "tests/test_feature_mutually_exclusive_options.py::test_mutually_exclusive_with_default_map",
    ),
    regression_test_files=(
        "tests/test_options.py",
        "tests/test_defaults.py",
        "tests/test_info_dict.py",
    ),
    mutants=(
        MutantSpec(
            name="ignore-parameter-source",
            description="Checks ctx.params truthiness instead of ParameterSource, breaking default values.",
            edits=(
                TextEdit(
                    rel_path="src/click/core.py",
                    target=_CORE_PARSE_TARGET,
                    replacement="""        for name, value in ctx.params.items():
            if value is UNSET:
                ctx.params[name] = None

        if not ctx.resilient_parsing:
            _provided_names = {
                p.name
                for p in self.get_params(ctx)
                if p.name is not None and ctx.params.get(p.name) is not None
            }
            for p in self.get_params(ctx):
                if isinstance(p, Option) and p.name in _provided_names and p.mutually_exclusive:
                    for other in p.mutually_exclusive:
                        if other != p.name and other in _provided_names:
                            raise UsageError(
                                f"Illegal usage: option {p.name!r} is mutually exclusive with {other!r}.",
                                ctx=ctx,
                            )""",
                ),
                TextEdit(
                    rel_path="src/click/core.py",
                    target=_CORE_OPTION_ATTR_TARGET,
                    replacement=_CORE_OPTION_ATTR_REPLACEMENT,
                ),
                TextEdit(
                    rel_path="src/click/core.py",
                    target=_CORE_OPTION_INIT_TARGET,
                    replacement=_CORE_OPTION_INIT_REPLACEMENT,
                ),
            ),
        ),
        MutantSpec(
            name="skip-envvar-source",
            description="Only checks COMMANDLINE source, ignoring ENVIRONMENT and DEFAULT_MAP conflicts.",
            edits=(
                TextEdit(
                    rel_path="src/click/core.py",
                    target=_CORE_PARSE_TARGET,
                    replacement="""        for name, value in ctx.params.items():
            if value is UNSET:
                ctx.params[name] = None

        if not ctx.resilient_parsing:
            _provided_names = {
                p.name
                for p in self.get_params(ctx)
                if p.name is not None
                and ctx.get_parameter_source(p.name) == ParameterSource.COMMANDLINE
            }
            for p in self.get_params(ctx):
                if isinstance(p, Option) and p.name in _provided_names and p.mutually_exclusive:
                    for other in p.mutually_exclusive:
                        if other != p.name and other in _provided_names:
                            raise UsageError(
                                f"Illegal usage: option {p.name!r} is mutually exclusive with {other!r}.",
                                ctx=ctx,
                            )""",
                ),
                TextEdit(
                    rel_path="src/click/core.py",
                    target=_CORE_OPTION_ATTR_TARGET,
                    replacement=_CORE_OPTION_ATTR_REPLACEMENT,
                ),
                TextEdit(
                    rel_path="src/click/core.py",
                    target=_CORE_OPTION_INIT_TARGET,
                    replacement=_CORE_OPTION_INIT_REPLACEMENT,
                ),
            ),
        ),
    ),
)

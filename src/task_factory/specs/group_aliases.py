"""Task 2 specification: Command aliases on click.Command and click.Group."""

from __future__ import annotations

from task_factory.patcher import TextEdit
from task_factory.specs.base import MutantSpec, TaskSpec

INSTRUCTION_MD = """# Feature Request: Command Aliases on `click.Group`

## Summary
Add native support for command aliases in `click.Command` and `click.Group`.

## Requirements
1. **`Command` (`src/click/core.py`)**
   - Add `aliases: cabc.Sequence[str] | None = None` to `Command.__init__` and store `self.aliases: tuple[str, ...] = tuple(aliases) if aliases else ()`.
   - Because `@group.command(...)` and `@group.group(...)` forward kwargs to `Command`/`Group`, `@group.command(aliases=["c", "co"])` and `@group.group(aliases=["g"])` must work automatically.

2. **Registration & Collision Detection (`Group`)**
   - Update `Group.add_command(self, cmd: Command, name: str | None = None, aliases: cabc.Sequence[str] | None = None) -> None`.
   - Maintain a mapping of registered aliases to canonical command names (`self._aliases: dict[str, str]`).
   - Also register aliases for any initial `commands` passed to `Group.__init__`.
   - If `aliases` is explicitly passed to `add_command`, use those aliases (and update `cmd.aliases = tuple(aliases)` if `aliases` is provided); otherwise use `cmd.aliases`.
   - Raise `ValueError` if:
     - `name` collides with an existing alias, or
     - any alias equals `name`, collides with an existing command name in `self.commands`, or collides with an existing alias in `self._aliases`.

3. **Resolution & Help Formatting (`Group`)**
   - `Group.get_command(self, ctx: Context, cmd_name: str) -> Command | None`: resolve `cmd_name` from `self.commands` first, or fall back to `self._aliases` to return the canonical `Command`.
   - `Group.list_commands(self, ctx: Context)` must still return only canonical command names (not duplicates for aliases).
   - `Group.format_commands(self, ctx: Context, formatter: HelpFormatter)`: if a command has aliases, display them alongside the canonical command name as `f"{subcommand} ({', '.join(cmd.aliases)})"`; if a command has no aliases, display `subcommand` unchanged.

4. **Compatibility**
   - Existing `Command.to_info_dict` output and all existing Click tests must remain unchanged and passing.
"""

_CMD_ATTR_TARGET = """    hidden: bool
    deprecated: bool | str"""

_CMD_ATTR_REPLACEMENT = """    hidden: bool
    deprecated: bool | str
    aliases: tuple[str, ...]"""

_CMD_INIT_TARGET = """        hidden: bool = False,
        deprecated: bool | str = False,
    ) -> None:"""

_CMD_INIT_REPLACEMENT = """        hidden: bool = False,
        deprecated: bool | str = False,
        aliases: cabc.Sequence[str] | None = None,
    ) -> None:"""

_CMD_INIT_ASSIGN_TARGET = """        self.hidden = hidden
        self.deprecated = deprecated"""

_CMD_INIT_ASSIGN_REPLACEMENT = """        self.hidden = hidden
        self.deprecated = deprecated
        self.aliases = tuple(aliases) if aliases else ()"""

_GROUP_INIT_TARGET = """        #: The registered subcommands by their exported names.
        self.commands = commands"""

_GROUP_INIT_REPLACEMENT = """        #: The registered subcommands by their exported names.
        self.commands = commands
        self._aliases: dict[str, str] = {}
        for cmd_name, cmd_obj in list(self.commands.items()):
            for alias in cmd_obj.aliases:
                if alias == cmd_name or alias in self.commands or alias in self._aliases:
                    raise ValueError(f"Command or alias {alias!r} is already registered.")
                self._aliases[alias] = cmd_name"""

_GROUP_ADD_TARGET = """    def add_command(self, cmd: Command, name: str | None = None) -> None:
        \"\"\"Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        \"\"\"
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd"""

_GROUP_ADD_REPLACEMENT = """    def add_command(
        self,
        cmd: Command,
        name: str | None = None,
        aliases: cabc.Sequence[str] | None = None,
    ) -> None:
        \"\"\"Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        \"\"\"
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        effective_aliases = tuple(aliases) if aliases is not None else cmd.aliases
        if name in self._aliases:
            raise ValueError(f"Command name {name!r} collides with an existing alias.")
        for alias in effective_aliases:
            if alias == name or alias in self.commands or alias in self._aliases:
                raise ValueError(f"Command or alias {alias!r} is already registered.")
        _check_nested_chain(self, name, cmd, register=True)
        if aliases is not None:
            cmd.aliases = effective_aliases
        self.commands[name] = cmd
        for alias in effective_aliases:
            self._aliases[alias] = name"""

_GROUP_GET_TARGET = """    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        \"\"\"Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        \"\"\"
        return self.commands.get(cmd_name)"""

_GROUP_GET_REPLACEMENT = """    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        \"\"\"Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        \"\"\"
        cmd = self.commands.get(cmd_name)
        if cmd is not None:
            return cmd
        canonical = self._aliases.get(cmd_name)
        if canonical is not None:
            return self.commands.get(canonical)
        return None"""

_GROUP_FMT_TARGET = """            commands.append((subcommand, cmd))

        # allow for 3 times the default spacing
        if len(commands):
            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)

            rows = []
            for subcommand, cmd in commands:
                help = cmd.get_short_help_str(limit)
                rows.append((subcommand, help))"""

_GROUP_FMT_REPLACEMENT = """            label = (
                f"{subcommand} ({', '.join(cmd.aliases)})"
                if cmd.aliases
                else subcommand
            )
            commands.append((label, cmd))

        # allow for 3 times the default spacing
        if len(commands):
            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)

            rows = []
            for label, cmd in commands:
                help = cmd.get_short_help_str(limit)
                rows.append((label, help))"""

FEATURE_TEST_CODE = '''import pytest
import click


def test_group_command_alias_invocation(runner):
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["d", "dep"])
    @click.argument("env")
    def deploy(env):
        """Deploy the app."""
        click.echo(f"deploy:{env}")

    for name in ("deploy", "d", "dep"):
        res = runner.invoke(cli, [name, "prod"])
        assert res.exit_code == 0
        assert res.output.strip() == "deploy:prod"


def test_group_alias_help_formatting(runner):
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["co", "c"])
    def checkout():
        """Switch branches."""

    @cli.command()
    def status():
        """Show status."""

    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    assert "checkout (co, c)" in res.output
    assert "status" in res.output
    # Canonical listing only; aliases should not appear as separate rows.
    assert res.output.count("Switch branches.") == 1


def test_group_alias_collision_raises(runner):
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["s"])
    def status():
        pass

    with pytest.raises(ValueError):
        @cli.command()
        def s():
            pass

    with pytest.raises(ValueError):
        @cli.command(aliases=["status"])
        def other():
            pass


def test_nested_group_aliases(runner):
    @click.group()
    def cli():
        pass

    @cli.group(aliases=["db"])
    def database():
        pass

    @database.command(aliases=["m"])
    def migrate():
        click.echo("migrated")

    res = runner.invoke(cli, ["db", "m"])
    assert res.exit_code == 0
    assert res.output.strip() == "migrated"
'''

TASK_SPEC = TaskSpec(
    slug="group-command-aliases",
    title="Add command aliases to click.Command and click.Group",
    summary="Support command aliases, collision detection, and help formatting on Group.",
    category="cli-routing",
    difficulty="medium",
    tags=("click", "group", "aliases", "help"),
    instruction_md=INSTRUCTION_MD,
    edits=(
        TextEdit("src/click/core.py", _CMD_ATTR_TARGET, _CMD_ATTR_REPLACEMENT),
        TextEdit("src/click/core.py", _CMD_INIT_TARGET, _CMD_INIT_REPLACEMENT),
        TextEdit("src/click/core.py", _CMD_INIT_ASSIGN_TARGET, _CMD_INIT_ASSIGN_REPLACEMENT),
        TextEdit("src/click/core.py", _GROUP_INIT_TARGET, _GROUP_INIT_REPLACEMENT),
        TextEdit("src/click/core.py", _GROUP_ADD_TARGET, _GROUP_ADD_REPLACEMENT),
        TextEdit("src/click/core.py", _GROUP_GET_TARGET, _GROUP_GET_REPLACEMENT),
        TextEdit("src/click/core.py", _GROUP_FMT_TARGET, _GROUP_FMT_REPLACEMENT),
    ),
    feature_test_code=FEATURE_TEST_CODE,
    feature_test_names=(
        "tests/test_feature_group_command_aliases.py::test_group_command_alias_invocation",
        "tests/test_feature_group_command_aliases.py::test_group_alias_help_formatting",
        "tests/test_feature_group_command_aliases.py::test_group_alias_collision_raises",
        "tests/test_feature_group_command_aliases.py::test_nested_group_aliases",
    ),
    regression_test_files=(
        "tests/test_commands.py",
        "tests/test_formatting.py",
        "tests/test_info_dict.py",
    ),
    mutants=(
        MutantSpec(
            name="no-alias-resolution",
            description="Registers aliases but forgets to resolve them in Group.get_command.",
            edits=(
                TextEdit("src/click/core.py", _CMD_ATTR_TARGET, _CMD_ATTR_REPLACEMENT),
                TextEdit("src/click/core.py", _CMD_INIT_TARGET, _CMD_INIT_REPLACEMENT),
                TextEdit("src/click/core.py", _CMD_INIT_ASSIGN_TARGET, _CMD_INIT_ASSIGN_REPLACEMENT),
                TextEdit("src/click/core.py", _GROUP_INIT_TARGET, _GROUP_INIT_REPLACEMENT),
                TextEdit("src/click/core.py", _GROUP_ADD_TARGET, _GROUP_ADD_REPLACEMENT),
                TextEdit("src/click/core.py", _GROUP_FMT_TARGET, _GROUP_FMT_REPLACEMENT),
            ),
        ),
        MutantSpec(
            name="no-collision-check",
            description="Allows registering duplicate aliases or colliding command names without raising ValueError.",
            edits=(
                TextEdit("src/click/core.py", _CMD_ATTR_TARGET, _CMD_ATTR_REPLACEMENT),
                TextEdit("src/click/core.py", _CMD_INIT_TARGET, _CMD_INIT_REPLACEMENT),
                TextEdit("src/click/core.py", _CMD_INIT_ASSIGN_TARGET, _CMD_INIT_ASSIGN_REPLACEMENT),
                TextEdit("src/click/core.py", _GROUP_INIT_TARGET, _GROUP_INIT_REPLACEMENT),
                TextEdit(
                    "src/click/core.py",
                    _GROUP_ADD_TARGET,
                    """    def add_command(
        self,
        cmd: Command,
        name: str | None = None,
        aliases: cabc.Sequence[str] | None = None,
    ) -> None:
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        effective_aliases = tuple(aliases) if aliases is not None else cmd.aliases
        _check_nested_chain(self, name, cmd, register=True)
        if aliases is not None:
            cmd.aliases = effective_aliases
        self.commands[name] = cmd
        for alias in effective_aliases:
            self._aliases[alias] = name""",
                ),
                TextEdit("src/click/core.py", _GROUP_GET_TARGET, _GROUP_GET_REPLACEMENT),
                TextEdit("src/click/core.py", _GROUP_FMT_TARGET, _GROUP_FMT_REPLACEMENT),
            ),
        ),
    ),
)

# Feature Request: Command Aliases on `click.Group`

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

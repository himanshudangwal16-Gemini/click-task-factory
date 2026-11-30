# Feature Request: Structured Help JSON Export (`to_help_dict` & `@click.help_json_option`)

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

# Feature Request: `@click.config_file_option` for TOML & JSON Defaults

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

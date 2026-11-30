# Feature Request: Mutually Exclusive Options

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

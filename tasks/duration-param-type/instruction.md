# Feature Request: `click.Duration` Parameter Type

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

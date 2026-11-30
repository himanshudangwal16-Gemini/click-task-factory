# Technical Notes — Click Coding Task Factory

## 1. Design Decisions

- **Declarative Blueprints + Clean-Checkout Diff Synthesis:** Rather than hand-authoring task directories or storing brittle static patch files, each task is defined as a declarative `TaskSpec` (`src/task_factory/specs/`). At generation time, `patcher.py` validates every `TextEdit` against the clean `pallets/click` checkout (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), requires an exact unique match (`count == 1`), and synthesizes a deterministic `git`-style unified diff via Python's `difflib.unified_diff`.
- **Byte-for-Byte Reproducibility:** `emitter.py` normalizes all outputs to LF line endings, sorts JSON keys (`sort_keys=True`), and avoids timestamps or random UUIDs. `verify-repro` confirms all 45 generated files have identical SHA-256 hashes across consecutive runs.
- **Reward Rules & Crash Prevention:** `tests/test.sh` runs `pass_to_pass` regression suites and `fail_to_pass` feature tests with `--junitxml`, parses XML counts in Python, enforces:
  - any regression failure -> `0.0`
  - all feature tests passing -> `1.0`
  - otherwise -> `passed_feature / total_feature`
  and writes `/logs/verifier/reward.txt` before exiting `0`, preventing `null` rewards from pytest exit codes.
- **Click Import-Time Discipline:** `click`'s `tests/test_imports.py::test_light_imports` forbids eager top-level imports of heavy stdlib modules (`json`, `tomllib`, `pathlib`) during `import click`. Tasks 4 and 5 therefore import those modules lazily inside their option callbacks, preserving 100% regression compatibility.

## 2. Core Assumptions

- The target repository is `pallets/click` at tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), Python `>=3.11`, `BSD-3-Clause` license.
- `task.toml` uses Harbor `0.25.0` `schema_version = "1.4"` with the default shared verifier (`environment_mode = "shared"`) so the verifier evaluates the agent's modifications in `/app`. Note: `harbor lint` emits an advisory `[shared-verifier]` finding for shared sandboxes; `[unpinned-python-dependency]` was resolved by pinning `pytest==9.2.0` in `environment/Dockerfile`.
- Docker + Git are required on the host to execute `harbor run` containers end-to-end.

## 3. Reused Components

- **`pallets/click` test infrastructure:** `CliRunner` (`runner` fixture in `tests/conftest.py`), `pytest`, and existing regression suites (`test_options.py`, `test_commands.py`, `test_formatting.py`, `test_defaults.py`, `test_info_dict.py`, `test_imports.py`, `test_types/`).
- **Harbor `0.25.0`:** `harbor lint` and `harbor run` CLI/schema (`harbor.models.task.config.TaskConfig`).
- **Python standard library:** `difflib`, `tomllib`, `json`, `hashlib`, `xml.etree.ElementTree`, `unittest`/`subprocess`.

## 4. Model & Tool Declarations

- **AI Assistant Model:** Gemini 4 Hydrogen (Medium) via Antigravity IDE.
- **Tools & Frameworks Used:**
  - `harbor==0.25.0` (`harbor lint`, `harbor run` specification)
  - `Python 3.12.10`, `pip 25.0.1`, `pytest 9.2.0`
  - `pallets/click` `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)

## 5. How the 5 Tasks Vary

| # | Task Slug | Subsystem | Core Mechanism & Rules | Key Interaction |
|---|---|---|---|---|
| 1 | `mutually-exclusive-options` | `click.core` (`Option`, `Command.parse_args`) | Cross-parameter conflict validation | Distinguishes `ParameterSource` (`COMMANDLINE`/`ENVIRONMENT`/`DEFAULT_MAP` vs `DEFAULT`) |
| 2 | `group-command-aliases` | `click.core` (`Command`, `Group`) | Subcommand alias registration, collision errors, and help formatting | `Group.get_command` dispatch + `Group.format_commands` rendering |
| 3 | `duration-param-type` | `click.types`, `click.__init__` | Composite duration string lexical parser -> `datetime.timedelta` | `min_value`/`max_value` bounds + `allow_negative` validation |
| 4 | `help-json-export` | `click.core`, `click.decorators` | Recursive CLI schema introspection (`to_help_dict`) + `--help-json` | Filters `hidden=True` params/commands; sanitizes callable/`UNSET` defaults |
| 5 | `toml-config-defaults` | `click.decorators`, `click.__init__` | Eager `--config` callback loading `.toml`/`.json` into `ctx.default_map` | Dotted `section` traversal, deep merge, and `CLI > envvar > config > default` precedence |

## 6. Record of Manual Fixes During Validation

1. **String escaping in `emitter.py`:** Escaped `${{BASH_SOURCE[0]}}` inside `_render_test_sh` f-string.
2. **Regression test path in `duration_type.py`:** Updated `tests/test_types/test_datetime.py` (non-existent) to `tests/test_types/test_ParamType.py` and `tests/test_types/test_convert_type.py`.
3. **Unique edit targets in `decorators.py`:** Disambiguated `return option(*param_decls, **kwargs)` in `help_json.py` and `config_defaults.py` by including the preceding `show_help` line.
4. **Click `test_light_imports` compliance:** Moved `json`, `tomllib`, and `pathlib.Path` imports inside option callbacks in `help_json.py` and `config_defaults.py`.
5. **Mutant coverage strengthening:** Added explicit non-bounded negative duration test (`duration_type.py`) and out-of-order eager callback test (`config_defaults.py`) so all 10 mutants fail (`reward < 1.0`).
6. **Dockerfile dependency pinning:** Pinned `pytest==9.2.0` in `emitter.py` to satisfy `harbor lint`'s `[unpinned-python-dependency]` rule.
7. **`solve.sh` bash escaping:** Fixed `${{BASH_SOURCE[0]}}` in `_render_solve_sh()` (non-f-string) to `${BASH_SOURCE[0]}` after Harbor Docker `oracle` testing caught a bad substitution error.

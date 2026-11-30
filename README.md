# Click Coding Task Factory (Harbor 0.25.x)

Automated task-factory pipeline that reads a clean checkout of [`pallets/click`](https://github.com/pallets/click) at release tag **`8.5.1`** (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and deterministically generates 5 distinct, Harbor `0.25.x`-compatible feature-development task packages.

## Prerequisites

- **Python** `>= 3.11` (verified on Python `3.12.10`)
- **Harbor** `0.25.*`:
  ```bash
  pip install "harbor==0.25.*"
  ```
- **Git** (for cloning `pallets/click` and running `harbor run` inside Docker)
- **Docker** (running daemon required for `harbor run` container validation)

## Setup

1. Clone `pallets/click` at the pinned base commit (`8.5.1`):
   ```bash
   git clone https://github.com/pallets/click.git click-base
   cd click-base
   git checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
   ```

2. (Optional) Verify the base commit builds and passes `pytest`:
   ```bash
   python -m venv .venv
   # Activate .venv, then:
   pip install -e . pytest==9.2.0
   pytest -q
   ```

## Single-Command Task Generation

From the root of this repository:

```bash
PYTHONPATH=src python -m task_factory generate --repo /path/to/click-base --output tasks
```

(On Windows PowerShell: `$env:PYTHONPATH="src"; python -m task_factory generate --repo <click_dir> --output tasks`)

## Reproducibility Check

Verify that running the pipeline twice produces byte-for-byte identical task packages:

```bash
PYTHONPATH=src python -m task_factory verify-repro --repo /path/to/click-base --output tasks
```

## Validation & Mutation Testing

Run `harbor lint`, local `nop`/`oracle`/mutation verification, and (when Docker is running) `harbor run`:

```bash
PYTHONPATH=src python -m task_factory validate --repo /path/to/click-base --output tasks --evidence evidence --pytest /path/to/pytest --harbor-docker
```

To run Harbor directly against any generated task package in Docker:

```bash
harbor run -p tasks/mutually-exclusive-options -a nop -k 1 -o evidence/harbor_nop --no-delete -y
harbor run -p tasks/mutually-exclusive-options -a oracle -k 1 -o evidence/harbor_oracle --no-delete -y
```

## Repository Layout

- `src/task_factory/` — Automated pipeline (`analyzer.py`, `patcher.py`, `emitter.py`, `validator.py`, `specs/`)
- `tasks/` — 5 generated Harbor `0.25.x` task packages
- `evidence/` — Saved `harbor_lint.log`, `nop.log`, `oracle.log`, `mutant_*.log`, `summary.json`, and `all_results.json`
- `TECHNICAL_NOTES.md` — Architecture, assumptions, model/tool declarations, and task variation analysis
- `DEMO_NOTES.md` — End-to-end screen recording script

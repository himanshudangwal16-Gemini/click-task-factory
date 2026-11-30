# Demo Script / Screen Recording Notes

**Goal:** 2–3 minute end-to-end walkthrough of the Click Coding Task Factory.

## Scene 1: Repository & Base Commit Verification (0:00 – 0:30)
1. Show `README.md` and `src/task_factory/config.py` (`pallets/click` tag `8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
2. Run `pytest -q` in the clean `click` checkout to show the baseline suite passing (`2350 passed`).

## Scene 2: Single-Command Generation & Reproducibility (0:30 – 1:15)
1. Run the single generation command:
   ```bash
   PYTHONPATH=src python -m task_factory generate --repo .verify_click/click-cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --output tasks
   ```
2. Show the 5 generated task folders under `tasks/` (`instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/solve.sh`, `solution/solution.patch`, `tests/`).
3. Run reproducibility check:
   ```bash
   PYTHONPATH=src python -m task_factory verify-repro --repo .verify_click/click-cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --output tasks
   ```
   Point out `Reproducibility verified: 45 files identical across two runs.`

## Scene 3: Validation (`nop`, `oracle`, Mutation Testing) (1:15 – 2:15)
1. Run:
   ```bash
   PYTHONPATH=src python -m task_factory validate --repo .verify_click/click-cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 --output tasks --evidence evidence --pytest .verify_click/.venv/Scripts/pytest.exe --harbor-docker
   ```
2. Highlight the summary table:
   - All 5 tasks score `0.0` on `nop` (feature tests fail, regression tests pass).
   - All 5 tasks score `1.0` on `oracle` (all feature and regression tests pass).
   - All 10 mutants (2 per task) score `< 1.0`.
3. Open `evidence/all_results.json` or `evidence/mutually-exclusive-options/oracle.log` to show saved logs.

## Scene 4: Harbor Docker Run (2:15 – 2:45)
1. With Docker Desktop running, run `harbor run -p tasks/mutually-exclusive-options -a nop -k 1 -o evidence/harbor_nop --no-delete -y` (reward `0.0`) and `-a oracle` (reward `1.0`).

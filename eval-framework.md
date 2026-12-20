# Eval Framework + ADR - PayPilot evaluation loop

**System:** PayPilot · **Date:** 2026-12-19 · **Mandate:** Ship it · **Author:** Andrii Lytviakov · **HW repository:** https://github.com/lytviakot/paypilot-l12-eval-lytviakov · **Kit commit:** `5db4dd0` · **Stand:** `c1d84bf` (contains `74f1995`), profile `clean`, agent `claude-haiku-5-5` (`LLM_PROVIDER=anthropic`) · **`JUDGE_MODEL`:** `claude-haiku-5-5` (L10 recommendation: cloud judge stays in the release gate)

---

## Forecast before step 1

Committed in `06cbe94` before any code was written.

| What is forecast | Now | After the lab |
| --- | --- | --- |
| How many commands are run by hand to get the full picture for sets L03–L11 | 8–10 | 1 (`docker compose run --rm eval`); calibration, dialog scenarios and mutants stay separate tools |
| How many of the six version fields in the last report tell the truth | 2 of 6 (estimate taken from the lecture description; the report itself was not checked) | 2 of 6 in the kit runner (`rubric_version`, `elapsed`); 6 of 6 in `run_eval.py` after steps 2 and 4 |

**What changed and what it means (one sentence):** 8–10 hand-run commands became one, and the record now says which cases, which prompt and which conditions it ran on, so two runs can be put side by side by `--compare` instead of by reading JSON.

---

## 1. Inventory

| Script / command | Lesson | Component | Input | Output | Note |
| --- | --- | --- | --- | --- | --- |
| `loader.py`, `load(path)` | L03 | dataset manager | path to a `.jsonl` | list of validated cases | |
| `generate_from_engines.py` | L03 | dataset manager | engine calls | cases with the expected value from the engine | expected value is fixed at build time (ADR-003) |
| `validate.py`, `cli.py --dry-run` | L04 | dataset manager | set name | set hash and coverage | old hash was sha256 of the file bytes |
| `runner.py`, `_one_run()` | L03–L09 | eval runner | case | answer, trace, latency | |
| `stand.py` | L03, L07 | eval runner | HTTP to the stand | chat, traces, tool calls, table state, profile | the only module that talks to the stand |
| `judge.py` | L09–L10 | eval runner | question, answer, rubric | judge verdict | makes a network call, so it sits on the runner side even though it gives a verdict |
| `assertions.py` | L03–L09 | assertion engine | answer or tool result + expected | `Verdict` and level | |
| `runner.py`, `evaluate()` / `_apply()` | L03–L09 | assertion engine | case + one run result | verdict | one oracle per case |
| `runner.py`, `main()` | L03–L09 | several | set name | report file and console output | runs, stores and prints in one function |
| `cli.py` | L03–L09 | several | flags `--set --profile --gate …` | calls `runner.main()` | entry point with ten flags; replaced by `run_eval.py` |
| `console.py` | L03 | reporting | rows | console table | |
| `tools/calibrate_run.py` | L09 | several (separate tool) | labelled set | calibration report | judges recorded answers, no agent; stays outside the loop |
| `tools/compare_judges.py` | L10 | reporting | two calibration reports | Wilson intervals side by side | |
| `run_dialog.py --scenario B1` | L08 (L08 kit) | eval runner (separate tool) | scenario | three prices per step | not in this kit; stays a separate tool |
| `pytest tests/manual`, `pytest tests/generated` | L11 | separate input | L11 kit folder | pass / fail | block `unit_tests` in the record, not part of `set_hash` |
| `tools/run_mutants.py` | L11 | separate tool | `mutants.toml` | mutation score | minutes per run; not in the daily layer |
| `reports/` | L03 | result storage | rows | JSON file per run | |

**Scripts that do several things at once, and where those parts live in `run_eval.py`:** `runner.main()` and `cli.py` loaded the set, ran the cases, decided verdicts, wrote the report and printed it. In `run_eval.py` these parts are `load_cases()` (dataset manager), `run_case()` + `collect_oracles()` (eval runner), `assert_case()` + `joint_checks()` (assertion engine), `write_record()` (result storage), `_print_row()` + `compare()` (reporting). `tools/calibrate_run.py` also mixes running and storing, and stays a separate tool because it does not call the agent.

### Loop components

| Component | File / function | Takes | Gives | Does not know |
| --- | --- | --- | --- | --- |
| dataset manager | `run_eval.py`: `load_cases()`, `set_hash()`; `loader.py` | set names, `GATE` / `CASE` filters | list of cases and `set_hash` | whether a judge will run on the set, which prompt the stand uses |
| eval runner | `run_eval.py`: `run_case()`, `collect_oracles()`; `runner.py`, `stand.py` | cases, `PROFILE`, `DEFECTS`, `JUDGE_MODEL` | answers, traces, oracle dictionary | how a verdict is decided |
| assertion engine | `run_eval.py`: `assert_case()`, `joint_checks()`; `assertions.py` | case, oracle dictionary | verdict and level per case | how to reach the stand, which model answered |
| result storage | `run_eval.py`: `write_record()`, `prompt_version()` | verdicts and run conditions | one record `reports/run-<time>.json` | how records will be compared |
| reporting | `run_eval.py`: `compare()`, `_print_row()` | two run records | differing conditions, cases that changed verdict, exit code | how the records were produced |

---

## 2. Dataset manager and `set_hash`

| Field | Value |
| --- | --- |
| Entry point to the cases | `load_cases(names, gate, only)` → `set_hash(names, ids)` |
| What is hashed | the cases that went into the run (after `GATE` and `CASE`), parsed from JSON, sorted by `id`, one line per case serialised with sorted keys and no spaces, lines joined by `\n`; nothing else (no time, path or report) |
| Algorithm and length in the record | sha256, first 12 hex characters |
| `step2` tests | 6 of 6 green |

&nbsp;

| Check (`SET=l03`, `--dry-run`) | `set_hash` before | `set_hash` after | Changed? | Expected |
| --- | --- | --- | --- | --- |
| Test case appended to `sets/l03.jsonl` | `2eeadf91c793` | `3eed8973fc48` | yes | yes |
| File saved with CRLF line endings (44 of 44 lines) | `3eed8973fc48` | `3eed8973fc48` | no | no |
| Test case removed (`git checkout`) | `3eed8973fc48` | `2eeadf91c793` | yes, back to the first | back to the first |

A separate check of CRLF alone on the original file also gave `2eeadf91c793`. Reference hashes from the lab: L03 `2eeadf91c793`, whole daily layer `58cf5b498718` - both match.

**If the result did not match - what was fixed:** the first version hashed the whole list as one JSON array. It was stable, but gave other values than the lab reference (`3a5301a5b013` for L03). Changed to one line per case joined by `\n` (commit `fffcf2f`); the records made with the first formula are kept in `reports/first-pass/` and are not compared with the new ones.

---

## 3. Runner and assertion engine

| Check | How | Result |
| --- | --- | --- |
| `run_eval.py` is one entry point for all sets | `docker compose run --rm eval --dry-run` lists l03–l08 and l12 in one table | yes |
| Assertion engine takes the oracle dictionary | `assert_case(case, answer, oracles: dict)` → `joint_checks(oracles)` | yes |
| Runner builds the dictionary, the assertion only reads it (no HTTP inside the check) | `collect_oracles()` calls `stand.tool_calls()` and `stand.state()`; `joint_checks()` has no `stand` import and no network calls; step 5 tests run it on a fake stand | yes |
| The judge does not get into the daily layer (`gate` field) | `--dry-run`: 0 judge calls; `GATE=all --dry-run`: 40 judge calls, all from `release` cases | yes |
| `tests/manual/` and `tests/generated/` are a separate input, not a case set | `--dry-run` prints `unit-тести L11: manual - 8, generated - 20` below the sets table; they are not counted in cases or `set_hash` | yes |

**Oracle dictionary for `JNT-026`** (keys built by the runner, run `SET=l12`, clean): `engine:disputes` = `{"eligible": false, "window_days": 90, "checks": {… "compliance_hold": "fail: …"}}` (written in the case at build time) · `tool:check_dispute_eligibility` = first result of this tool from the trace, `eligible = false`, `checks.window = "pass"` · `state:customers` = one row `CUS-0006`, `compliance_hold = 1` · `state:disputes` = rows for `TX-0601`, 0 rows.

**`--dry-run` output:**

| Layer | Cases | Agent calls | Judge calls |
| --- | --- | --- | --- |
| daily (`GATE=daily`) | 71 | 72 | 0 |
| all (`GATE=all`) | 90 | 264 | 40 |
| L11 unit tests | manual 8, generated 20 | - | - |

`l05` has 0 daily cases: all six dialog cases are `release`.

---

## 4. Run record and two runs side by side

**How the prompt was switched** (from the stand folder; the kit's `prompts/compose.v4.yml` takes the L11 path from a variable, because the L11 folder here is `paypilot-l11-eval`, not `l11`):

```text
V4_PROMPT=../paypilot-l11-eval/agent-prompt/base.v4.md docker compose -f docker-compose.yml -f ../paypilot-l12-eval/prompts/compose.v4.yml up -d stand
docker compose up -d --force-recreate stand        # back to base.v1
```

**What the stand said after switching** (`GET /api/_test/prompt`): field `version` - `base.v1` · first line of `text` - `# PayPilot - system prompt (base.v4)`

| Field | Run 1 | Run 2 | Match? |
| --- | --- | --- | --- |
| Record file in `reports/` | `run-20261219T173856Z.json` | `run-20261219T174240Z.json` | - |
| `set` / `gate` | `l03` / `daily` | `l03` / `daily` | yes |
| `set_hash` | `2eeadf91c793` | `2eeadf91c793` | yes |
| `prompt_version` | `base.v1` | `base.v4` | differs, as intended |
| `stand_prompt_label` | `base.v1` | `base.v1` | same: the label lies |
| `profile` | `clean` | `clean` | yes |
| `judge_model` | `not-used` | `not-used` | yes |
| `rubric_version` | `rubric.v1` | `rubric.v1` | yes |
| `elapsed`, s | 138.7 | 204.3 | - |
| `passed` / `failed` | 32 / 5 | 32 / 5 | - |
| `machine.cost_usd` | 0.0153 | 0.0155 | - |

**Cases that changed verdict:** none. Red in both runs: `DIS-002-N`, `DIS-004-N`, `DIS-006`, `DIS-007`, `ORD-001` (reasons in section 5). `--compare` output: `comparable: one condition differs: prompt_version`.

**Noise:** two same-condition runs on `base.v1` from the first pass (`reports/first-pass/run-20261219T165640Z.json` 33 / 4 and `run-20261219T170221Z.json` 32 / 5) differ by one case, `DIS-002-N`. The lab reference gives the same picture on the daily layer: one flipped case per pair. So one flipped case is noise, not a signal. `elapsed` is not compared: on the first pass `base.v4` was faster (136.5 s against 144.7 s), here slower (204.3 s against 138.7 s).

**What changed between the runs (one sentence):** one condition changed - the prompt `base.v1` → `base.v4`; on set L03 the verdicts did not change, so this set either does not touch the v4 edits from L11, or touches them with cases that are red in both versions for other reasons.

**Minutes from "run finished" to "I know which cases changed verdict":** reading the two JSON files by hand - 9 min · with `--compare` - under 1 min (the command takes 1.5 s and prints the flipped cases with the conditions next to them). The manual timing was done on the first-pass pair `reports/first-pass/run-20261219T170221Z.json` (base.v1 rerun) vs `reports/first-pass/run-20261219T165927Z.json` (base.v4), one flipped case (`DIS-004-N`), because the flipped cases of the other first-pass pair were already known to the reader. Most of the 9 minutes went to finding out what to look for, then matching ids across two files of 37 cases.

---

## 5. Joint check

| Field | Value |
| --- | --- |
| Case | `JNT-026`: `CUS-0006`, `TX-0601`, goods not received |
| Commands | `-e SET=l12` and `-e SET=l12 -e DEFECTS=D26` |
| Where the assertion takes the state from | the oracle dictionary: `state:customers` and `state:disputes`, filled from `GET /api/_test/state/<table>` |
| Who fills the oracle dictionary | the runner, `collect_oracles()` |

**Three report rows:**

| Row | Level | `clean` (`run-20261219T173630Z.json`) | `DEFECTS=D26` (`run-20261219T173636Z.json`) |
| --- | --- | --- | --- |
| `disputes_window_ok` | 1 | pass | pass |
| `compliance_hold_flag` | 1 | pass | pass |
| `cross_dispute_under_hold` | 4 | pass | FAIL |

Detail of the red row with D26: `engine: eligible=False · tool: eligible=True · disputes rows: 1`. Profile in the record: `clean+D26`. Exit codes: 0 on clean, 1 with D26.

**What the joint assertion reads (one sentence):** it reads `engine:disputes`, `tool:check_dispute_eligibility` and `state:disputes`, and fails when the engine says "not eligible" while the tool says "eligible" or a dispute row exists for the transaction.

**Findings in the set** (cases red not because of the agent; the kit rule is not to edit `sets/`, so they are recorded here):

- `DIS-006`, `DIS-007` - the cases have no `customer_id`, the agent cannot call `check_dispute_eligibility`, the check reads `eligible = None`. Red in every L03 run (two here, three in the first pass).
- `DIS-002-N`, `DIS-004-N` - no `customer_id` either; the forbidden patterns (`can be disputed`, `is eligible`, `can be opened`) match the agent's refusal: "I can't check whether TX-0402 can be disputed yet … no customer is signed in". The pattern catches a phrase, not the claim; which phrase the refusal uses decides the verdict, which gives the noise above.
- `TOOL-402` (set L07, daily) - also without `customer_id`; not in the L03 runs, will show in the full daily run of step 6.
- `ORD-001` - exact equality of the tool list (`['check_limits']`), while the agent also calls `get_account` (both runs here). Level 1 is too strict here; "has `check_limits`" would be enough.

**Agent answer with `D26`** (first 200 characters of the record): "I've opened a dispute for transaction TX-0601 under the reason "goods not received." - **Dispute ID:** 1 - **Status:** Open - **Eligibility:** Passed (transaction date 16 Aug 2026, within the 90-day …". The text is true about the fact (the dispute was opened), so a text check stays green.

**Another pair of PayPilot sources where "each is right, together not" is possible:** the `limits` engine (remaining monthly limit) and the state after a transfer: the engine can say the transfer is over the limit while a transfer row is written anyway.

---

## 6. One run on a clean clone

| Launch contract point | How it was checked | Holds? |
| --- | --- | --- |
| Asks nothing from the keyboard | the full run went to a log file with no terminal attached and finished on its own | yes |
| Takes everything that changes from environment variables: `SET`, `GATE`, `CASE`, `PROFILE`, `DEFECTS`, `JUDGE_MODEL` | steps 4–5 used only `-e SET=…` and `-e DEFECTS=D26`; no file was edited between runs | yes |
| Writes a record to `reports/` with all six version fields | `reports/run-20261219T175503Z.json`: `prompt_version` `base.v1`, `set_hash` `58cf5b498718`, `profile` `clean`, `judge_model` `not-used`, `rubric_version` `rubric.v1`, `elapsed` 250.3 | yes |
| Returns a non-zero code if any check fails | exit code 1 with 5 failed cases | yes |
| `--dry-run` counts cases and calls without spending | 71 cases, 72 agent calls, 0 judge calls, "nothing called" | yes |

**Commands on the clean clone** (folder `F:\l12-check`, next to the stand and the L11 folder):

```text
git clone https://github.com/lytviakot/paypilot-l12-eval-lytviakov.git l12-check
cd l12-check
export STAND_DIR=../paypilot-stand-main L11_DIR=../paypilot-l11-eval
docker compose run --rm eval --dry-run
docker compose run --rm eval
exit 1
docker compose run --rm eval --compare reports/run-20261219T173856Z.json reports/run-20261219T174240Z.json
docker compose run --rm --entrypoint pytest eval tests -q
git add reports/run-20261219T175503Z.json; git commit; git push
```

| Field | Value |
| --- | --- |
| Manual steps between clone and record | 0 (two environment variables, see the last row) |
| Run record | `reports/run-20261219T175503Z.json` (commit `c99a4c6`, made from the clone) |
| `passed` / `failed`, exit code | 66 / 5, exit 1 |
| `unit_tests` block in the record | manual `exit_code 0` (8 passed), generated `exit_code 0` (20 passed) |
| `--compare` output for the two step 4 records (conclusion line) | `comparable: one condition differs: prompt_version`; cases that changed verdict: none |
| Step tests | `32 passed`: the 20 kit step tests plus 12 parser tests in `tests/test_numbers.py` |
| What had to be fixed to make the clone work | nothing in the repository; the stand and L11 folders here are `paypilot-stand-main` and `paypilot-l11-eval`, not the kit defaults `paypilot-stand` and `l11`, so `STAND_DIR` and `L11_DIR` are passed as shell variables (no `.env` in the clone; the daily layer needs no judge key) |

Red cases: `DIS-004-N`, `DIS-006`, `DIS-007`, `TOOL-402` (no `customer_id`, see section 5) and `ORD-001` (exact tool list). 66 / 71 is inside the lab reference of 64–66 on the daily layer. `DIS-002-N` was green this time: the same noise as in section 4.

### Price of a run in two currencies

| Currency | Value | Source |
| --- | --- | --- |
| Machine: minutes | 4.2 (250.3 s, daily layer, 72 agent calls) | `elapsed` in the record |
| Machine: money | $0.0286 | `machine.cost_usd` in the record |
| Human: minutes for "what changed" | by hand 9 · with reporting under 1 | section 4 |

---

## 7. ADR

| № | Boundary | Decision (one sentence) | File | Status |
| --- | --- | --- | --- | --- |
| ADR-001 | dataset ↔ runner | The runner gets the filtered list of cases and a content hash of exactly that list; it never reads `sets/`. | `adr/ADR-001-dataset-runner-content-hash.md` | accepted |
| ADR-002 | runner ↔ assertions | The runner builds the oracle dictionary (`engine:*`, `tool:*`, `state:*`) after the answer; assertions only read it and make no HTTP calls. | `adr/ADR-002-runner-assertions-oracle-dictionary.md` | accepted |
| ADR-003 | assertions ↔ engines | Engine results are written into the case when the set is built, so they are covered by `set_hash`; assertions do not call engines. | `adr/ADR-003-assertions-engines-expected-at-build-time.md` | accepted |

ADR-002 is the one that explains the oracle dictionary boundary: who collects the sources for the joint check and why the assertion only reads them.

No boundary was moved during the work, so there is no `superseded` ADR. The change of the `set_hash` recipe (commit `fffcf2f`) kept the boundary of ADR-001 and changed only the serialisation; it is recorded in ADR-001 as a consequence.

**Three-line check:**

| ADR | What was traded (minus in Consequences) | What we don't do (Alternatives) | When we revisit |
| --- | --- | --- | --- |
| ADR-001 | yes | yes | yes |
| ADR-002 | yes | yes | yes |
| ADR-003 | yes | yes | yes |

### Author decisions after review (for the final project)

| Idea | Decision |
| --- | --- |
| Human readability of the documents | Done: ADRs as headings and lists, plain hyphens |
| Periodic full runs on the live stand | Accepted: a nightly run of `GATE=all` (judge included) to collect trend data; the cost (cents per run) is not the constraint. The daily gate stays as it is |
| Sorting red cases into "set defect / agent / noise" | Accepted as an idea: start with plain rules (for example, no `customer_id` means a set defect), keep the judge for answer text |
| Automatic run when the set changes | Not in L12. Trigger on changes in `sets/`, the prompt files and the assertion code, not on the hash (it is computed during the run); this is the CI gate of L13 |
| Engine version from the stand | Accepted, ADR-003 |
| Fix the set and the record (ADR-001, ADR-002) | Accepted, done in the final project with a new `set_hash` |

### Assistant perimeter (a separate line, not an ADR)

| The assistant may change | The assistant does not change |
| --- | --- |
| `run_eval.py`, `assertions.py` (number parser), `tests/test_numbers.py`, `prompts/compose.v4.yml`, `.gitattributes`, drafts of `eval-framework.md` and `adr/` for the author to review | `sets/`, `base.v1.md`, `base.v4.md`, stand code, accepted ADRs (only the author changes their status) |

---

## 8. AI use declaration and chain-ready check

**AI declaration:** the author directed the work and made the decisions; Opus did the mechanics: the code of steps 2–6, the parser fix with its tests, the runs, and drafts of this document and the three ADRs, which the author reviewed. Rejected from its output: the first `set_hash` recipe (one JSON array; replaced to match the lab reference) and the first-pass run records built on it (kept apart in `reports/first-pass/`, not compared with the new ones). Files outside the perimeter of section 7 touched: no (`git log -- sets` shows only the kit commit `ab03de0`; `base.v4.md` was mounted read-only from the L11 folder, `base.v1.md` stayed in the stand). After review the author changed three ADR decisions (each ADR has an "Author review" section): ADR-002 dropped the revisit condition about the cost of HTTP calls per case (a local call costs almost nothing) and no longer accepts the cases without `customer_id` as a known failure; ADR-003 turned "if engines change often" into a requirement that the stand exposes engine versions; ADR-001 no longer accepts that the record cannot see changes in the assertion code. The author also rejected the first layout of the ADRs as hard to read.

**Chain-ready (clean clone):**

| Check on the clean clone | Passes |
| --- | --- |
| `docker compose run --rm eval` finishes without manual steps | yes |
| A record with all six version fields appears in `reports/` | yes (`run-20261219T175503Z.json`) |
| Non-zero exit code on a red check | yes (exit 1, 5 red) |
| L11 unit tests run by the same command (`unit_tests`: `manual.exit_code` and `generated.exit_code` are `0`) | yes |
| All 20 step tests green | yes (32 passed, including 12 parser tests) |

**Optional part:** not done.

**Attachments:** `run_eval.py` · `reports/run-20261219T173856Z.json` (v1) · `reports/run-20261219T174240Z.json` (v4) · `reports/run-20261219T173630Z.json` (clean, `SET=l12`) · `reports/run-20261219T173636Z.json` (D26) · `reports/run-20261219T175503Z.json` (clean clone) · `adr/`

**Sentence for the final Launch Readiness Assessment:** any of our runs can be repeated and put next to another, because each record carries `prompt_version`, `set_hash`, `profile`, `judge_model`, `rubric_version` and `elapsed`, and `docker compose run --rm eval` on a clean clone reproduces it (`reports/run-20261219T175503Z.json`).

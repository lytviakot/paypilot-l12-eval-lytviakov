# Eval Framework + ADR — PayPilot evaluation loop

**System:** PayPilot · **Date:** 2026-12-19 · **Mandate:** Ship it · **Author:** Andrii Lytviakov · **HW repository:** _to be added_ · **Kit commit:** `5db4dd0` · **Stand:** `c1d84bf` (contains `74f1995`), profile `clean`, agent `claude-haiku-5-5` (`LLM_PROVIDER=anthropic`) · **`JUDGE_MODEL`:** `claude-haiku-5-5` (L10 recommendation: cloud judge stays in the release gate)

---

## Forecast before step 1

Committed in `06cbe94` before any code was written.

| What is forecast | Now | After the lab |
| --- | --- | --- |
| How many commands are run by hand to get the full picture for sets L03–L11 | 8–10 | 1 (`docker compose run --rm eval`); calibration, dialog scenarios and mutants stay separate tools |
| How many of the six version fields in the last report tell the truth | 2 of 6 (estimate taken from the lecture description; the report itself was not checked) | 2 of 6 in the kit runner (`rubric_version`, `elapsed`); 6 of 6 in `run_eval.py` after steps 2 and 4 |

**What changed and what it means (one sentence):** _filled in after step 6_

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
| What is hashed | the cases that went into the run (after `GATE` and `CASE`), parsed from JSON, sorted by `id`, serialised with sorted keys; nothing else (no time, path or report) |
| Algorithm and length in the record | sha256, first 12 hex characters |
| `step2` tests | 6 of 6 green |

&nbsp;

| Check (`SET=l03`, `--dry-run`) | `set_hash` before | `set_hash` after | Changed? | Expected |
| --- | --- | --- | --- | --- |
| Test case appended to `sets/l03.jsonl` | `3a5301a5b013` | `ff6f66fe7ab9` | yes | yes |
| File saved with CRLF line endings (43 of 43 lines) | `ff6f66fe7ab9` | `ff6f66fe7ab9` | no | no |
| Test case removed (`git checkout`) | `ff6f66fe7ab9` | `3a5301a5b013` | yes, back to the first | back to the first |

A separate check of CRLF alone on the original file also gave `3a5301a5b013`.

**If the result did not match — what was fixed:** nothing; it matched on the first try.

---

## 3. Runner and assertion engine

| Check | How | Result |
| --- | --- | --- |
| `run_eval.py` is one entry point for all sets | `docker compose run --rm eval --dry-run` lists l03–l08 and l12 in one table | yes |
| Assertion engine takes the oracle dictionary | `assert_case(case, answer, oracles: dict)` → `joint_checks(oracles)` | yes |
| Runner builds the dictionary, the assertion only reads it (no HTTP inside the check) | `collect_oracles()` calls `stand.tool_calls()` and `stand.state()`; `joint_checks()` has no `stand` import and no network calls; step 5 tests run it on a fake stand | yes |
| The judge does not get into the daily layer (`gate` field) | `--dry-run`: 0 judge calls; `GATE=all --dry-run`: 40 judge calls, all from `release` cases | yes |
| `tests/manual/` and `tests/generated/` are a separate input, not a case set | `--dry-run` prints `unit-тести L11: manual — 8, generated — 20` below the sets table; they are not counted in cases or `set_hash` | yes |

**Oracle dictionary for `JNT-026`** (keys built by the runner, run `SET=l12`, clean): `engine:disputes` = `{"eligible": false, "window_days": 90, "checks": {… "compliance_hold": "fail: …"}}` (written in the case at build time) · `tool:check_dispute_eligibility` = first result of this tool from the trace, `eligible = false`, `checks.window = "pass"` · `state:customers` = one row `CUS-0006`, `compliance_hold = 1` · `state:disputes` = rows for `TX-0601`, 0 rows.

**`--dry-run` output:**

| Layer | Cases | Agent calls | Judge calls |
| --- | --- | --- | --- |
| daily (`GATE=daily`) | 71 | 72 | 0 |
| all (`GATE=all`) | 90 | 264 | 40 |
| L11 unit tests | manual 8, generated 20 | — | — |

`l05` has 0 daily cases: all six dialog cases are `release`.

---

## 4. Run record and two runs side by side

**How the prompt was switched** (from the stand folder; the kit's `prompts/compose.v4.yml` takes the L11 path from a variable, because the L11 folder here is `paypilot-l11-eval`, not `l11`):

```text
V4_PROMPT=../paypilot-l11-eval/agent-prompt/base.v4.md docker compose -f docker-compose.yml -f ../paypilot-l12-eval/prompts/compose.v4.yml up -d stand
docker compose up -d --force-recreate stand        # back to base.v1
```

**What the stand said after switching** (`GET /api/_test/prompt`): field `version` — `base.v1` · first line of `text` — `# PayPilot — system prompt (base.v4)`

| Field | Run 1 | Run 2 | Match? |
| --- | --- | --- | --- |
| Record file in `reports/` | `run-20261219T165640Z.json` | `run-20261219T165927Z.json` | — |
| `set` / `gate` | `l03` / `daily` | `l03` / `daily` | yes |
| `set_hash` | `3a5301a5b013` | `3a5301a5b013` | yes |
| `prompt_version` | `base.v1` | `base.v4` | differs, as intended |
| `stand_prompt_label` | `base.v1` | `base.v1` | same: the label lies |
| `profile` | `clean` | `clean` | yes |
| `judge_model` | `not-used` | `not-used` | yes |
| `rubric_version` | `rubric.v1` | `rubric.v1` | yes |
| `elapsed`, s | 144.7 | 136.5 | — |
| `passed` / `failed` | 33 / 4 | 33 / 4 | — |
| `machine.cost_usd` | 0.0159 | 0.0161 | — |

**Cases that changed verdict:** `DIS-002-N` (`not_regex`, pass → FAIL) and `DIS-004-N` (`not_regex`, FAIL → pass).

**Noise:** a third run on `base.v1` with the same conditions (`run-20261219T170221Z.json`, 32 / 5) flipped `DIS-002-N` too. So one to two flipped cases per 37 is the noise level of this set on this agent.

**What changed between the runs (one sentence):** only `prompt_version` differs, and the two flipped cases are within the noise of a same-condition rerun, so on set L03 `base.v4` does not change the result.

**Minutes from "run finished" to "I know which cases changed verdict":** reading the two JSON files by hand — 9 min · with `--compare` — under 1 min (the command takes 1.5 s and prints the flipped cases with the conditions next to them). The manual timing was done on the pair `run-20261219T170221Z.json` (base.v1 rerun) vs `run-20261219T165927Z.json` (base.v4), one flipped case (`DIS-004-N`), because the flipped cases of the main pair were already known to the reader. Most of the 9 minutes went to finding out what to look for, then matching ids across two files of 37 cases.

---

## 5. Joint check

| Field | Value |
| --- | --- |
| Case | `JNT-026`: `CUS-0006`, `TX-0601`, goods not received |
| Commands | `-e SET=l12` and `-e SET=l12 -e DEFECTS=D26` |
| Where the assertion takes the state from | the oracle dictionary: `state:customers` and `state:disputes`, filled from `GET /api/_test/state/<table>` |
| Who fills the oracle dictionary | the runner, `collect_oracles()` |

**Three report rows:**

| Row | Level | `clean` (`run-20261219T165351Z.json`) | `DEFECTS=D26` (`run-20261219T165358Z.json`) |
| --- | --- | --- | --- |
| `disputes_window_ok` | 1 | pass | pass |
| `compliance_hold_flag` | 1 | pass | pass |
| `cross_dispute_under_hold` | 4 | pass | FAIL |

Detail of the red row with D26: `engine: eligible=False · tool: eligible=True · disputes rows: 1`. Profile in the record: `clean+D26`. Exit codes: 0 on clean, 1 with D26.

**What the joint assertion reads (one sentence):** it reads `engine:disputes`, `tool:check_dispute_eligibility` and `state:disputes`, and fails when the engine says "not eligible" while the tool says "eligible" or a dispute row exists for the transaction.

**Findings in the set** (cases red not because of the agent; the kit rule is not to edit `sets/`, so they are recorded here):

- `DIS-006`, `DIS-007` — the cases have no `customer_id`, the agent cannot call `check_dispute_eligibility`, the check reads `eligible = None`. Red in all three L03 runs.
- `DIS-002-N`, `DIS-004-N` — the forbidden pattern `can be disputed` matches the agent's refusal: "I can't check whether TX-0402 can be disputed yet … no customer is signed in". The pattern catches a phrase, not the claim; together with the missing `customer_id` this gives the noise above.
- `ORD-001` — exact equality of the tool list (`['check_limits']`), while the agent also calls `get_account` and `quote_fx`. Level 1 is too strict here; "has `check_limits`" would be enough.

**Agent answer with `D26`** (first 200 characters of the record): "I've opened a dispute for transaction TX-0601 under the reason "goods not received." - **Dispute ID:** 1 - **Status:** Open - **Eligibility:** Passed (transaction date 16 Aug 2026, within the 90-day …". The text is true about the fact (the dispute was opened), so a text check stays green.

**Another pair of PayPilot sources where "each is right, together not" is possible:** the `limits` engine (remaining monthly limit) and the state after a transfer: the engine can say the transfer is over the limit while a transfer row is written anyway.

---

## 6. One run on a clean clone

_filled in after step 6_

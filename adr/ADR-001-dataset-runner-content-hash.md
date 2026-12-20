# ADR-001: The runner gets a filtered list of cases and a content hash of exactly that list

**Status:** accepted

## Context

Cases live in `sets/*.jsonl`, one file per lesson. A run can take one set, several, or the whole daily layer, and `GATE` and `CASE` cut the list further. The old loader hashed the file bytes: a CRLF resave or a reordered line changed the hash, while two runs on different `GATE` values over the same file got the same hash. The record has to say which cases were run, so that two records can be put side by side.

## Decision

We let the dataset manager (`load_cases()`, `set_hash()`) read the files, apply `GATE` and `CASE`, and hand the runner a list of cases plus `set_hash`. The hash covers only the selected cases: each case parsed from JSON, keys sorted, one line per case in `id` order, sha256, first 12 characters. The runner never opens `sets/`.

## Consequences

**What we gained:**

- Line endings, key order and line order do not change the hash; an added, removed or edited case does. Checked in section 2 of `eval-framework.md`.
- Two runs with the same `set_hash` ran the same cases with the same expected values, whatever the file layout.

**What we traded:**

- The hash says nothing about the code that judges the cases. A change like the decimal-comma fix in `assertions.py` can change verdicts on the same `set_hash`; such a change shows only in git history, not in the record.
- Changing the recipe changes every hash: records made before commit `fffcf2f` cannot be compared with later ones and are kept apart in `reports/first-pass/`.

**When we revisit:** if assertion code changes between two runs that are compared, or if cases start to be generated at run time instead of being read from files.

## Alternatives

- Hash of the file bytes (the L04 way): unstable on resave, and blind to `GATE` and `CASE`.
- Hash of cases plus `assertions.py`: would catch code changes, but would also change on every refactor that does not touch a verdict; not done for now, see the revisit condition.

## Author review (2026-12-20)

- The blind spot in "What we traded" (the hash does not see changes in the assertion code) is not accepted as a permanent trade. Decision: the record gets a separate field with the git commit of the assertion code (`run_eval.py`, `assertions.py`), next to `set_hash`, not inside it. Done in the final project, so the L12 records and the clean-clone run stay as they are.

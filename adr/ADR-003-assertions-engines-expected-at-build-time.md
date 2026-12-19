# ADR-003: Engine results are written into the case when the set is built, not fetched during the check

**Status:** accepted

## Context

PayPilot has deterministic engines (fx, limits, disputes, fees) that give the correct value for a case. An assertion can take the expected value from the engine in two ways: call it live during the check, or read the value written into the case by `generate_from_engines.py` when the set was built. The engines live in the stand and change with the stand version; profiles and defects (`PROFILE`, `DEFECTS`) change what the stand returns. `set_hash` (ADR-001) is only meaningful if the expected values are part of what it hashes.

## Decision

We keep the engine result inside the case (`expected_output`, or `engine:<name>` in the oracle dictionary for `JNT-026`). Assertions compare against that stored value and do not call engines.

## Consequences

**What we gained:**

- The expected value is covered by `set_hash`: if it changes, the hash changes, and two records cannot silently be compared on different expectations.
- A defect switched on in the stand (D26) does not move the expected value with it; the check still compares against what the engine said on the clean stand.

**What we traded:**

- When an engine changes for a good reason (new fee table, new dispute window), the stored values go stale until the set is rebuilt, and cases turn red that are not agent errors.
- Building the set needs a running stand on the right version; the stand commit has to be recorded next to the set.

**When we revisit:** if engines change more often than sets are rebuilt, or if the stand starts to expose a version of each engine that can be put into the record.

## Alternatives

- Live engine call inside the assertion: always current, but the expected value would change without `set_hash` changing, and a defect in the engine would make the check agree with the defect.
- Expected values written by hand: no stand needed to build the set, but numbers like FX quotes would drift from the engines; used only for cases where the engine has no answer.

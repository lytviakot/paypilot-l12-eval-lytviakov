# ADR-002: The runner builds the oracle dictionary; assertions only read it

**Status:** accepted

## Context

Most checks compare the answer with one expected value. Defect D26 is different: the disputes engine says "not eligible", the tool says "eligible", a dispute row is written, and each of these sources looks right on its own. A check that catches this has to see the engine result, the tool result from the trace and the table state at the same time. These sources come from three places: the case itself, `GET /api/_test/traces`, and `GET /api/_test/state/<table>`. If every assertion fetched what it needs, the network calls, retries and timing would be spread over the assertion code, and the step 5 tests could not run it without a stand.

## Decision

We let the runner (`collect_oracles()`) collect, after the agent has answered, one dictionary per case with fixed keys: `engine:<name>`, `tool:<name>` (first result of that tool in the trace, or `None`), `state:<table>` (rows filtered by the ids in `context`). The assertion engine (`assert_case()`, `joint_checks()`) receives the dictionary and returns verdicts; it has no `stand` import and makes no HTTP calls.

## Consequences

**What we gained:**

- The joint check `cross_dispute_under_hold` sees three sources in one place and fails on D26 while the two single-source checks stay green (records `run-20261219T173630Z.json` and `run-20261219T173636Z.json`).
- Assertions are pure functions of the case and the dictionary: the step 5 tests run them on a fake stand, and a failed check can be explained from the record alone.

**What we traded:**

- The runner has to know which sources each case needs. A new source (another table, another tool) means a change in `collect_oracles()`, not only in the check.
- The dictionary is one snapshot taken after the answer. A defect visible only in the order of events (state before vs after the tool call) is not seen.
- A case without `customer_id` gets `tool:check_dispute_eligibility = None` because the agent never calls the tool; the check then fails for a reason that is about the set, not the agent (`DIS-006`, `DIS-007`).

**When we revisit:** if a check needs state at more than one moment of the dialog (before and after a tool call).

## Alternatives

- Assertions that call the stand themselves: fewer lines in the runner, but every check would need a live stand to be tested, and network errors would show up as wrong verdicts. Rejected for testability, not for cost.
- Reading state from the agent's answer text: the D26 answer is true about the fact ("I've opened a dispute"), so a text check stays green; this is exactly the class the dictionary is there for.

## Author review (2026-12-20)

- Removed the revisit condition about sources that cost more than one HTTP call per case: a local call costs milliseconds and close to nothing, so the number of calls is not a reason to move the boundary.
- Cases without `customer_id` (`DIS-002-N`, `DIS-004-N`, `DIS-006`, `DIS-007`, `TOOL-402`) are not accepted as a known failure. Decision: they get a `customer_id` in a new version of the set in the final project (new `set_hash`); the L12 set stays unchanged by the kit rule.

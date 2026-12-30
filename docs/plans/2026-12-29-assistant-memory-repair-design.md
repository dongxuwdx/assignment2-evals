# Section 4 task design: repair an employee assistant's memory store

Task ID: `assistant-memory-repair`. Status: **approved**.

## Purpose

Test whether a coding agent can make a stateful program return correct values after corrections, duplicates, out-of-order delivery, and crashes.

The motivation comes from `memory-corrected-number` in Assignment 1: after an employee ID was corrected, the assistant answered with both the old and new values, or still with the old one.

## Goals and non-goals

- Goals: deterministic, reproducible grading; grade behavior only, not implementation; doing nothing scores 0; at most 2 successes in 5 attempts.
- Non-goals: calling an LLM at runtime; difficulty from vague requirements or a fragile environment; third-party services.

## What the agent gets

- `python:3.12.16-slim-bookworm` (pinned digest), standard library only.
- A small package, `memstore`, with a fixed command-line interface:
  - `python -m memstore ingest <events.jsonl> --state <dir>`
  - `python -m memstore get <employee> <key> --state <dir>` (prints JSON, `null` when there is no value)
- `SPEC.md`: the complete rules.
- A small set of sample events and a note reproducing some of the symptoms. No grading tests.

## Rules (all stated in SPEC.md)

| Event | Meaning |
|---|---|
| `set` | A single-valued attribute such as employee ID or team. For the same employee and key, the highest `version` wins |
| `retract` | A removal carrying a `version`, compared by version together with `set` |
| `add` | One expense amount (integer cents), summed per key |
| `void` | Cancels one `add` by its `event_id` |

1. An `event_id` takes effect once. Repeated deliveries have identical content.
2. `version` is unique for a given employee and key.
3. Results do not depend on event order or batching. A `void` may arrive before the `add` it cancels.
4. `ingest` may be killed at any moment. `get` must still work afterwards, values for keys the interrupted file does not touch must be unchanged, and rerunning the same file must give the same result as an uninterrupted run.

## Taking over state from the previous version (added after the first trial)

The first version of the task was too easy: all three completed model attempts passed (the other two hit Docker errors). The fixed store must now also work on state directories written by the starting code.

1. Each claim in the old `state.json` is a delivered `add`; repeated entries count once, and a later `void` cancels it.
2. Each old fact counts as a `set` with version 0.
3. The old `handled.log` is not proof that data was stored, so it must not cause an event to be ignored.
4. After takeover, results depend only on the old `state.json` and newly delivered events.
5. `get` works before the first new `ingest`, and the interruption rule covers that first `ingest`.

The grader creates old state by running a copy of the starting code, then adds IDs to the log whose data was never saved.

## Defects in the starting code

An older version arriving later overwrites a newer value; a duplicate `add` is counted twice; an early `void` is dropped; the state file is overwritten in place; an event is marked as processed before its data is written.

## Grading

- The grader holds a naive reference implementation. It generates event streams from fixed random seeds, shuffles and batches them, inserts duplicates, and compares the output of `get`.
- The two interruption categories use one seed (the others use three) to stay within the 900-second verifier limit.
- Crash tests: `strace` fault injection kills the process at the Nth disk-writing system call (for each N until the kill no longer triggers), then checks that `get` works and that a rerun gives the correct result. This does not depend on timing, or on whether the solution uses files or SQLite.
- The reward is 0 or 1; every check must pass for 1. A fractional reward would give the starting code a non-zero score. The log lists results by category to support the report.

## Acceptance

- The oracle scores 1. A second correct solution built differently (such as atomic rename with JSON) also scores 1.
- The starting code scores 0, and so do common partial fixes (deduplication only; atomic writes only; ignoring an early `void`).
- The environment builds from a clean checkout, and grading the same submission twice gives the same result.

## Approaches considered

| Approach | Trade-off |
|---|---|
| Repair a memory store (chosen) | Deterministic grading and close to the Assignment 1 experience; difficulty is unknown until it is run |
| Reconcile records against business rules | Likely to lose difficulty points through ambiguous rules |
| Speed up code without changing behavior | Timing-based grading is unstable |

## Decisions

- Yours: the focus on state correctness, and reusing the Assignment 1 employee-assistant setting.
- Mine (open to change): the command-line interface, the four event types, standard library only, `strace` crash injection, and 0/1 scoring.

## Risks

- Verified: `strace` injection works in a native arm64 container but silently does nothing under x86 emulation on this Mac. The grader therefore first checks that injection works and reports an error, with no reward, if it does not. Native x86 has not been tested here.
- **The task may be too easy.** Ways to raise difficulty, each to be stated in SPEC.md first: two `ingest` processes writing the same state directory concurrently; taking over a state directory already corrupted by the old version.
- Cost: based on the earlier runs, about $0.04–0.50 per attempt. Each round is 5 attempts, and tuning difficulty may take several rounds.

## Deliverables

`tasks/assistant-memory-repair/` (with `artifacts/`: 1 oracle run and 5 model runs) and a one-page `report.pdf`.

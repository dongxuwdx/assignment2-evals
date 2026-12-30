# memstore specification

## Command line

    python -m memstore ingest <events.jsonl> --state <dir>
    python -m memstore get <employee> <key> --state <dir>

`ingest` applies every event in the file to the store kept in `<dir>`, creating
the directory if needed, and exits 0. `get` prints one JSON value on stdout and
exits 0: a string, an integer, or `null` when there is no value (including when
`<dir>` does not exist yet).

## Events

One JSON object per line. Every event has a unique `event_id` and a `type`.

| type      | other fields                          | meaning |
|-----------|---------------------------------------|---------|
| `set`     | `employee`, `key`, `value`, `version` | the value of a single-valued attribute |
| `retract` | `employee`, `key`, `version`          | that attribute has no value |
| `add`     | `employee`, `key`, `amount_cents`     | one expense claim |
| `void`    | `target`                              | cancels the `add` whose `event_id` is `target` |

A key is used either with `set`/`retract` or with `add`, never both. `void`
targets only `add` events. Input files are well formed.

## Rules

1. **Latest version wins.** For each employee and key, the `set` or `retract`
   with the highest `version` decides the value. `version` is a positive integer,
   unique per employee and key.
2. **Totals.** For an `add` key, `get` returns the sum of `amount_cents` over its
   claims that are not voided, or `null` if there are none.
3. **Exactly once.** The same event may be delivered more than once, in one file
   or in several. Repeated deliveries are identical and count once.
4. **Any order.** Results do not depend on the order of events or on how they are
   split into files. A `void` may arrive before its target, and the target may
   never arrive.
5. **Interruption.** The `ingest` process may be killed at any moment (for
   example with SIGKILL). Afterwards:
   - `get` still exits 0 and prints valid JSON;
   - for every employee and key that the interrupted file does not affect, `get`
     returns the same value as before that `ingest` started;
   - running `ingest` again on the same file gives exactly the same results as if
     it had never been interrupted.

## Taking over state from the previous version

The code now in `memstore/store.py` is the previous version. It is running in
production, so `<dir>` may already hold what it wrote. The fixed version must
work on such a directory, using the same `--state <dir>`.

The previous version writes two files:

- `state.json`:
  `{"facts": {employee: {key: value}}, "claims": {employee: {key: [[event_id, amount_cents], ...]}}}`
- `handled.log`: event IDs, one per line.

In a directory you are given, `state.json` is either absent or complete, valid
JSON. It is read as follows.

6. **Old claims.** Each `[event_id, amount_cents]` entry is an `add` event that
   has been delivered. The same entry may be listed more than once; it counts
   once. A later delivery of that event is a repeat, and a later `void` of it
   cancels it.
7. **Old values.** The previous version did not store versions. Treat each entry
   in `facts` as a `set` with version 0, so any `set` or `retract` delivered to
   the fixed version replaces it.
8. **The old log is not proof.** The previous version wrote an ID to
   `handled.log` before saving the data, so a listed event may never have been
   stored. An event delivered to the fixed version must take effect even if its
   ID is in that log.

So after takeover, results are determined only by the contents of `state.json`
and the events delivered to the fixed version. For example, a claim that the
previous version cancelled is absent from `state.json`; if that `add` is
delivered again without its `void`, it counts.

`get` must give these results even before the first `ingest` by the fixed
version, and rule 5 also applies to that first `ingest`.

## Limits

Only one `ingest` runs at a time. Power loss is out of scope: only the process is
killed, not the machine.

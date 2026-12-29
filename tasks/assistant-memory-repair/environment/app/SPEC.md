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

Only one `ingest` runs at a time. Power loss is out of scope: only the process is
killed, not the machine.

# memstore

Memory store for the employee assistant. See `SPEC.md`.

    python -m memstore ingest examples/week1.jsonl --state /tmp/state
    python -m memstore get E1042 team --state /tmp/state

The code here is the version now in production. Its state directories hold real
data that must survive the fix (see "Taking over state" in `SPEC.md`).

## Reported problems

- "I moved to Firmware, but after last night's sync it says Platform again."
- "My travel total is higher than what I actually claimed."

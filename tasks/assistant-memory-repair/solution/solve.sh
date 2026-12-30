#!/bin/bash
set -euo pipefail

# Store the raw events once each, in one transaction per file, and derive every
# answer from them. Order and repetition then cannot matter. The previous
# version's state.json is only ever read, as extra events, so taking it over
# needs no migration step that could be interrupted.
cat > /app/memstore/store.py <<'PY'
import json
import sqlite3
from pathlib import Path


def _connect(state_dir):
    db = sqlite3.connect(Path(state_dir) / "events.db")
    db.execute("CREATE TABLE IF NOT EXISTS events (event_id TEXT PRIMARY KEY, body TEXT)")
    return db


def _legacy(state_dir):
    path = Path(state_dir) / "state.json"
    if not path.exists():
        return []
    state = json.loads(path.read_text())
    events = [
        {"event_id": f"legacy:{emp}:{key}", "type": "set", "employee": emp,
         "key": key, "value": value, "version": 0}
        for emp, keys in state["facts"].items()
        for key, value in keys.items()
    ]
    events += [
        {"event_id": event_id, "type": "add", "employee": emp, "key": key,
         "amount_cents": amount}
        for emp, keys in state["claims"].items()
        for key, claims in keys.items()
        for event_id, amount in claims
    ]
    return events


def ingest(events_path, state_dir):
    Path(state_dir).mkdir(parents=True, exist_ok=True)
    events = [json.loads(line) for line in Path(events_path).read_text().splitlines()]
    db = _connect(state_dir)
    with db:
        db.executemany(
            "INSERT OR IGNORE INTO events VALUES (?, ?)",
            [(e["event_id"], json.dumps(e)) for e in events],
        )
    db.close()


def get(employee, key, state_dir):
    events = _legacy(state_dir)
    if (Path(state_dir) / "events.db").exists():
        db = _connect(state_dir)
        events += [json.loads(body) for (body,) in db.execute("SELECT body FROM events")]
        db.close()
    # One entry per event: a redelivery repeats what state.json already holds.
    events = list({e["event_id"]: e for e in events}.values())

    voided = {e["target"] for e in events if e["type"] == "void"}
    mine = [e for e in events if e.get("employee") == employee and e.get("key") == key]
    claims = [e["amount_cents"] for e in mine if e["type"] == "add" and e["event_id"] not in voided]
    if claims:
        return sum(claims)
    versions = [e for e in mine if e["type"] in ("set", "retract")]
    if not versions:
        return None
    return max(versions, key=lambda e: e["version"]).get("value")
PY

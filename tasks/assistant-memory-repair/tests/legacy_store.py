"""State lives in two files: the current facts and a log of handled event IDs."""

import json
from pathlib import Path


def _load(state_dir):
    path = Path(state_dir) / "state.json"
    if not path.exists():
        return {"facts": {}, "claims": {}}
    return json.loads(path.read_text())


def _save(state_dir, state):
    with open(Path(state_dir) / "state.json", "w") as f:
        json.dump(state, f)


def _handled(state_dir):
    path = Path(state_dir) / "handled.log"
    return set(path.read_text().split()) if path.exists() else set()


def ingest(events_path, state_dir):
    Path(state_dir).mkdir(parents=True, exist_ok=True)
    state = _load(state_dir)
    handled = _handled(state_dir)

    for line in Path(events_path).read_text().splitlines():
        event = json.loads(line)
        if event["event_id"] in handled:
            continue
        with open(Path(state_dir) / "handled.log", "a") as log:
            log.write(event["event_id"] + "\n")

        if event["type"] == "set":
            state["facts"].setdefault(event["employee"], {})[event["key"]] = event["value"]
        elif event["type"] == "retract":
            state["facts"].get(event["employee"], {}).pop(event["key"], None)
        elif event["type"] == "add":
            claims = state["claims"].setdefault(event["employee"], {}).setdefault(event["key"], [])
            claims.append([event["event_id"], event["amount_cents"]])
        elif event["type"] == "void":
            for keys in state["claims"].values():
                for claims in keys.values():
                    claims[:] = [c for c in claims if c[0] != event["target"]]
        _save(state_dir, state)


def get(employee, key, state_dir):
    state = _load(state_dir)
    claims = state["claims"].get(employee, {}).get(key)
    if claims:
        return sum(amount for _, amount in claims)
    return state["facts"].get(employee, {}).get(key)

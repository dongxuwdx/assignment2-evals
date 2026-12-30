"""Compare memstore with a naive reference model, including killed ingests."""

import json
import random
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import legacy_store

EMPLOYEES = ["E1042", "E2077", "E3310", "E4555"]
FACT_KEYS = ["employee_id", "team", "manager"]
CLAIM_KEYS = ["travel", "meals"]
# Groups of system calls at which ingest is killed. "?" skips names an
# architecture does not have.
SYSCALLS = [
    "?open,openat,?creat",
    "write,pwrite64,?writev,?pwritev,?pwritev2",
    "?rename,?renameat,?renameat2",
    "fsync,fdatasync",
    "ftruncate,?truncate",
    "?unlink,?unlinkat",
]
MAX_KILL_POINTS = 40


class Failure(Exception):
    pass


# --- reference model ---------------------------------------------------------

def expected(events):
    unique = {e["event_id"]: e for e in events}.values()
    voided = {e["target"] for e in unique if e["type"] == "void"}
    result = {(emp, key): None for emp in EMPLOYEES for key in FACT_KEYS + CLAIM_KEYS}
    latest = {}
    for e in unique:
        if e["type"] in ("set", "retract"):
            slot = (e["employee"], e["key"])
            if slot not in latest or e["version"] > latest[slot]["version"]:
                latest[slot] = e
        elif e["type"] == "add" and e["event_id"] not in voided:
            slot = (e["employee"], e["key"])
            result[slot] = (result[slot] or 0) + e["amount_cents"]
    for slot, e in latest.items():
        result[slot] = e.get("value")
    return result


# --- event generation --------------------------------------------------------

def generate(rng, size, prefix, voids=True, retracts=True):
    events, versions = [], {}
    for i in range(size):
        event_id = f"{prefix}{i}"
        emp = rng.choice(EMPLOYEES)
        if rng.random() < 0.55:
            key = rng.choice(FACT_KEYS)
            pool = versions.setdefault((emp, key), rng.sample(range(1, 200), 60))
            event = {"event_id": event_id, "employee": emp, "key": key, "version": pool.pop()}
            if retracts and rng.random() < 0.2:
                event["type"] = "retract"
            else:
                event.update(type="set", value=f"v{rng.randrange(10**6)}")
        else:
            event = {"event_id": event_id, "type": "add", "employee": emp,
                     "key": rng.choice(CLAIM_KEYS), "amount_cents": rng.randrange(100, 100000)}
        events.append(event)
    if voids:
        adds = [e for e in events if e["type"] == "add"]
        targets = [e["event_id"] for e in rng.sample(adds, len(adds) // 3)]
        targets.append(f"{prefix}never-arrives")
        events += [{"event_id": f"{prefix}void{i}", "type": "void", "target": t}
                   for i, t in enumerate(targets)]
    return events


# --- running the program under test ------------------------------------------

def run(args, prefix=()):
    command = [*prefix, sys.executable, "-B", "-m", "memstore", *args]
    return subprocess.run(command, cwd="/app", capture_output=True, text=True, timeout=30)


def write_events(work, name, events):
    path = work / name
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    return path


def ingest(path, state):
    result = run(["ingest", str(path), "--state", str(state)])
    if result.returncode != 0:
        raise Failure(f"ingest exited {result.returncode}: {result.stderr[-400:]}")


def check(state, events, slots=None, when="", others_must_run=False):
    """Compare every slot, or only `slots`. The rest may hold any value after a
    kill, but with `others_must_run` their `get` must still succeed."""
    for slot, want in expected(events).items():
        compare = slots is None or slot in slots
        if not compare and not others_must_run:
            continue
        result = run(["get", *slot, "--state", str(state)])
        try:
            got = json.loads(result.stdout)
        except ValueError:
            got = f"<invalid output, exit {result.returncode}: {result.stderr[-300:]}>"
        wrong = compare and (got != want or type(got) is not type(want))
        if result.returncode != 0 or isinstance(got, str) and got.startswith("<invalid") or wrong:
            raise Failure(f"{when}get {slot[0]} {slot[1]}: expected {want!r}, got {got!r}")


def scenario(work, batches):
    state = work / "state"
    seen = []
    for i, batch in enumerate(batches):
        ingest(write_events(work, f"b{i}.jsonl", batch), state)
        seen += batch
    check(state, seen)


def split(rng, events, parts):
    cuts = sorted(rng.sample(range(1, len(events)), parts - 1))
    return [events[a:b] for a, b in zip([0, *cuts], [*cuts, len(events)])]


# --- checks ------------------------------------------------------------------

def test_empty_state(work, seed):
    check(work / "missing", [])


def test_in_order(work, seed):
    events = generate(random.Random(seed), 40, "a", voids=False, retracts=False)
    events.sort(key=lambda e: e.get("version", 0))
    scenario(work, [events])


def test_versions_and_order(work, seed):
    rng = random.Random(seed)
    events = generate(rng, 80, "b", voids=False)
    rng.shuffle(events)
    scenario(work, split(rng, events, 4))


def test_duplicates(work, seed):
    rng = random.Random(seed)
    events = generate(rng, 60, "c", voids=False, retracts=False)
    events.sort(key=lambda e: e.get("version", 0))
    within = [x for e in events for x in ([e, e] if rng.random() < 0.3 else [e])]
    scenario(work, [within, rng.sample(events, 20)])


def test_voids(work, seed):
    rng = random.Random(seed)
    events = generate(rng, 70, "d")
    rng.shuffle(events)
    events += rng.sample(events, 20)
    scenario(work, split(rng, events, 5))


def kill_points(work, base, path, syscalls):
    """Ordinals of the calls in this group that touch the state directory."""
    state = work / "state"
    shutil.rmtree(state, ignore_errors=True)
    shutil.copytree(base, state)
    trace = work / "trace"
    # -y prints the path behind each file descriptor.
    prefix = ["strace", "-f", "-qq", "-y", "-o", str(trace), "-e", f"trace={syscalls}",
              "-e", "signal=none"]
    run(["ingest", str(path), "--state", str(state)], prefix)
    calls = [line for line in trace.read_text(errors="replace").splitlines()
             if "resumed>" not in line and "+++" not in line]
    return [n for n, line in enumerate(calls, 1) if str(state) in line]


def kill_everywhere(work, base, before, second):
    """Kill the ingest of `second` into a copy of `base`, which holds `before`."""
    path = write_events(work, "second.jsonl", second)
    voided = {e["target"] for e in second if e["type"] == "void"}
    affected = {(e["employee"], e["key"]) for e in before + second
                if "employee" in e and (e in second or e["event_id"] in voided)}
    untouched = set(expected(before)) - affected

    for syscalls in SYSCALLS:
        found = kill_points(work, base, path, syscalls)
        step = max(1, len(found) // MAX_KILL_POINTS)
        points = sorted({*found[::step], *found[-5:]})
        for n in points:
            state = work / "state"
            shutil.rmtree(state, ignore_errors=True)
            shutil.copytree(base, state)
            prefix = ["strace", "-f", "-qq", "-o", "/dev/null", "-e", f"trace={syscalls}",
                      "-e", f"inject={syscalls}:signal=SIGKILL:when={n}"]
            run(["ingest", str(path), "--state", str(state)], prefix)
            when = f"after a kill at {syscalls.split(',')[0]} #{n}: "
            check(state, before, untouched, when, others_must_run=True)
            ingest(path, state)
            check(state, before + second, when=when + "then rerun: ")


def test_interruption(work, seed):
    rng = random.Random(seed)
    first = generate(rng, 30, "e")
    second = generate(rng, 10, "f")
    # Events from the first batch are redelivered, and some are voided later.
    second += rng.sample(first, 4)
    second += [{"event_id": "late-void", "type": "void",
                "target": next(e["event_id"] for e in first if e["type"] == "add")}]
    rng.shuffle(second)

    base = work / "base"
    ingest(write_events(work, "first.jsonl", first), base)
    check(base, first)
    kill_everywhere(work, base, first, second)


# --- state written by the previous version -----------------------------------

def inherited(work, rng, size):
    """Run the previous version, then return its directory, what that directory
    means under SPEC.md, the events it was sent and the ones it only logged."""
    base = work / "base"
    sent = generate(rng, size, "g")
    rng.shuffle(sent)
    for i, batch in enumerate(split(rng, sent, 3)):
        # Repeats within one file are what the previous version double-counts.
        batch = batch + rng.sample(batch, len(batch) // 4)
        legacy_store.ingest(write_events(work, f"old{i}.jsonl", batch), base)

    # Logged, but killed before the data was saved.
    lost = generate(rng, 12, "h", voids=False)
    with open(base / "handled.log", "a") as log:
        log.writelines(e["event_id"] + "\n" for e in lost)

    state = json.loads((base / "state.json").read_text())
    meaning = [{"event_id": f"old:{emp}:{key}", "type": "set", "employee": emp,
                "key": key, "value": value, "version": 0}
               for emp, keys in state["facts"].items() for key, value in keys.items()]
    meaning += [{"event_id": event_id, "type": "add", "employee": emp, "key": key,
                 "amount_cents": amount}
                for emp, keys in state["claims"].items()
                for key, claims in keys.items() for event_id, amount in claims]
    return base, meaning, sent, lost


def later_events(rng, meaning, sent, lost, size):
    """What the fixed version receives: new events, repeats, lost events and
    voids of claims inherited from the previous version."""
    events = generate(rng, size, "i", voids=False)
    events += rng.sample(sent, len(sent) // 4) + lost
    claims = sorted({e["event_id"] for e in meaning if e["type"] == "add"})
    events += [{"event_id": f"takeover-void{i}", "type": "void", "target": target}
               for i, target in enumerate(rng.sample(claims, min(3, len(claims))))]
    rng.shuffle(events)
    return events


def test_takeover_read(work, seed):
    base, meaning, _, _ = inherited(work, random.Random(seed), 50)
    check(base, meaning)


def test_takeover_ingest(work, seed):
    rng = random.Random(seed)
    base, meaning, sent, lost = inherited(work, rng, 50)
    seen = list(meaning)
    for i, batch in enumerate(split(rng, later_events(rng, meaning, sent, lost, 30), 3)):
        ingest(write_events(work, f"new{i}.jsonl", batch), base)
        seen += batch
        check(base, seen)


def test_takeover_interruption(work, seed):
    rng = random.Random(seed)
    base, meaning, sent, lost = inherited(work, rng, 30)
    second = later_events(rng, meaning, sent, lost, 8)
    # No `get` runs on `base` itself, so the first use of the fixed version is
    # the ingest that gets killed.
    kill_everywhere(work, base, meaning, second)


def injection_works():
    result = subprocess.run(
        ["strace", "-f", "-qq", "-o", "/dev/null", "-e", "trace=write",
         "-e", "inject=write:signal=SIGKILL:when=1",
         sys.executable, "-c", "import os; os.write(1, b'x')"],
        capture_output=True, timeout=30,
    )
    return result.returncode in (-signal.SIGKILL, 128 + signal.SIGKILL)


def main():
    if not injection_works():
        print("VERIFIER ERROR: strace cannot inject faults here (for example under CPU emulation).")
        return 2
    tests = [test_empty_state, test_in_order, test_versions_and_order, test_duplicates,
             test_voids, test_interruption, test_takeover_read, test_takeover_ingest,
             test_takeover_interruption]
    failed = 0
    for test in tests:
        try:
            # Each interruption check kills and reruns ingest hundreds of times.
            seeds = (11,) if "interruption" in test.__name__ else (11, 23, 47)
            for seed in seeds:
                with tempfile.TemporaryDirectory() as work:
                    test(Path(work), seed)
            print(f"PASS {test.__name__}", flush=True)
        except (Failure, subprocess.TimeoutExpired) as error:
            failed += 1
            print(f"FAIL {test.__name__}: {error}", flush=True)
    print(f"{len(tests) - failed}/{len(tests)} categories passed")
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        import traceback

        traceback.print_exc()
        sys.exit(2)

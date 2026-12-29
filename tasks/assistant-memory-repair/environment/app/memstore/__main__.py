import argparse
import json

from memstore.store import get, ingest


def main():
    parser = argparse.ArgumentParser(prog="memstore")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("ingest")
    p.add_argument("events")
    p.add_argument("--state", required=True)
    p = commands.add_parser("get")
    p.add_argument("employee")
    p.add_argument("key")
    p.add_argument("--state", required=True)
    args = parser.parse_args()
    if args.command == "ingest":
        ingest(args.events, args.state)
    else:
        print(json.dumps(get(args.employee, args.key, args.state)))


if __name__ == "__main__":
    main()

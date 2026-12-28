"""Append-only local study ledger. Python 3.9+, standard library."""
import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def unique_keys(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)


def fields(data, keys):
    require(isinstance(data, dict), "Expected JSON object")
    for key in keys.split():
        require(isinstance(data.get(key), str) and data[key].strip(), "Missing text: " + key)


def create(path, obj):
    """Publish a complete immutable snapshot. One coordinator per directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        tmp = Path(temp.name)
    try:
        tmp.write_bytes(text.encode("utf-8"))
        if os.name == "nt":
            os.rename(tmp, path)  # Windows refuses to replace an existing destination.
        else:
            os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def history(root, verify=True):
    frozen = root / "ledger"
    events = sorted(frozen.glob("*.json"))
    records = []
    verified = {}
    previous = None
    for i, path in enumerate(events):
        kind = "finish" if i % 2 else "plan"
        require(path.name == f"{i+1:06d}-{kind}.json", "Broken event order")
        obj = read(path)
        require(obj["previous"] == previous, "Changed event before " + path.name)
        previous = digest(path)
        records.append(obj["data"])
        if verify:
            for key, value in obj["hashes"].items():
                path = (root / key).resolve()
                require(path.is_relative_to(root), "File outside study")
                if path not in verified:
                    verified[path] = digest(path)
                require(verified[path] == value, "Changed artifact: " + key)
    return records, previous


def last_event(records):
    """Show routine progress without disclosing a holdout outcome to new investigators."""
    finished = len(records) % 2 == 0
    plan = records[-2] if finished else records[-1]
    if plan["mode"] == "confirmation":
        return {"mode": "confirmation", "stage": "recorded" if finished else "pending",
                "redacted": True}
    return dict(records[-1], mode=plan["mode"])


def append(root, records, previous, action, data):
    frozen = root / "ledger"
    expected = "finish" if len(records) % 2 else "plan"
    require(action == expected, "Expected " + expected + " FILE")
    if expected == "plan":
        fields(data, "question hypothesis prediction falsifier source unit split metric comparator mode")
        require(data["mode"] in ("exploration", "confirmation", "simulation"), "Unknown mode")
        if data["mode"] == "confirmation":
            fields(data, "independence")
            seen = {item["split"].strip().casefold() for item in records[::2]}
            require(data["split"].strip().casefold() not in seen, "Split already used or reserved")
            require(data.get("files"), "Attach frozen analysis and split manifest")
    else:
        fields(data, "decision evidence limitations next")
        require(data["decision"] in ("supported", "contradicted", "inconclusive", "blocked"), "Unknown decision")
    hashes = {}
    files = data.get("files", [])
    require(isinstance(files, list), "files must be a list")
    if expected == "finish" and data["decision"] != "blocked":
        require(files, "Attach analysis and result files")
    for name in files:
        require(isinstance(name, str) and not Path(name).is_absolute(), "Use relative study paths")
        path = (root / name).resolve()
        require(path.is_relative_to(root) and not path.is_relative_to(frozen), "Use study files outside ledger")
        hashes[path.relative_to(root).as_posix()] = digest(path)
    require(len(hashes) == len(files), "Repeated artifact")
    record = dict(utc=datetime.now(timezone.utc).isoformat(), previous=previous, data=data, hashes=hashes)
    target = frozen / f"{len(records)+1:06d}-{expected}.json"
    create(target, record)
    return dict(event=target.name, head=digest(target))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("action", choices=["plan", "finish", "status", "verify"])
    parser.add_argument("file", nargs="?", type=Path)
    args = parser.parse_args()
    root = args.directory.resolve()
    records, previous = history(root, verify=args.action != "status")
    expected = "finish" if len(records) % 2 else "plan"
    if args.action in ("status", "verify"):
        require(records, "No recorded events")
        used = {p["split"].strip().casefold() for p in records[::2] if p["mode"] == "confirmation"}
        print(json.dumps(dict(events=len(records), next=expected, last=last_event(records),
                              reserved=sorted(used), head=previous), ensure_ascii=False))
        return
    require(args.action == expected and args.file, "Expected " + expected + " FILE")
    active = root / "arena" / f"{len(records)//2+1:06d}" / "round.json"
    require(not active.exists(), "Use arena.py for the active tournament")
    data = read(args.file)
    require("arena" not in data, "Reserved field: arena")
    result = append(root, records, previous, args.action, data)
    print(result["event"], result["head"])


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError) as exc:
        raise SystemExit(str(exc))

# SPDX-License-Identifier: Apache-2.0

"""Read the public AutoRubric trajectories without running any model or tool."""

import argparse
import csv
import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "trajectories"
DOMAINS = ("tau", "coding", "web")
INVALID = "Invalid action. Return one JSON object matching the available actions."


def _require(valid: bool, label: str) -> None:
    if not valid:
        raise ValueError(f"Trajectory verification failed for {label}")


def _table(path: Path) -> dict[str, dict]:
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    result = {r["id"]: r for r in rows}
    _require(len(rows) == len(result), f"duplicate ID in {path.name}")
    return result


def _read(domain: str, data: Path) -> Iterator[tuple[int, bytes]]:
    _require(domain in DOMAINS, domain)
    with gzip.open(data / f"{domain}.jsonl.gz", "rb") as f:
        yield from enumerate(f, 1)


def _check_record(record: dict, row: dict, job: dict) -> None:
    key = row["id"]
    job_data = {k: str(v) for k, v in record["job"].items()}
    _require(
        job_data == job
        and all(job[k] == row[k] for k in ("id", "task_id", "alias", "role", "repeat")),
        key,
    )
    body = {k: v for k, v in record.items() if k != "sha256"}
    payload = json.dumps(
        body, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    _require(
        hashlib.sha256(payload).hexdigest() == record["sha256"] == row["sha256"], key
    )
    _require(int(row["masked"]) == int(row["source_sha256"] != row["sha256"]), key)
    turns = len(record["calls"])
    events = record["steps"]
    _require(
        len(events) == 1 + 2 * turns == int(row["steps"])
        and events[0]["role"] == "user",
        key,
    )
    _require(len(record["dropped_pairs"]) == turns == int(row["turns"]), key)
    _require(
        record["status"] == row["status"] and row["domain"] == key.split("-")[0], key
    )
    _require(
        all(
            e["id"] == f"s{i}" and isinstance(e["content"], str)
            for i, e in enumerate(events)
        ),
        key,
    )
    tool_pairs = invalid = 0
    for a, b in zip(events[1::2], events[2::2]):
        _require(a["role"] == "assistant", key)
        if "tool_name" not in a:
            _require(b["role"] == "user" and "tool_name" not in b, key)
            invalid += b["content"] == INVALID
            continue
        _require(b["role"] == "tool" and a["tool_name"] == b["tool_name"], key)
        text = a["content"].strip()
        if text.startswith("```") and text.endswith("```"):
            text = text[3:-3].removeprefix("json").strip()
        if row["domain"] == "tau":
            expected = {"name": a["tool_name"], "arguments": a["arguments"]}
        else:
            expected = {"action": a["tool_name"], **a["arguments"]}
        _require(json.loads(text) == expected, f"{key} {a['id']} arguments")
        tool_pairs += 1
    _require(tool_pairs == int(row["tool_pairs"]), key)
    _require(record["invalid_actions"] == invalid == int(row["invalid_actions"]), key)


def _check_gemini(rows: dict, jobs: dict, manifest: dict, missing: dict) -> None:
    """Check the holdout against the original task IDs, study hashes and seeds."""
    base = _table(ROOT / "results/detail/local_jobs.csv")
    model = "gemini-3.1-flash-lite"
    expected = {}
    for job in base.values():
        if job["role"] == "query":
            key = job["id"].replace("-q38_27b-", "-gemini-")
            expected[key] = dict(job, id=key, alias="gemini", model=model)
    _require(jobs == expected and len(jobs) == 1477, "Gemini plan")
    _require(
        rows.keys().isdisjoint(missing)
        and rows.keys() | missing.keys() == jobs.keys()
        and len(rows) == manifest["published"]
        and len(missing) == manifest["missing"]
        and manifest["planned"] == len(jobs)
        and manifest["role"] == "query"
        and manifest["model"] == model,
        "Gemini job coverage",
    )
    for key, row in missing.items():
        turns = [int(n) for n in row["blocked_turns"].split("|")]
        _require(
            row["task_id"] == jobs[key]["task_id"]
            and row["domain"] == key.split("-")[0]
            and row["reason"] == "blocked_response"
            and 0 < len(set(turns)) <= int(row["blocked_receipts"])
            and min(turns) >= 1,
            key,
        )
    recovered = manifest["offline_replay"]
    _require(
        recovered == ["coding-0420-gemini-1"]
        and set(recovered) <= rows.keys()
        and manifest["direct"] + len(recovered) == len(rows),
        "replay coverage",
    )
    for key, row in rows.items():
        origin = "offline_replay" if key in recovered else "collected"
        _require(row["origin"] == origin, key)
    for domain in DOMAINS:
        statuses = Counter(
            row["status"] for row in rows.values() if row["domain"] == domain
        )
        _require(dict(statuses) == manifest["statuses"][domain], domain)


def _verify(rows: dict, jobs: dict, data: Path) -> None:
    manifest = json.loads((data / "summary.json").read_bytes())
    required = {"summary.json", "index.csv", *(f"{d}.jsonl.gz" for d in DOMAINS)}
    if data == DATA:
        origin = json.loads((ROOT / "results/comparison/source.json").read_bytes())
        _require(
            manifest["source_archive_sha256"] == origin["sha256"], "source archive"
        )
        _require(
            rows.keys() == jobs.keys() and len(rows) == origin["verified"],
            "job coverage",
        )
    else:
        required.update(("missing.csv", "jobs.csv"))
        _check_gemini(rows, jobs, manifest, _table(data / "missing.csv"))
    checks = (data / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    expected = {line[66:]: line[:64] for line in checks}
    _require(required == expected.keys() and len(expected) == len(checks), "file list")
    for name, checksum in expected.items():
        _require(
            hashlib.sha256((data / name).read_bytes()).hexdigest() == checksum, name
        )
    total = Counter()
    for domain in DOMAINS:
        counts = Counter()
        for number, raw in _read(domain, data):
            record = json.loads(raw)
            key = record["job"]["id"]
            row = rows.pop(key)
            _require(domain == row["domain"] and int(row["line"]) == number, key)
            _check_record(record, row, jobs[key])
            counts.update(
                episodes=1,
                turns=int(row["turns"]),
                steps=int(row["steps"]),
                tools=int(row["tool_pairs"]),
                invalid=int(row["invalid_actions"]),
                masked=int(row["masked"]),
            )
            example = data / "examples" / f"{key}.json"
            if example.exists():
                _require(json.loads(example.read_bytes()) == record, f"example {key}")
        _require(dict(counts) == manifest["domains"][domain], domain)
        total.update(counts)
        print(
            f"{domain}: {counts['episodes']:,} trajectories, {counts['turns']:,} turns, {counts['tools']:,} tool pairs"
        )
    _require(not rows, "missing IDs")
    print(
        f"Verified {total['episodes']:,} trajectories, {total['turns']:,} turns, {total['tools']:,} tool pairs"
    )


def main() -> None:
    """Verify all records or print one run or one 1-based action and response."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gemini", action="store_true", help="Read the separate Gemini holdout"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "verify", help="Check every file, run, action, response and index entry"
    )
    show = commands.add_parser("show", help="Print a run as JSON")
    show.add_argument("job_id")
    show.add_argument(
        "--turn", type=int, help="Print the indicated 1-based turn with its feedback"
    )
    args = parser.parse_args()
    data = DATA / "gemini" if args.gemini else DATA
    rows = _table(data / "index.csv")
    jobs = _table(
        data / "jobs.csv" if args.gemini else ROOT / "results/detail/local_jobs.csv"
    )
    if args.command == "verify":
        _verify(rows, jobs, data)
        return
    row = rows.get(args.job_id)
    if row is None:
        if args.gemini and args.job_id in jobs:
            parser.error("No complete record. See trajectories/gemini/missing.csv.")
        parser.error(f"Unknown run ID. See {data.relative_to(ROOT)}/index.csv.")
    line = next(
        (raw for n, raw in _read(row["domain"], data) if n == int(row["line"])), None
    )
    _require(line is not None, args.job_id)
    record = json.loads(line)
    _check_record(record, row, jobs[args.job_id])
    if args.turn is not None:
        if not 1 <= args.turn <= len(record["calls"]):
            parser.error(f"Turn must be between 1 and {len(record['calls'])}")
        n = args.turn
        record = dict(
            job=record["job"],
            turn=n,
            call=record["calls"][n - 1],
            output=record["steps"][2 * n - 1],
            feedback=record["steps"][2 * n],
        )
    json.dump(record, sys.stdout, ensure_ascii=False, indent=2)
    print()


if __name__ == "__main__":
    main()

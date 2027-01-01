# SPDX-License-Identifier: Apache-2.0
"""Read or verify the Office public export using the Python standard library."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "trajectories" / "office"
MODELS = {
    "q35_35b": ("Qwen/Qwen3.5-35B-A3B", 5),
    "q35_122b": ("Qwen/Qwen3.5-122B-A10B", 1),
    "q38_flash_next": ("Qwen/Qwen3.8-Flash-Next", 1),
    "q4_35b": ("Qwen/Qwen4-35B-A3B", 1),
    "llama4_scout": ("meta-llama/Llama-4-Scout-17B-16E-Instruct", 1),
    "q38_27b": ("Qwen/Qwen3.8-27B", 1),
}
DOMAINS = {"gym": 493, "wtm": 140}
SOURCES = {
    "original",
    "exact_database",
    "exact_workbook",
    "reconstructed_reference",
    "unscorable",
}
GRADE_FIELDS = [
    "script_pass",
    "official_pass",
    "workbook_score",
    "score_with_steps",
    "any_tool_success",
]


def check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def encode(obj: object) -> bytes:
    return json.dumps(
        obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def verify_job(job: dict) -> None:
    name, repeat = job["alias"], job["repeat"]
    d, i, task = job["domain"], job["task_index"], job["task_id"]
    model, count = MODELS[name]
    code = job["id"]
    check(d in DOMAINS and 0 <= i < DOMAINS[d] + 10, code)
    check(re.fullmatch(r"[a-zA-Z0-9_-]+", task) is not None, code)
    check(code == f"{d}-{i:04d}-{name}-{repeat}", code)
    check(1 <= repeat <= count and model == job["model"], code)
    check(job["role"] == ("query" if name == "q38_27b" else "support"), code)
    seed = int(digest(encode([20261212, d, task, repeat]))[:8], 16) % (2**31)
    check(job["seed"] == seed and job["stage"] == "main", code)


def matches_action(step: dict) -> bool:
    text = step["content"].strip()
    if text.startswith("<tool_call>") and text.endswith("</tool_call>"):
        text = text[len("<tool_call>") : -len("</tool_call>")].strip()
    fence = chr(96) * 3
    if text.startswith(fence) and text.endswith(fence):
        text = text[3:-3].removeprefix("json").strip()
    try:
        action = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return False
    return action == {"name": step["tool_name"], "arguments": step["arguments"]}


def verify_trace(tr: dict) -> dict:
    check(
        set(tr) == {"job", "steps", "calls", "invalid_actions", "status"},
        "trace schema",
    )
    job = tr["job"]
    verify_job(job)
    k = job["id"]
    steps, calls = tr["steps"], tr["calls"]
    check(tr["status"] in {"claimed", "finished", "step_limit", "context_limit"}, k)
    limit = 100 if job["domain"] == "gym" else 10
    check(0 < len(calls) <= limit, k)
    check(tr["status"] != "step_limit" or len(calls) == limit, k)
    for i, c in enumerate(calls):
        check(c["seed"] == (job["seed"] + i) % (2**31) and c["dropped"] >= 0, k)
        check(c["finish"] in {"stop", "length"}, k)
        check(math.isfinite(c["seconds"]) and c["seconds"] >= 0, k)
        counts = c["usage"]
        check(set(counts) == {"prompt_tokens", "completion_tokens", "total_tokens"}, k)
        check(all(type(v) is int and v >= 0 for v in counts.values()), k)
        check(
            counts["prompt_tokens"] + counts["completion_tokens"]
            == counts["total_tokens"],
            k,
        )
    for i, s in enumerate(steps):
        check(s["id"] == f"s{i}" and s["role"] in {"tool", "user", "assistant"}, k)
        check(isinstance(s["characters"], int) and s["characters"] >= 0, k)
        check(isinstance(s["content"], str), k)
    start = next(i for i, s in enumerate(steps) if s["role"] == "assistant")
    check(start > 0 and all(s["role"] == "user" for s in steps[:start]), k)
    events = steps[start:]
    check(len(events) == 2 * len(calls) - (tr["status"] == "finished"), k)
    invalid = tools = 0
    for i in range(0, len(events), 2):
        a = events[i]
        check(a["role"] == "assistant", k)
        if i + 1 == len(events):
            check("tool_name" not in a and not a.get("invalid"), k)
            break
        result = events[i + 1]
        if a.get("invalid"):
            invalid += 1
            check(result["role"] == "user" and "tool_name" not in a, k)
        else:
            tools += 1
            check(result["role"] == "tool" and a["tool_name"] == result["tool_name"], k)
            check(
                re.fullmatch(r"[a-zA-Z0-9_.:-]{1,180}", a["tool_name"]) is not None, k
            )
            check(a["argument_count"] >= 0, k)
            check(
                isinstance(a["arguments"], dict)
                and len(a["arguments"]) == a["argument_count"],
                k,
            )
            check(matches_action(a), k)
    check(invalid == tr["invalid_actions"], k)
    return dict(
        id=k,
        domain=job["domain"],
        task_id=job["task_id"],
        task_index=job["task_index"],
        alias=job["alias"],
        role=job["role"],
        repeat=job["repeat"],
        seed=job["seed"],
        status=tr["status"],
        turns=len(calls),
        steps=len(steps),
        tool_pairs=tools,
        invalid_actions=invalid,
    )


def verify_score(row: dict) -> None:
    k = row["id"]
    source = row["grade_source"]
    check(source in SOURCES, k)
    if source == "unscorable":
        check(all(row[f] == "" for f in GRADE_FIELDS), k)
    elif k.startswith("gym-"):
        check(source != "exact_workbook" and row["script_pass"] in ("True", "False"), k)
        check(
            row["official_pass"]
            == (row["script_pass"] if row["status"] == "claimed" else ""),
            k,
        )
        check(all(not row[f] for f in GRADE_FIELDS[2:]), k)
    else:
        check(
            source in {"original", "exact_workbook"}
            and row["any_tool_success"] in ("True", "False"),
            k,
        )
        for f in ("workbook_score", "score_with_steps"):
            v = float(row[f])
            check(math.isfinite(v) and 0 <= v <= 1, k)
        check(not row["script_pass"] and not row["official_pass"], k)


def stats(rows: list[dict]) -> dict:
    return {
        "episodes": len(rows),
        "tasks": len({(v["domain"], v["task_id"]) for v in rows}),
        "models": dict(Counter(v["alias"] for v in rows)),
        "status": dict(Counter(v["status"] for v in rows)),
        "grade_source": dict(Counter(v["grade_source"] for v in rows)),
        **{
            key: sum(int(v[key]) for v in rows)
            for key in ("turns", "steps", "tool_pairs", "invalid_actions")
        },
    }


def by_model(rows: list[dict]) -> list[dict]:
    """Aggregate comparable grades. Keep reference-only checks out of denominators."""
    result = []
    for domain in DOMAINS:
        for alias in sorted(MODELS):
            group = [r for r in rows if r["alias"] == alias and r["domain"] == domain]
            eligible = [
                r
                for r in group
                if r["grade_source"] in {"original", "exact_database", "exact_workbook"}
            ]
            row = dict(
                domain=domain,
                alias=alias,
                role=group[0]["role"],
                episodes=len(group),
                usable_scores=len(eligible),
                reference_only=sum(
                    v["grade_source"] == "reconstructed_reference" for v in group
                ),
                unscorable=sum(v["grade_source"] == "unscorable" for v in group),
                script_passes="",
                official_evaluations="",
                official_passes="",
                mean_workbook_score="",
            )
            if domain == "gym":
                row["script_passes"] = sum(v["script_pass"] == "True" for v in eligible)
                row["official_evaluations"] = sum(
                    bool(v["official_pass"]) for v in eligible
                )
                row["official_passes"] = sum(
                    v["official_pass"] == "True" for v in eligible
                )
            elif eligible:
                avg = sum(float(v["workbook_score"]) for v in eligible) / len(eligible)
                row["mean_workbook_score"] = f"{avg:.6f}"
            result.append({k: str(v) for k, v in row.items()})
    return result


def verify(base: Path = BASE) -> None:
    lines = (base / "SHA256SUMS").read_text().splitlines()
    expected = {s[66:]: s[:64] for s in lines}
    actual = {
        p.name: digest(p.read_bytes())
        for p in base.iterdir()
        if p.is_file() and p.name != "SHA256SUMS"
    }
    check(len(expected) == len(lines) and actual == expected, "file checksums")
    meta = json.loads((base / "summary.json").read_bytes())
    check(
        meta["mode"] == "masked" and meta["schema"] == "autorubric-office-v1",
        "unknown format",
    )
    rows = load_csv(base / "index.csv")
    check(len(rows) == len({r["id"] for r in rows}) == 6330, "run count and unique IDs")
    check(meta["overall"] == stats(rows), "overall stats")
    check(by_model(rows) == load_csv(base / "by_model.csv"), "model totals and scores")
    groups = defaultdict(list)
    tasks = defaultdict(set)
    for row in rows:
        groups[row["shard"]].append(row)
        tasks[row["domain"], row["task_index"]].add(row["task_id"])
    check(
        all(re.fullmatch(r"(gym|wtm)-[0-9]{2}\.jsonl\.gz", n) for n in groups),
        "shard names",
    )
    check(set(groups) == {k for k in actual if k.endswith(".jsonl.gz")}, "shard list")
    check(all(len(names) == 1 for names in tasks.values()), "task mapping")
    for d, n in DOMAINS.items():
        subset = [r for r in rows if r["domain"] == d]
        check(len(subset) == n * 10 and len({r["task_index"] for r in subset}) == n, d)
        check(stats(subset) == meta["domains"][d] and stats(subset)["tasks"] == n, d)
    for file, group in sorted(groups.items()):
        with gzip.open(base / file, "rb") as f:
            for i, row in enumerate(group, 1):
                line = f.readline()
                k = row["id"]
                check(
                    int(row["line"]) == i
                    and line.endswith(b"\n")
                    and digest(line[:-1]) == row["sha256"],
                    k,
                )
                fields = verify_trace(json.loads(line))
                check(all(str(value) == row[key] for key, value in fields.items()), k)
                verify_score(row)
            check(f.read(1) == b"", file)
    print(
        "Verified",
        len(rows),
        "runs across",
        len(tasks),
        "tasks and",
        meta["overall"]["tool_pairs"],
        "tool pairs",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "show"))
    parser.add_argument("job", nargs="?")
    parser.add_argument("--turn", type=int, help="One-based assistant turn")
    args = parser.parse_args()
    if args.action == "verify":
        verify()
        return
    row = next((v for v in load_csv(BASE / "index.csv") if v["id"] == args.job), None)
    if not row:
        parser.error("Use a job ID from index.csv")
    check(
        re.fullmatch(r"(gym|wtm)-[0-9]{2}\.jsonl\.gz", row["shard"]) is not None,
        "shard name",
    )
    with gzip.open(BASE / row["shard"], "rb") as f:
        line = next(v for n, v in enumerate(f, 1) if n == int(row["line"]))
    check(digest(line[:-1]) == row["sha256"], "record checksum")
    tr = json.loads(line)
    check(verify_trace(tr)["id"] == args.job, "job ID")
    if args.turn is not None:
        if not 1 <= args.turn <= len(tr["calls"]):
            parser.error("Turn out of range")
        start = next(
            i for i, s in enumerate(tr["steps"]) if s["role"] == "assistant"
        ) + 2 * (args.turn - 1)
        tr = {
            "job": tr["job"],
            "call": tr["calls"][args.turn - 1],
            "events": tr["steps"][start : start + 2],
        }
    print(json.dumps(tr, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

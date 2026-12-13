# SPDX-License-Identifier: Apache-2.0

"""Check the published run ledger and recompute the paired comparisons offline."""

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
COUNTS = {"tau": 165, "coding": 500, "web": 812}
FOCAL = "q35_35b"


def check(ok: bool, label: str) -> None:
    if not ok:
        raise ValueError(f"Check failed for {label}")


def read_rows(name: str) -> list[dict[str, str]]:
    with (RESULTS / name).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def load(name: str) -> dict:
    return json.loads((ROOT / name).read_bytes())


def digest(obj: object) -> str:
    b = json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf8")
    return hashlib.sha256(b).hexdigest()


def indexed(name: str, key: str) -> dict[str, dict[str, str]]:
    rows = read_rows(name)
    table = {r[key]: r for r in rows}
    check(len(rows) == len(table), f"unique {key} in {name}")
    return table


def integrity() -> None:
    lines = (RESULTS / "SHA256SUMS").read_text(encoding="utf8").splitlines()
    expected = {line[66:]: line[:64] for line in lines}
    actual = {
        f.relative_to(RESULTS).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
        for f in RESULTS.rglob("*")
        if f.is_file() and f != RESULTS / "SHA256SUMS" and not f.name.startswith(".")
    }
    check(len(expected) == len(lines) and expected == actual, "result checksums")


def original_study(domain: str, plan: dict) -> str:
    names = ["protocol.py", "client.py", "collector.py", "__main__.py", f"{domain}.py"]
    hashes = {
        name: hashlib.sha256(
            (ROOT / "trajectory_pipeline" / name).read_bytes()
        ).hexdigest()
        for name in names
    }
    manifest = load("manifests/checksums.json")[domain]["tasks_sha256"]
    return digest(dict(domain=domain, plan=plan, code=hashes, manifest=manifest))


def verify_jobs(cases: dict) -> set[str]:
    original = load("trajectory_pipeline/experiment.json")
    local = load("experiment.local.json")
    studies = {d: original_study(d, original) for d in COUNTS}
    del original["models"]["gemini"]
    check(original == local, "local projection")
    models = local["models"]
    support = {a for a, spec in models.items() if spec["role"] == "support"}
    check(len(support) == 5 and set(models) - support == {"q38_27b"}, "model roles")
    jobs = indexed("detail/local_jobs.csv", "id")
    check(Counter(r["domain"] for r in cases.values()) == COUNTS, "benchmark sizes")
    positions = set()
    for task, row in cases.items():
        d, i = row["domain"], int(row["index"])
        check(0 <= i < COUNTS[d] and (d, i) not in positions, task)
        positions.add((d, i))
        check(row["records"] == "10" and row["all_ten"] == "1", task)
        for alias, spec in models.items():
            for repeat in range(1, spec.get("repeats", 1) + 1):
                key = f"{d}-{i:04d}-{alias}-{repeat}"
                seed = int(digest([local["seed"], task, repeat])[:8], 16) % (2**31)
                expected = dict(
                    id=key,
                    study=studies[d],
                    task_id=task,
                    alias=alias,
                    model=spec["model"],
                    role=spec["role"],
                    repeat=str(repeat),
                    seed=str(seed),
                )
                check(jobs.pop(key, None) == expected, key)
    check(not jobs, "unexpected runs")
    meta = load("results/comparison/source.json")
    check(
        meta["verified"] == 10 * len(cases)
        and meta["api_requests"] == 0
        and meta["local_only"],
        "scope",
    )
    print(
        f'{len(cases):,} tasks, {meta["verified"]:,} local runs, 0 external model requests'
    )
    return support


def verify_exports(cases: dict) -> set[str]:
    summaries = indexed("comparison/summary.csv", "domain")
    check(set(summaries) == set(COUNTS) | {"all"}, "domains")
    paired = set()
    for domain, row in summaries.items():
        group = [r for r in cases.values() if domain == "all" or r["domain"] == domain]
        multi = {r["task_id"] for r in group if r["multi"] == "exported"}
        repeats = {r["task_id"] for r in group if r["repeats"] == "exported"}
        both = multi & repeats
        expected = dict(
            tasks=len(group),
            all_ten=len(group),
            multi=len(multi),
            repeats=len(repeats),
            both=len(both),
            multi_only=len(multi - repeats),
            repeats_only=len(repeats - multi),
            neither=len(group) - len(multi | repeats),
            difference_pp=round(100 * (len(multi) - len(repeats)) / len(group), 4),
        )
        for arm in ("multi", "repeats"):
            tally = Counter(r[arm] for r in group)
            for flag in (
                "missing",
                "context_limit",
                "no_valid_action",
                "duplicate",
                "oversized",
                "exported",
            ):
                expected[f"{arm}_overall_{flag}"] = tally[flag]
            check(
                sum(expected[f"{arm}_overall_{flag}"] for flag in tally) == len(group),
                arm,
            )
        check(
            row == dict(domain=domain, **{k: str(v) for k, v in expected.items()}),
            domain,
        )
        check(
            all(r["paired_export"] == str(int(r["task_id"] in both)) for r in group),
            "paired flag",
        )
        paired.update(both)
        print(
            f"{domain:7} exportable tasks out of {len(group):4}: multi {len(multi):4}, repeats {len(repeats):4}, both {len(both):4}"
        )
    matched = indexed("comparison/matched.csv", "task_id")
    check(set(matched) == paired, "paired export index")
    for task, r in matched.items():
        case = cases[task]
        check(
            r["query_job_id"] == f'{case["domain"]}-{int(case["index"]):04d}-q38_27b-1',
            task,
        )
    return paired


def exact(a: int, b: int) -> float:
    n = a + b
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(a, b) + 1)) / 2**n)


def difference_interval(a: int, b: int, n: int) -> tuple[float, float]:
    """Exact quantiles of the empirical paired bootstrap, in percentage points."""
    c = n - a - b
    assert min(a, b, c) >= 0 and n
    mass = Counter()
    for x in range(n + 1):
        t = math.comb(n, x) * a**x
        if not t:
            continue
        for y in range(n - x + 1):
            mass[x - y] += t * math.comb(n - x, y) * b**y * c ** (n - x - y)
    den = n**n
    assert sum(mass.values()) == den

    def quantile(p):
        total = 0
        for v in sorted(mass):
            total += mass[v]
            if total * 40 >= den * p:
                return round(100 * v / n, 4)

    return quantile(1), quantile(39)


def inspect_rows(
    rows: list[dict],
    references: list[dict],
    cases: list[dict],
    expected: set[tuple[str, int]],
) -> list[dict]:
    cells = defaultdict(dict)
    ref = {r["task"]: int(r["reference_tool_errors"]) for r in references}
    assert len(ref) == 165 and sum(bool(v) for v in ref.values()) == 19
    for r in rows:
        obs = cells[r["task"]]
        k = (r["alias"], int(r["repeat"]))
        assert (
            k in expected
            and k not in obs
            and int(r["reference_errors"]) == ref[r["task"]]
        )
        passed = (
            r["status"] == "finished"
            and r["db_match"] == "True"
            and r["reply_match"] == "True"
        )
        assert r["checks_passed"] == str(passed)
        obs[k] = int(passed), int(r["turns"]), int(r["transfer"] == "True")
    assert {r["task"] for r in cases} == {
        t for t, g in cells.items() if set(g) == expected
    }
    output = []
    for row in cases:
        task = row["task"]
        g = cells[task]
        assert ref[task] == int(row["reference_errors"])
        base = g[(FOCAL, 1)][0]
        assert int(row["shared_first"]) == base
        calculated = dict(task=task, flagged=int(ref[task] > 0), base=base)
        for field, trial in (
            ("multi", [g[k] for k in g if k[1] == 1]),
            ("repeat", [g[k] for k in g if k[0] == FOCAL]),
        ):
            assert len(trial) == 5
            hits, turns, transfers = map(sum, zip(*trial))
            for metric, value in (
                ("hits", hits),
                ("any", int(hits > 0)),
                ("turns", turns),
            ):
                key = field + "_" + metric
                assert value == int(row[key])
                calculated[key] = value
            calculated[field + "_transfers"] = transfers
        output.append(calculated)
    assert len(output) == len({x["task"] for x in output})
    return output


def analyze(key: str, group: list[dict]) -> dict:
    n = len(group)
    assert n
    tally = Counter((x["multi_any"], x["repeat_any"]) for x in group)
    both, a, b, neither = (tally[k] for k in [(1, 1), (1, 0), (0, 1), (0, 0)])
    assert n == a + b + both + neither
    lo, hi = difference_interval(a, b, n)
    total = {k: sum(r[k] for r in group) for k in group[0] if k != "task"}
    assert (
        total["base"] <= both
        and total["multi_any"] == both + a
        and total["repeat_any"] == both + b
    )
    return dict(
        subset=key,
        cases=n,
        **total,
        both=both,
        multi_only=a,
        repeat_only=b,
        neither=neither,
        difference_pp=round(100 * (a - b) / n, 4),
        bootstrap_low_pp=lo,
        bootstrap_high_pp=hi,
        exact_two_sided=round(exact(a, b), 7),
    )


def compare_tau(cases: dict, paired: set[str], support: set[str]) -> None:
    references = list(indexed("detail/reference_review.csv", "task").values())
    rows = read_rows("detail/support.csv")
    pairs = list(indexed("detail/tau-paired-cases.csv", "task").values())
    tasks = {t for t, r in cases.items() if r["domain"] == "tau"}
    check(
        {r["task"] for r in pairs} == {r["task"] for r in references} == tasks,
        "tau tasks",
    )
    check(len(rows) == len(tasks) * 9, "tau support count")
    expected = {(a, 1) for a in support} | {(FOCAL, i) for i in range(2, 6)}
    sample = inspect_rows(rows, references, pairs, expected)
    groups = {
        "all": sample,
        "clean": [x for x in sample if not x["flagged"]],
        "airline": [x for x in sample if x["task"].startswith("tau-airline-")],
        "retail": [x for x in sample if x["task"].startswith("tau-retail-")],
        "exports": [x for x in sample if x["task"] in paired],
    }
    reported = indexed("detail/tau-comparison.csv", "subset")
    check(reported.keys() == groups.keys(), "tau subsets")
    for key, group in groups.items():
        stats = analyze(key, group)
        check({k: str(v) for k, v in stats.items()} == reported[key], f"tau {key}")
        print(
            f'tau {key:7} any pass in {len(group):3} tasks: multi {stats["multi_any"]:3}, repeats {stats["repeat_any"]:3}, p={stats["exact_two_sided"]:.5f}'
        )


def main() -> None:
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    integrity()
    cases = indexed("comparison/cases.csv", "task_id")
    support = verify_jobs(cases)
    paired = verify_exports(cases)
    compare_tau(cases, paired, support)


if __name__ == "__main__":
    main()

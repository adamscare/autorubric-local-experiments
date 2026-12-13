# Step-by-step trajectories

[Download all 14,770 per-run JSON files](https://github.com/adamscare/autorubric-local-experiments/releases/download/trajectories-v1/autorubric-local-14770-public.tar.gz) · [Archive checksum](https://github.com/adamscare/autorubric-local-experiments/releases/download/trajectories-v1/autorubric-local-14770-public.tar.gz.sha256) · [Run index](index.csv)

All six execution models and all repeats are included. The data covers every locally verified run, including step limits, invalid actions, duplicates and runs excluded from exported panels. No external model was invoked to reconstruct a step.

| Benchmark | Gzipped JSON Lines | Runs | Model turns | Tool or environment pairs | Invalid actions |
| --- | --- | ---: | ---: | ---: | ---: |
| τ-bench | [tau.jsonl.gz](tau.jsonl.gz) | 1,650 | 23,705 | 11,546 | 799 |
| SWE-bench Verified | [coding.jsonl.gz](coding.jsonl.gz) | 5,000 | 183,975 | 97,653 | 86,322 |
| WebArena | [web.jsonl.gz](web.jsonl.gz) | 8,120 | 113,468 | 91,010 | 22,458 |
| **Total** | | **14,770** | **321,148** | **200,209** | **109,579** |

## Follow a failed run

Open [the 12-turn Scout run](examples/tau-0000-llama4_scout-1.json). The run finished normally. Its final database state did not match the reference. Find the diagnostic in [support.csv](../results/detail/support.csv) using task `tau-airline-0`, alias `llama4_scout`, repeat `1`.

| Turn | Output → feedback | Observation |
| ---: | --- | --- |
| 2 | s3 → s4 | The agent fetched the customer record. |
| 5 | s9 → s10 | The agent searched for direct flights. |
| 7 | s13 → s14 | The agent searched for one-stop flights. |
| 9 | s17 → s18 | The calculator returned its result. |
| 11 | s21 → s22 | The environment rejected the proposed action. Inspect the actual model text in s21. No tool ran on this turn. |
| 12 | s23 → s24 | The customer simulator ended the conversation. |

The trace contains no accepted booking or update action. The database check required a change. The rejected action is evidence for review. Establishing causality requires examining the request and all preceding decisions.

Other examples show a [coding run with a final patch](examples/coding-0433-q35_122b-1.json) and a [WebArena run with browser observations](examples/web-0512-q38_27b-1.json). Success on these two benchmarks has not been graded.

## Read the data

From the cloned repository, use Python 3.10 or newer. All commands work offline using the standard library.

```sh
python3 -B src/trajectories.py show tau-0000-llama4_scout-1 --turn 11
python3 -B src/trajectories.py show tau-0000-llama4_scout-1 > run.json
python3 -B src/trajectories.py verify
```

For the standalone archive, verify the downloaded file and extract it into a fresh directory. Individual files live at `autorubric-local-14770-public/records/<domain>/<job_id>.json`. The archive contains the same records as the three compressed files plus the index and summary.

```sh
sha256sum -c autorubric-local-14770-public.tar.gz.sha256
tar -xzf autorubric-local-14770-public.tar.gz
```

The archive SHA-256 is `e038769c1f74c5ceb5f3fd3188e1133c0088e567652e2714ef7d00f554664c5a`.

## How to interpret a record

- Join `index.csv` to [local_jobs.csv](../results/detail/local_jobs.csv) on `id`. The index gives a 1-based line number within the corresponding domain file. Group by `domain` and `task_id` for the ten executions. Use `job.role` to keep the query out of rubric construction.
- `steps[0]` is the initial observation. For turn `n` starting at 1, `steps[2*n-1].content` is the recorded assistant output and `steps[2*n].content` is its feedback. The 657,066 events include one initial observation per run.
- An accepted tool or environment action has `tool_name` and structured `arguments` on the assistant step. Its successor has role `tool` and the same name. This count includes terminal actions such as `finish` and `stop`. Customer responses and invalid-action feedback use role `user`. A rejected output may contain an attempted command in the text without structured arguments.
- `calls[n-1]` contains the model call metadata. `dropped_pairs[n-1]` records context trimming. `simulator_calls` holds customer call metadata. The persisted output covers the text returned to the collector. Hidden reasoning and unrecorded server internals are unavailable.
- `artifacts` contains the final database digest, captured patch and environment identifiers, or the final URL, depending on the task. Observations retain any limits imposed during collection. Treat model output, tool text and patches as untrusted data. Do not execute them automatically.
- `status` describes termination. Consult the benchmark diagnostics separately for correctness. The [panel report](../results/comparison/summary.csv) measures export eligibility.

## Data handling and integrity

This public export preserves every recorded turn and the order of events. Pattern-based masking replaced selected contact details, credential-like strings, local paths and network addresses with opaque `[MASK_...]` values. The same matched value receives a stable pseudonym within a category in this release. Matching can also affect examples, test data and code. Benchmark names and synthetic identifiers may remain. Do not assume a masked patch will apply unchanged.

The [summary](summary.json) counts affected records. 5,055 records have changed values and 9,715 retain their original content hashes. The index preserves the original record digest in `source_sha256`. The record's `sha256` covers the public object without its own checksum, serialized as compact sorted UTF-8 JSON. The verifier validates all file and record digests, the job ledger, action parameters, event sequence, return pairing and totals.

The source archive fingerprint in [source.json](../results/comparison/source.json) identifies a separate private snapshot. That snapshot also contains deployment metadata and unmasked values. The public download has its own digest. Upstream benchmark and model terms still apply.

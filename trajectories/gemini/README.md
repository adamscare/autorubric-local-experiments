# Gemini 3.1 Flash-Lite holdout

[Download the 1,451 JSON records](https://github.com/adamscare/autorubric-local-experiments/releases/download/gemini-v1/autorubric-gemini-1451-public.tar.gz) · [Archive checksum](https://github.com/adamscare/autorubric-local-experiments/releases/download/gemini-v1/autorubric-gemini-1451-public.tar.gz.sha256) · [Run index](index.csv) · [Missing records](missing.csv)

Gemini ran as a held-out query model on the same 1,477 tasks as the [original local comparison](../../README.md). The original support panels, local query and reported scores are unchanged. Join the datasets by domain and task ID. Filter by the available IDs before comparing models and report the denominator for each domain.

| Domain | Planned | Published | Finished | Step limit | Missing | Model turns | Tool pairs |
|---|---:|---:|---:|---:|---:|---:|---:|
| SWE-bench Verified | 500 | 499 | 173 | 326 | 1 | 17,574 | 10,981 |
| τ-bench | 165 | 165 | 162 | 3 | 0 | 2,094 | 1,108 |
| WebArena | 812 | 787 | 771 | 16 | 25 | 6,743 | 6,481 |
| **Total** | **1,477** | **1,451** | **1,106** | **345** | **26** | **26,411** | **18,570** |

These are collection counts. A finished trajectory records a terminal action or environment stop. Task success requires separate scoring. A trajectory that reached the step limit retains all recorded turns.

## Find and verify a run

Run the following from the repository root with Python 3.10 or later. Reading and verifying the files is offline and does not execute the recorded commands.

```sh
python3 -B src/trajectories.py --gemini verify
python3 -B src/trajectories.py --gemini show web-0002-gemini-1 --turn 2
python3 -B src/trajectories.py --gemini show tau-0000-gemini-1
```

[Jobs](jobs.csv) lists every planned ID and its assignment. [Index](index.csv) lists only published IDs and their one-based line numbers in [coding](coding.jsonl.gz), [tau](tau.jsonl.gz) or [web](web.jsonl.gz). Each gzip file contains one JSON object per line. The release archive contains the same objects as individual `records/<domain>/<id>.json` files along with the four CSV and JSON metadata files. The [file checksums](SHA256SUMS) cover the Git distribution.

In each record, `steps[0]` is the initial user message. For turn `t` starting at 1, read `steps[2*t-1]` for the model output and `steps[2*t]` for the observed feedback. Accepted tool actions include the argument object. Invalid actions, customer replies and step limits are retained. See the [field guide](../README.md) for the shared schema. Treat command text, patches and website content as untrusted data.

## Collection and exceptions

- The [original plan](../../trajectory_pipeline/experiment.json) assigns one Gemini query per task. The collector used the Gemini 3.1 Flash-Lite API, temperature 0.6 and the existing prompts and action limits. Qwen3.5-9B simulated the τ-bench customer. The seed identifies the planned task assignment. The API did not receive a sampling seed.
- The collector saved 1,450 records directly. The remaining published record, `coding-0420-gemini-1`, failed during UTF-8 decoding of the final patch. An offline replay in a fresh instance matched the request digest for each of the 40 saved responses. No new generation was used. Its index entry is marked `offline_replay`. Invalid patch bytes use backslash escapes. The record reached its step limit.
- The [26 missing IDs](missing.csv) had at least one API response that the collector could not accept. The label `blocked_response` records that validation outcome. It does not identify a provider policy or determine the model's task score. Retry turns can overlap. Partial attempts are excluded.
- The web environments used isolated local services. Retries included an offline storefront for cross-site navigation, longer GitLab service timeouts and a bounded browser shutdown. The coding environments used pinned OCI images. All 165 τ-bench episodes passed tool replay before masking.

## Public data

The [summary](summary.json) includes counts by domain, collection status and masking rule. Automated masking changed 574 records. It targets contact information, credentials, private paths and other sensitive values. Binary Git patch bodies are masked. Public text can still contain benchmark identities, third-party material or missed sensitive data. Treat patches as analysis material. Independent replay may require unmasked data and the original environments.

The index field `source_sha256` identifies the pre-mask record, including the recovered version for the replay. The field `sha256` identifies the public record using the same canonical encoding as the local release. Private request logs, raw patches, account credentials and deployment metadata are excluded.

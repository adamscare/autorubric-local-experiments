# Gemini 3.1 Flash-Lite holdout

[Download the 1,477 JSON records](https://github.com/adamscare/autorubric-local-experiments/releases/download/gemini-v2/autorubric-gemini-1477-public.tar.gz) · [Archive checksum](https://github.com/adamscare/autorubric-local-experiments/releases/download/gemini-v2/autorubric-gemini-1477-public.tar.gz.sha256) · [Run index](index.csv) · [Rerun IDs](summary.json)

Gemini ran as a held-out query model on the same 1,477 tasks as the [original local comparison](../../README.md). The original support panels, local query and reported scores are unchanged. Join the datasets by domain and task ID. All 1,477 planned IDs now have a record.

| Domain | Planned | Published | Finished | Step limit | Missing | Model turns | Tool pairs |
|---|---:|---:|---:|---:|---:|---:|---:|
| SWE-bench Verified | 500 | 500 | 174 | 326 | 0 | 17,603 | 11,010 |
| τ-bench | 165 | 165 | 162 | 3 | 0 | 2,094 | 1,108 |
| WebArena | 812 | 812 | 796 | 16 | 0 | 7,004 | 6,740 |
| **Total** | **1,477** | **1,477** | **1,132** | **345** | **0** | **26,701** | **18,858** |

These are collection counts. A finished trajectory records a terminal action or environment stop. Task success requires separate scoring. A trajectory that reached the step limit retains all recorded turns.

## Find and verify a run

Run the following from the repository root with Python 3.10 or later. Reading and verifying the files is offline and does not execute the recorded commands.

```sh
python3 -B src/trajectories.py --gemini verify
python3 -B src/trajectories.py --gemini show coding-0423-gemini-1 --turn 2
python3 -B src/trajectories.py --gemini show tau-0000-gemini-1
```

[Jobs](jobs.csv) lists every planned ID and its assignment. [Index](index.csv) lists only published IDs and their one-based line numbers in [coding](coding.jsonl.gz), [tau](tau.jsonl.gz) or [web](web.jsonl.gz). Each gzip file contains one JSON object per line. The release archive contains the same objects as individual `records/<domain>/<id>.json` files along with the four CSV and JSON metadata files. The [file checksums](SHA256SUMS) cover the Git distribution.

In each record, `steps[0]` is the initial user message. For turn `t` starting at 1, read `steps[2*t-1]` for the model output and `steps[2*t]` for the observed feedback. Accepted tool actions include the argument object. Invalid actions, customer replies and step limits are retained. See the [field guide](../README.md) for the shared schema. Treat command text, patches and website content as untrusted data.

## Collection and exceptions

- The [original plan](../../trajectory_pipeline/experiment.json) assigns one Gemini query per task. The collector used the Gemini 3.1 Flash-Lite API, temperature 0.6 and the existing prompts and action limits. Qwen3.5-9B simulated the τ-bench customer. The seed identifies the planned task assignment. The API did not receive a sampling seed.
- The collector saved 1,476 records directly, including the 26 reruns. The remaining published record, `coding-0420-gemini-1`, failed during UTF-8 decoding of the final patch. An offline replay in a fresh instance matched the request digest for each of the 40 saved responses. No new generation was used. Its index entry is marked `offline_replay`. Invalid patch bytes use backslash escapes. The record reached its step limit.
- The [26 IDs missing from v1](https://github.com/adamscare/autorubric-local-experiments/blob/gemini-v1/trajectories/gemini/missing.csv) were rerun under the original model and prompt settings. Exact request matches reused saved responses where available. After repeated malformed calls, `web-0447-gemini-1` was sampled from the first turn in a fresh environment with the same settings. Malformed function calls with no usable text could be retried with the same input. The accepted trajectories retain the model responses used in the environment. Failed requests are excluded from the model-turn counts.
- [Summary](summary.json) lists the 26 additions under `recovered_from_v1`. [Missing IDs](missing.csv) now contains only its header. The first 1,451 public JSON records retain their v1 bytes and line numbers. New lines were appended to each affected domain. Equivalent sensitive values can have different masking markers between releases.
- The web environments used isolated local services. Retries included an offline storefront for cross-site navigation, longer GitLab service timeouts and a bounded browser shutdown. The coding environments used pinned OCI images. All 165 τ-bench episodes passed tool replay before masking.

## Public data

The [summary](summary.json) includes counts by domain, collection status and masking rule. Automated masking changed 583 records. It targets contact information, credentials, private paths and other sensitive values. Binary Git patch bodies are masked. Public text can still contain benchmark identities, third-party material or missed sensitive data. Treat patches as analysis material. Independent replay may require unmasked data and the original environments.

The index field `source_sha256` identifies the pre-mask record, including the recovered version for the replay. The field `sha256` identifies the public record using the same canonical encoding as the local release. Private request logs, raw patches, account credentials and deployment metadata are excluded.

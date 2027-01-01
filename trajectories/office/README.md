# AutoRubric Office

[Download the masked archive](https://github.com/adamscare/autorubric-local-experiments/releases/download/office-v1/autorubric-office-6330-public.tar.gz) · [Run index](index.csv) · [Model results](by_model.csv) · [Task checks](task_checks.csv) · [Coverage](summary.json) · [Checksums](SHA256SUMS)

This independent Office study covers all 6,330 planned main runs. It excludes the 200 pilot episodes and interrupted attempts. Each of the 633 tasks has ten distinct job IDs, with nine support runs and one held-out query.

| Benchmark | Tasks | Runs | Model turns | Tool pairs | Invalid actions |
| --- | ---: | ---: | ---: | ---: | ---: |
| Toolathlon-GYM | 493 | 4,930 | 282,602 | 123,704 | 157,215 |
| WTM-Bench Level 5 | 140 | 1,400 | 11,791 | 6,753 | 4,509 |
| **Total** | **633** | **6,330** | **294,393** | **130,457** | **161,724** |

## Read a trajectory offline

Use Python 3.10 or newer from the repository root or the extracted archive root.

~~~sh
python3 -B src/office.py verify
python3 -B src/office.py show gym-0001-q35_122b-1 --turn 1
~~~

The reader only parses files. Treat text and code in the trajectories as untrusted benchmark data. The verifier checks file and row hashes, task coverage, model identities, all repeat numbers, seeds, step ordering, tool pairing, score fields and aggregates. It does not rerun any agent or grader.

Find a job in `index.csv`. Open the indicated gzip shard and read its one-based `line`. Each line is an independent UTF-8 JSON object. The index hash covers the line without its final newline.

- `job` includes the task ID, domain, model, role, repeat and seed. Task indices refer to the source inventory and have gaps where pilot tasks were removed.
- `calls` gives per-turn seed, finish reason, prompt and completion token counts, elapsed seconds and the number of history pairs dropped. `steps` starts with the user request, then alternates assistant actions with the model-visible tool observations or invalid-action feedback. A final answer can end without a response.
- `normalized` identifies an assistant tool call re-encoded from its masked structured arguments. `characters` records the source length before masking. Tool observations retain the collector's original visibility limits. Full private observations, raw workbooks, evaluator logs, database contents, machine configuration and credentials are excluded.
- `finished` records a final answer, `claimed` records an explicit completion signal, and `step_limit` means the run reached the turn cap. None of these states alone establishes task success.

## Comparing runs on the same task

Join [task_checks.csv](task_checks.csv) to the index on `domain` and `task_id`. The source audit found one prompt digest per task. Initial state digests differed across the ten runs for 187 of 493 GYM tasks. The digest covers the initial files and database state. Variations can include background data. For comparisons requiring identical recorded starting states, filter to `initial_state_variants == 1`. This retains 306 GYM tasks and all 140 Excel tasks. The model table uses all eligible grades regardless of this flag.

The audit also found two GYM tasks with a repeated visible execution, 797 runs with every action rejected and one run with an ignored artifact. These runs are retained. The distinct trace counts compare the source step sequences before masking, excluding step IDs. The release contains the audit counts. Source digests and private evidence stay outside the release.

## Scores and caveats

The index keeps scores separate from the model-visible trace. For rubric generation, select runs and freeze splits before reading scores. A blank score means it was unavailable or inapplicable.

| Grade source | Runs | Interpretation |
| --- | ---: | --- |
| original | 6,254 | Scored during the original run |
| exact_database | 37 | Re-evaluated against the original output files and a restored database with matching final table digest |
| exact_workbook | 6 | Re-evaluated on the unchanged workbook |
| reconstructed_reference | 16 | Saved outputs and changes were replayed, but randomly initialized background data differed. Reference only |
| unscorable | 17 | The artifact could not be scored reliably. No zero was assigned |

Model aggregates use 6,297 runs with original or matched-state grades. They exclude both reference-only and unscorable rows. Re-evaluation included compatibility fixes for database and offline page routing, argument handling, evaluator queries and data types. None of the completed outputs was resampled to change a score.

**Office GYM.** `script_pass` reflects the evaluator exit status. `official_pass` is present only when the model signaled completion and grading succeeded. Compare `official_passes` with `official_evaluations` when studying those claims. The two counts are conditional on the agent signaling completion. They do not estimate the unconditional success rate. Upstream evaluator checks can be incomplete.

**Excel.** `workbook_score` is the values-only grader's continuous reward. `score_with_steps` includes tool-step adjustments. The model table reports the mean of eligible workbook scores. No binary threshold was inferred.

## Experiment design

The five-model panel uses the first run of each support model. The repeated panel uses Qwen3.5-35B-A3B five times. The first run is shared. The held-out model is Qwen3.8-27B. The four other support models are Qwen3.5-122B-A10B, Qwen3.8-Flash-Next, Qwen4-35B-A3B and Llama-4-Scout-17B-16E-Instruct. The table pools all five repetitions for the repeated model.

The collector used local models with temperature 0.6, deterministic request seeds and a 200,000-character history budget. GYM allowed 100 turns and 4,096 generated tokens per turn. Excel allowed 10 turns and 8,192 tokens. Recovery replicas raised server capacity from 65,536 to 229,376 tokens. Some runs required an isolated writable setup, an inbox lookup or handling for rejected tool arguments. These changes and concurrent inference can affect comparisons.

The release masks detected contact details, private paths, credential patterns, long identifiers and binary content. Automated masking can miss sensitive information or obscure legitimate data. The file hashes apply to this derivative. Dataset and model terms remain with the respective providers. See [Toolathlon-GYM](https://github.com/eigent-ai/toolathlon_gym) and [WTM-Bench](https://github.com/microsoft/WTM-Bench).

# AutoRubric local experiments

A paired comparison of five different support models with five runs of one model across 1,477 tasks. This repository includes the collector, prompts, local experiment plan, run ledger, step-by-step trajectories, reports and offline analysis. The six local execution models produced **14,770 verified trajectories**. External model requests were disabled for this local comparison.

## Office experiments

**[Download all 6,330 masked Office trajectories](https://github.com/adamscare/autorubric-local-experiments/releases/download/office-v1/autorubric-office-6330-public.tar.gz)** · [Guide](trajectories/office/README.md) · [Job index](trajectories/office/index.csv) · [Scores by model](trajectories/office/by_model.csv) · [Task checks](trajectories/office/task_checks.csv)

The separate Office main study covers 493 Toolathlon-GYM and 140 WTM-Bench tasks. The release contains 294,393 model turns and 130,457 tool calls with their visible responses. The score table includes 6,297 original or matched-state grades. It excludes 16 reference-only replays and 17 unscorable outputs. The initial state varied across runs for 187 GYM tasks. For matched starting states, use the task checks to select 306 GYM and 140 Excel tasks.

~~~sh
python3 -B src/office.py verify
python3 -B src/office.py show gym-0001-q35_122b-1 --turn 1
~~~

## Gemini 3.1 Flash-Lite holdout

**[Download 1,477 masked Gemini trajectories](https://github.com/adamscare/autorubric-local-experiments/releases/download/gemini-v2/autorubric-gemini-1477-public.tar.gz)** · [Data guide](trajectories/gemini/README.md) · [Run index](trajectories/gemini/index.csv) · [26 rerun IDs](trajectories/gemini/summary.json)

A separate API run covered the same 1,477 tasks. The release includes 500 SWE-bench Verified, 165 τ-bench and 812 WebArena trajectories, with 26,701 model turns and 18,858 tool pairs. This update adds the 26 missing runs and preserves all 1,451 earlier records, including one recovered by offline replay. The original local comparisons below are unchanged.

```sh
python3 -B src/trajectories.py --gemini verify
python3 -B src/trajectories.py --gemini show web-0002-gemini-1 --turn 2
```

## Download the local trajectories

**[All 14,770 execution JSONs, 92 MiB](https://github.com/adamscare/autorubric-local-experiments/releases/download/trajectories-v1/autorubric-local-14770-public.tar.gz)** · [Browse an actual failure](trajectories/examples/tau-0000-llama4_scout-1.json) · [Data guide and download checksums](trajectories/README.md)

The [run index](trajectories/index.csv) covers 321,148 model turns and 200,209 paired tool or environment actions. Each record includes the assistant text, accepted action arguments and corresponding observations, including feedback on rejected actions. The three domain files are also included in a normal Git clone. Sensitive values are masked where detected.

```sh
python3 -B src/trajectories.py show tau-0000-llama4_scout-1 --turn 11
python3 -B src/trajectories.py verify
```

[Task-level results](results/comparison/cases.csv) · [Model coverage](results/detail/local_models.csv) · [τ-bench comparison](results/detail/tau-comparison.csv) · [Collection guide in Chinese](trajectory_pipeline/README.md)

## Verify the results

Run these commands from the repository root on Linux with Python 3.10 or 3.11. The offline verification uses the standard library and requires no weights, task manifests, model endpoints or API keys.

```sh
python3 -B src/verify.py
python3 -B -m unittest discover -s trajectory_pipeline -t .
```

The verifier checks the file digests, original study IDs, model assignments, seeds and task counts. It recomputes export totals from the task table and paired τ-bench statistics from the support checks. Tests that require a benchmark checkout or Docker skip automatically when those resources are absent. Open [results/index.html](results/index.html) locally after cloning for the Chinese report. The HTML files and their fonts work offline.

## How often could we export a complete comparison?

| Benchmark | Tasks | Local runs | Five models | Five repeats | Both panels |
| --- | ---: | ---: | ---: | ---: | ---: |
| τ-bench | 165 | 1,650 | 164 | 165 | 164 |
| SWE-bench Verified | 500 | 5,000 | 341 | 182 | 164 |
| WebArena | 812 | 8,120 | 802 | 775 | 766 |
| **Total** | **1,477** | **14,770** | **1,307** | **1,122** | **1,094** |

Export eligibility measures whether the collector can assemble five usable support trajectories and one held-out trajectory for a task. The [summary](results/comparison/summary.csv) separates duplicate trajectories and runs with no valid action. A completed run can still hit its step limit or fail a task. SWE-bench repair correctness and WebArena task success remain ungraded.

### τ-bench diagnostic

A support run passes this diagnostic if it finishes normally, matches the reference database state and passes the required reply check. With five attempts, at least one run passed for 126 of 165 tasks using five models and 115 of 165 using five repeats. The paired difference was +6.67 percentage points, with 18 tasks favoring the first panel and 7 favoring the second (two-sided exact McNemar p = 0.0433). Per-attempt counts were 359/825 and 379/825 respectively.

Reference tool execution raised errors on 19 tasks. Excluding them gave 112/146 and 103/146 (p = 0.0931). This sensitivity matters when interpreting the result. See the [reference flags](results/detail/reference_review.csv) and [support checks](results/detail/support.csv). The held-out model does not contribute to this diagnostic.

## Run design

| Alias | Model | Role | Runs per task |
| --- | --- | --- | ---: |
| q35_35b | Qwen3.5-35B-A3B | Support and repeated control | 5 |
| q35_122b | Qwen3.5-122B-A10B | Support | 1 |
| q38_flash_next | Qwen3.8-Flash-Next | Support | 1 |
| q4_35b | Qwen4-35B-A3B | Support | 1 |
| llama4_scout | Llama-4-Scout-17B-16E-Instruct | Support | 1 |
| q38_27b | Qwen3.8-27B | Held-out query | 1 |

The two panels share the first Qwen3.5-35B-A3B attempt and the held-out query. Each task therefore needs nine distinct support runs and one query. Qwen3.5-9B simulates the customer for τ-bench. Gemini 3.1 Flash-Lite and Qwen4-Max were [deferred in the local run](results/detail/deferred.json). The later [Gemini holdout](trajectories/gemini/README.md) has a separate index.

## Collect new trajectories

1. Prepare the [manifests](manifests/README.md) and the environments for [τ-bench](trajectory_pipeline/tau.md), [SWE-bench Verified](trajectory_pipeline/coding.md) and [WebArena](trajectory_pipeline/web.md). Use only isolated benchmark sites and disposable containers for agent actions.
2. Copy the local worker template. Configure local model servers with the IDs from [experiment.local.json](experiment.local.json). The template uses loopback ports 8000 and 8001 for the selected model and the customer simulator.
3. Inspect the plan and try one local episode. Omit the limit to resume the same worker directory and finish the assigned runs.

```sh
cp worker.local.example.json worker.json
python3 -B -m trajectory_pipeline plan --plan experiment.local.json
python3 -B -m trajectory_pipeline run --plan experiment.local.json \
  --domain tau --model q35_35b --limit 1 --out runs/tau/q35_35b
```

Repeat the run command for each domain and alias with separate output directories. After collecting all six aliases for a domain, merge each panel into a fresh directory.

```sh
for panel in multi q35_35b
do
  python3 -B -m trajectory_pipeline merge --domain tau \
    --plan experiment.local.json --panel "$panel" \
    --out "out/tau/$panel" runs/tau/*
done
```

### Provenance and limits

- The supplied [original plan](trajectory_pipeline/experiment.json) and collection guide describe a larger schedule that includes Gemini. The historical job IDs and study hashes retain that plan. The original comparison ran only local jobs and its export used a local projection. **Pass `--plan experiment.local.json` on every new plan, run and merge command.** This gives a new study hash with the same local assignments and seeds. Keep the two studies separate.
- The original collector caps patches at 8 MiB. Two Scout runs used supplemental capture up to 64 MiB. Applying the original cap reduces the five-model total from 1,307 to 1,305 and leaves the paired total unchanged. See [patch exceptions](results/detail/patch-exceptions.csv).
- The [environment ledger](results/detail/environment-variants.csv) flags reconstructed map services for 128 WebArena tasks and other changes to site availability and browser execution. The map used a 2023 road network with newer cartographic overlays. Historical infrastructure and retry behavior can affect replication.
- The [public trajectory export](trajectories/README.md) includes all recorded turns and captured artifacts with targeted masking. The unmasked source snapshot, underlying benchmark databases, model weights, site snapshots, private worker configurations and deployment logs remain outside this repository. Original archive paths and hashes in the historical reports refer to that private snapshot. Independent replay requires the underlying data and environments.
- [PROMPTS.md](PROMPTS.md) and the collection code are retained from the supplied AutoRubric package. No project-wide license was specified. The utilities in `src/` carry their own [Apache 2.0 license](src/LICENSE). Refer to the upstream terms for each benchmark and model. The report font license is included in [FONT-LICENSE.txt](results/FONT-LICENSE.txt).

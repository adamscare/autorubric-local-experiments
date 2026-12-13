# Task manifests

The collector expects `tau.json`, `coding.json` and `web.json` here. These files contain benchmark text and environment details and are excluded from version control. The [checksums](checksums.json) include file SHA-256 digests and the canonical task list digests used in study IDs.

## Generate from upstream data

From the repository root, follow the pinned setup instructions for [τ-bench](../trajectory_pipeline/tau.md), [SWE-bench Verified](../trajectory_pipeline/coding.md) and [WebArena](../trajectory_pipeline/web.md). Provide the required benchmark checkouts and data, then run the corresponding commands.

```sh
python3 -B -m trajectory_pipeline prepare --domain tau
python3 -B -m trajectory_pipeline prepare --domain coding
python3 -B -m trajectory_pipeline prepare --domain web
python3 -B -m trajectory_pipeline plan --plan experiment.local.json
```

## Import the original bundle

If you have the checked AutoRubric collection ZIP, run this from the repository root. The importer reads only the three expected members, validates their sizes and checksums, and refuses to overwrite different files.

```sh
python3 -B src/import_manifests.py '/path/to/AutoRubric-collection-checked(1).zip'
```

Importing the manifests is sufficient for planning. Live collection also needs the model servers and benchmark environments. The offline results verifier works without any of these inputs.

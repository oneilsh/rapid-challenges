# Workbench platform notes

What we have learned about the All of Us Researcher Workbench (Verily Workbench) while
building the wearables audits and planning the challenge. Each item says how we know it:
**tested** (we ran it), **reported** (the user saw it, with no repo record of the run) or
**docs** (Verily or All of Us documentation, not tried).

## Works

- **Plain Jupyter VM + BigQuery** (tested, V8 and V9). The audits run as plain Python on a
  JupyterLab VM: heavy joins and `COUNT(DISTINCT ...)` go into SQL, only aggregates come back
  to pandas. No Dataproc cluster is needed; we ported the CHARMPheno Spark drivers away from
  Spark for this reason.
- **Command-line tools from JupyterLab's terminal** (tested). Cloning this repo from GitHub,
  `make`, `wb` and `pip install --user` all work, and the VM reaches the internet (the audits
  download Mondo releases).
- **Bucket mounts** (tested). Workspace buckets appear under `~/workspace/<bucket-name>/` and
  outlive the VM. Our outputs live in
  `~/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/rapid`.
- **V8 workspace buckets are usable from V9 workspaces** (reported). A bucket that belongs to a
  V8 workspace can be shared into a V9 workspace and read there, so files (derived tables,
  model files, code snapshots) can move across CDR versions without leaving the Workbench.
  This is the same mechanism the challenge needs to move model files from team workspaces
  to the V10 scoring workspace.
- **RStudio** (docs/reported). Workbench offers RStudio as an app; it is the IDE R users will
  expect. Not yet tried by us; we expect it to see the same buckets and any published data
  assets. Check BigQuery access from R (`bigrquery`) before promising R starter code.

## Doesn't work, or ruled out

- **Nextflow on Google Batch** (tested, ruled out). Batch workers have no internet access
  (private IP only), so a job cannot install dependencies or pull from public registries.
  That rules it out as a submission route: every team would need a pre-built image the
  workers can reach. See [platform-tests/nextflow-probe](../platform-tests/nextflow-probe/README.md).
  dsub runs on the same Batch backend and almost certainly has the same limit (not tested).
- **Dataproc on a plain VM**: there is none. `$HOME` also differs by app: `/home/jupyter` on a
  plain VM, `/home/dataproc` on a Dataproc cluster. Never hardcode it.

## Gotchas

- **`wb` CLI** finds workspace resources: `wb resource list` (project, buckets), `wb resolve`
  (mount folder to `gs://` path). The CDR is often an external read-only project that
  `wb resource list` doesn't show; `make setup CDR=<project>.<dataset>` overrides it.
- **Python packages** on the VM image: the `google-cloud-*` packages can be out of step with
  each other; `make deps` upgrades `google-cloud-bigquery`, `google-api-core` and
  `google-cloud-core` together.
- **BigQuery**: the CDR is read-only, so pass small lookup tables as array query parameters.
  Correlated `IN (SELECT ...)` filters are rejected; join to a cohort CTE instead. Billing is
  by bytes scanned, and the minute-level Fitbit tables are large: dry-run first.
- **Off-cycle datasets** sit next to the V9 CDR, not inside it: HealthKit
  (`C_V9_R6_offcycle_healthkit`) and CHEL (`C_v9_R2_clad_chel_hex_offcycle`).

## Still to test (Phase 0)

- Copying a large model file between Controlled Tier workspaces owned by different users.
- Reproducing a team's environment in the scoring workspace (Git clone + pinned
  dependencies on a fresh VM, with and without a GPU).
- Pulling the query history of a scoring run.
- Publishing a training slice as a data collection (docs suggest this needs the program).
- R: RStudio with `bigrquery` and the bucket mounts.

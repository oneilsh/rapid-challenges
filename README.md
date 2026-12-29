# rapid-challenges

Participant-count audits for the RAPID TA1 challenges, run on the All of Us Workbench
(plain Python on a Workbench VM, querying the CDR in BigQuery). Each audit answers a
question like "how many participants have X and Y, broken down by Z", and writes
egress-safe tables.

The challenge kit (derived tables, submissions, scoring) lives in its own repo,
[rapid-challenge-kit](https://github.com/oneilsh/rapid-challenge-kit), with its design
and plan.

## Layout

| path | what |
|---|---|
| `audits/` | one BigQuery-backed script per audit (`wearables_rare.py`: Fitbit x Mondo rare disease; `wearables_timing.py`: Fitbit data by kind before / after first diagnosis; `wearables_events.py`: ED / inpatient visits vs Fitbit coverage; `wearables_healthkit.py`: Apple HealthKit vs Fitbit; `wearables_chel.py`: Fitbit cohort in CHEL H3 hexagons; `twentyq_feasibility.py`: Twenty Questions feasibility, DisMech phenotypes x the cohort) |
| `rapidaudit/egress.py` | the small-count rule: 1–19 → `<20`, 0 stays 0 |
| `rapidaudit/aou.py` | workspace env, `query` (parameterized SQL → pandas), cached Mondo download |
| `rapidaudit/mondo_to_omop_mapping.py` | Mondo → OMOP standard Condition (port of Monarch's mondo2omop) |
| `rapidaudit/setup_workspace.py` | writes `.workspace_env` from the `wb` CLI |
| `docs/workbench-platform-notes.md` | what works on the Workbench, what doesn't, and what is left to test |
| `docs/handoffs/` | session handoffs and per-audit notes |

Shared code was copied from CHARMPheno (`analysis/cloud/`); each copied file names its
source commit. This repo doesn't depend on CHARMPheno at runtime.

## Running on the Workbench

From a Workbench VM (no Dataproc cluster needed), in a clone of this repo:

```bash
make setup                     # once per VM; add CDR=<project>.<dataset> if needed
make deps                      # once per VM; upgrades the BigQuery client stack
make wearables-rare            # default: --flags rare --min-days 30
make wearables-rare ARGS="--flags orphanet_rare --min-days 90"
make wearables-rare-autoimmune # rare autoimmune only, exact SNOMED mapping
make wearables-timing-autoimmune  # same diseases: Fitbit days by kind, before vs after first dx
```

`wearables-rare` options for a narrower, more trustworthy mapping: `--under <MONDO id>`
(one Mondo subtree), `--exact` (only a disease's own SNOMED code, when it is a standard
Condition concept: no ICD10CM/MeSH re-mapping, which is where most junk mappings come
from), `--no-descendants` (count the mapped concept only, not its OMOP subtree). Every
run also writes `*_mapping.tsv`: each candidate disease, its code and whether it was
used. It has no participant counts.

`wearables-timing` takes the same disease options (`--flags`, `--under`, `--exact`, …) plus
`--window-days` / `--window-thresholds` (default: persons with >= 7 and >= 30 days of data
in the 365 days before and after the diagnosis), and `--no-intraday` to skip the large
minute-level tables. Per disease and kind of data it reports how many persons have data
before / after the first diagnosis, quartiles of days, and binned counts, plus PNG plots
drawn from the masked report only. `make wearables-timing-cardio` runs it on rare
cardiovascular disorders. `make plot-wearables-timing REPORT=results/wearables-timing/<run>.md`
redraws the plots locally from a filed report. `make wearables-timing-patients
[SCOPE=cardio]` adds PARTICIPANT-LEVEL faceted dot plots (one point per person): view them
on the Workbench only; their names carry `DO_NOT_EGRESS`, which `.gitignore` blocks.

`make wearables-events [SCOPE=cardio]` counts ED / inpatient visits after (and before) the
first diagnosis for the same diseases, and how many have >= `--min-cov` Fitbit days in the
`--lookback` days before them: the data behind a "predict an acute visit" task. It also writes plots from the masked report;
`make plot-wearables-events REPORT=results/wearables-events/<run>.md` redraws them locally.
`make wearables-events-split [AFTER=2023-10-01]` adds a "Prospective split" section: of the
persons diagnosed and wearing before AFTER, how many covered episodes fall on or after it
(test) versus before (train), plus new persons' episodes. Run on V9 with the V8 cutoff
(the default) to see what one release adds, a stand-in for a V10 holdout.
`make wearables-events-sites [FOCUS='site 6']` adds `<run>_site-diag-report.md`: per EHR
source, episodes per person, days between episodes, visit days and rows per episode and
same-day inpatient stays; then one focus source (default: most episodes per person)
against the rest by start year, gap between episodes, visit concept, and the conditions
and procedures on those visits. Site labels match the run's events report.
Add `ARGS=--ip-overnight` to any events target to count an episode as inpatient only with
a stay: a visit row ending after its start day, or inpatient rows on consecutive days (one
site codes recurring same-day encounters as 9201).

`make twentyq-feasibility-trial` then `make twentyq-feasibility` run the Twenty Questions
feasibility audit (design: `docs/superpowers/specs/2026-12-29-twentyq-feasibility-design.md`).
The report holds, per DisMech disease, masked counts of new cases after the cutoff
(`--after`, default 2023-10-01) with records before it, how much of their phenotype list maps
to OMOP, the head start from broader Mondo codes, and the signal rate of phenotype questions
against a background sample, plus a shortlist (full runs only); `_mapping.tsv` has no person
counts. The trial (`--sample-pct 1`) does NOT reduce bytes billed (BigQuery bills the columns
it scans), so it checks the pipeline and slot time, not cost; `ARGS='--max-gb N'` raises the
200 GB cap per query. Before any person query runs, every job's request (query text plus
packed lookups) is sized and refused above `--max-request-mb` (default 9; BigQuery's limit
is 10 MB). `_run.json` records the pins, lookup and request sizes, GB billed and
slot-hours. `nested_in` in the table names the DisMech diseases whose counts include a
row's: never publish a parent row next to its child. The first run downloads the pinned
DisMech repository tarball (~1.6 GB, one time) into `data/`, extracts the disorder files and
deletes the tarball; downloads go through a `.part` file, so an interrupted one is retried.

`make wearables-healthkit [HK=<project>.<dataset>]` (rare autoimmune, inpatient-stay rule)
covers Apple HealthKit, a stand-alone dataset next to the V9 CDR (Sep 2026 off-cycle
release; V9 CT: `C_V9_R6_offcycle_healthkit`). It finds the dataset (or takes `HK=`), counts
activity and vital rows (not user-entered; `physical_measurements` is described but not
counted, `--hk-skip`), flags Apple Watch rows from the device table, and reports tables,
data types and device models (values with >= 20 persons only), who has HealthKit vs Fitbit,
and the cohort's ED / inpatient episodes covered by Fitbit, by HealthKit, by watch days
alone and added by HealthKit. Every query is dry-run first; the run stops over
`--max-tb` (default 3). Nested cells are suppressed together: where a total splits into
parts and one is <20, the larger parts show "—".

`make wearables-chel [CHEL=<project>.<dataset>]` (rare autoimmune) looks for the CHEL data
(V9 CT: `C_v9_R2_clad_chel_hex_offcycle`, "CLAD CHEL & Location Data"), finds how a person
reaches an H3 hexagon (a person + hexagon table, or person / location_id to a location
table with a hexagon), and counts the Fitbit + autoimmune cohort that can be placed, by
disease, with the covered episodes among them and which CHEL indicator tables cover their
hexagons. No hexagon id is printed; if nothing links, it prints the columns it searched.
`make wearables-chel-map` maps the cohort per hexagon (each person's latest residence;
the workshop's `h3_res3.gpkg` shapes, downloaded into `data/geo/`). It has small cells, so
it writes only `<run>_DO_NOT_EGRESS_chel-map.png` / `.tsv`: view on the Workbench.

In another workspace, run `make setup` and pass `RUNS_DIR=<that workspace's bucket
mount>` (under `~/workspace/`): the default `RUNS_DIR` is the V9 workspace's.

wearables-timing writes one flat folder per CDR, every file named after the run:

```
wearables-timing/R2024Q3R8/
  autoimmune-disease_exact_report.md        masked report (file this one)
  autoimmune-disease_exact_table.tsv        every disease x kind, masked
  autoimmune-disease_exact_mapping.tsv      disease -> SNOMED concept used
  autoimmune-disease_exact_run.json         options
  autoimmune-disease_exact_plot-*.png       plots of the masked report
  autoimmune-disease_exact_DO_NOT_EGRESS_patients-*.png   participant-level
```

Outputs go to `$(RUNS_DIR)/<audit>/<CDR dataset>/` (e.g. `…/wearables-rare/R2024Q3R8/`),
outside the repo, so runs on different CDR releases don't overwrite each other. The default `RUNS_DIR` is the
bucket-backed mount of the V9 workspace,
`$HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/rapid` (`$HOME` is
`/home/jupyter` on a plain VM, `/home/dataproc` on a Dataproc cluster),
so results survive VM deletion. (The earlier V8 workspace used
`~/workspace/dataproc-staging-getting-started-with-registered-tier-data-copy`.) Override with `RUNS_DIR=...`.

## Egress

All of Us forbids publishing participant counts from 1 to 19. Every audit table goes
through `rapidaudit.egress.mask_counts` before it is written. Also check before sharing:

- **No derived columns next to a mask.** A percentage or difference can back out a
  masked count. Drop it, or compute it only where every input is ≥ 20.
- **Nested rows.** A parent count minus a child count can reveal a small number even
  when both cells are ≥ 20 (for example the `group` rows in the wearables census).

## Local tests

```bash
make test        # uv run pytest; pure pandas/SQL-building logic only, no BigQuery needed
```

## Adding an audit

1. Write `audits/<name>.py` with an `argparse` `main()` and a required `--out-dir`.
   Keep the pure logic (row building, formatting) in plain functions so it can be tested.
2. Mask every count column with `mask_counts` before writing.
3. Add a `<name>` target to the `Makefile` modeled on `wearables-rare`.
4. Add `tests/test_<name>.py` for the pure functions.

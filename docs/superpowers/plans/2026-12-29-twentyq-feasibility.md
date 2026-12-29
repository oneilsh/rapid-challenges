# Twenty Questions Feasibility Audit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `make twentyq-feasibility` on a Workbench VM writes, per DisMech disease, masked counts of mapping coverage, V8→V9 new-diagnosis yield, head-start ancestor codes, and pre-diagnosis phenotype signal, plus a shortlist.

**Architecture:** Pure Python builds every lookup (DisMech phenotypes, Mondo closures, ladder links, HPO→OMOP sets) from pinned public inputs; four BigQuery queries take those lookups as packed INT64 arrays and return only aggregated rows; a pure report step masks and writes. SQL is written in a subset that runs on BigQuery and DuckDB, with `{t:name}` / `{p:name}` placeholders, so its semantics are tested locally on DuckDB fixtures.

**Tech Stack:** Python 3.10+, pandas, PyYAML, google-cloud-bigquery (Workbench only), DuckDB + sqlglot (tests only).

**Spec:** [`docs/superpowers/specs/2026-12-29-twentyq-feasibility-design.md`](../specs/2026-12-29-twentyq-feasibility-design.md)

## Global Constraints

- Every participant count leaving the audit goes through `rapidaudit.egress.cell` / `mask_counts` (1–19 → `<20`, 0 stays 0). A rate or ratio is written only where every count behind it is ≥ 20.
- Nothing person-level leaves BigQuery: queries return rows keyed by disease index, rule and metric only.
- No CDR rows copied into tables, no BigQuery sessions (the Workbench refuses both). Each lookup is **one** packed INT64 array parameter unpacked in a subquery; never join two arrays on their offsets.
- Every BigQuery job: dry run first (print GB), `maximum_bytes_billed` = `--max-gb` (default 200), `job_timeout_ms` from `--timeout-min` (default 30); bytes billed and slot-hours recorded in `_run.json`.
- Pins (defaults, recorded in `_run.json`): DisMech commit `3038dfcf845af3f865ea67513fbfe1e1aa95cc5c`; aou-on-mondo release `mapping-guards-v6-2026-12-29-r2` with sha256 `aou_mondo.sssom.tsv` `06e7294cb4ee1c3d25746725f5171fa16253de099a0404536cd3b894e6b4e4d2`, `aou_mondo_hpo.sssom.tsv` `bf77e67b31c52131f79010a14ce77e61d3fd592358bb4dd47f52e50ed245de7e`, `aou_mondo_climb.sssom.tsv` `266f07e2b253570dc996444ad05e60af1583f29abb22fb1cc5ddc004f0e445e8`; HPO `hp.obo` 2026-06-23; Mondo 2026-06-02; cutoff 2023-10-01.
- Downloads are cached under `--cache-dir` (default `data/`, git-ignored), never committed.
- Code copied from another repo keeps a provenance line naming source repo, file and commit.
- The curated exclusions file is not read: the r2 release notes say the main and climb files already omit those links.
- Outputs go to `--out-dir` (Makefile: `$(RUNS_DIR)/twentyq-feasibility`), never the tree.

## Review Focus

1. A DisMech file with no `disease_term`, a non-Mondo term, a YAML error, or a Mondo id another file also uses: skipped or merged and counted in the report, never a crash (Task 2).
2. A disease with no cases, or a phenotype whose HP id is absent from `hp.obo` 2026-06-23: still a row, with zeros or an `unmapped` reason (Tasks 4, 6).
3. A concept that resolves to several Mondo labels in one disease's closure: the person counts once (Task 5).
4. A value that does not fit its packed field (concept id ≥ 2^34, more than 65,535 diseases): `ValueError` naming the field, before any query runs (Task 5).
5. A `--sample-pct` trial run: the report header says the counts are from a sample and the shortlist is suppressed (Task 7).

---

### Task 1: Download, query guard and dependencies

**Files:**
- Modify: `rapidaudit/aou.py`, `pyproject.toml`, `Makefile` (`deps` target)
- Test: `tests/test_aou.py`

**Interfaces:**
- Produces: `download_url_cached(url: str, name: str, cache_dir: Path, sha256: str | None = None) -> Path`; `guarded_query(client, sql: str, params: dict | None, *, max_gb: float, timeout_min: float, label: str, stats: dict) -> pd.DataFrame` (adds `gb_billed`, `slot_hours` into `stats`); params use the existing `query` convention, name → `(type, value)`, a list becoming an array parameter.

- [ ] **Step 1: Write failing tests** — `test_download_url_cached_verifies_sha256` (monkeypatch `urllib.request.urlretrieve` to write `b"abc"`; with the right sha256 returns the path; a second call does not call urlretrieve; with a wrong sha256 raises `ValueError` mentioning `sha256` and deletes the file); `test_guarded_query_refuses_over_cap` (fake client whose dry-run job reports 300e9 bytes, `max_gb=200` → `RuntimeError` mentioning `--max-gb`; fake real job never created).
- [ ] **Step 2:** `uv run pytest tests/test_aou.py -q` → FAIL (names undefined).
- [ ] **Step 3: Implement** both in `rapidaudit/aou.py`. `guarded_query` follows aou-on-mondo `aou_mondo/vocab.py` `BigQueryUsage.run` (b7ed5fb): dry run, refuse above cap, then run with `maximum_bytes_billed` and `job_timeout_ms`, print GB billed / slot-hours / seconds to stderr. Add `pyyaml` to `dependencies`, `duckdb` to the dev group; `make deps` also `pip install --user pyyaml`.
- [ ] **Step 4:** `uv run pytest -q` → all PASS.
- [ ] **Step 5: Commit** `twentyq: cached URL downloads with sha256, guarded BigQuery query`.

### Task 2: DisMech reader

**Files:**
- Create: `rapidaudit/dismech.py`
- Test: `tests/test_dismech.py`

**Interfaces:**
- Produces: `DISMECH_COMMIT = "3038dfcf845af3f865ea67513fbfe1e1aa95cc5c"`; `FREQUENT_BINS = frozenset({"OBLIGATE", "VERY_FREQUENT", "FREQUENT"})`; dataclasses `Phenotype(hp_id: str | None, name: str, frequency: str | None, diagnostic: bool)` and `Disorder(mondo_id: str, name: str, category: str | None, files: tuple[str, ...], phenotypes: tuple[Phenotype, ...])`; `parse_disorder(text: str, file: str) -> Disorder | str` (a str is the skip reason: `parse_error`, `no_disease_term`, `not_mondo`); `load_disorders(paths: Iterable[Path]) -> tuple[list[Disorder], dict[str, int]]` (disorders sorted by mondo_id; skip counts plus `merged_duplicate`); `fetch_disorders(commit: str, cache_dir: Path) -> list[Path]`.

- [ ] **Step 1: Write failing tests** with inline YAML fixtures shaped like `kb/disorders/Marfan_Syndrome.yaml` (`disease_term.term.id`, `phenotypes[].phenotype_term.term.id`, `frequency`, `diagnostic`):
  - `test_parse_disorder_reads_mondo_and_phenotypes`: one disorder `MONDO:0007947`, phenotypes `HP:0004942` VERY_FREQUENT diagnostic True and one with no `phenotype_term` → `hp_id None`.
  - `test_parse_disorder_skip_reasons`: invalid YAML → `"parse_error"`; no `disease_term` → `"no_disease_term"`; `term.id: NCIT:C1` → `"not_mondo"`; `MONDO:0000001` (the root) → `"not_mondo"`.
  - `test_load_disorders_merges_duplicate_mondo`: two files on one Mondo id → one `Disorder`, `files` both names sorted, phenotypes unioned by `hp_id` keeping the more frequent bin (order OBLIGATE > VERY_FREQUENT > FREQUENT > OCCASIONAL > VERY_RARE > EXCLUDED > None) and `diagnostic` OR-ed; skips `{"merged_duplicate": 1}`.
  - `test_unknown_frequency_is_none`: `frequency: "sometimes"` → `None`.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement.** `yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))`. `fetch_disorders` downloads `https://codeload.github.com/monarch-initiative/dismech/tar.gz/<commit>` with `download_url_cached` (no sha256: the commit pins it), extracts only members matching `*/kb/disorders/*.yaml` (top level of that folder) into `cache_dir/dismech-<commit[:12]>/`, skips extraction when that folder exists, and returns sorted paths. Use `tarfile` with `filter="data"` where available.
- [ ] **Step 4:** run → PASS.
- [ ] **Step 5: Commit** `twentyq: DisMech disorder reader (pinned commit)`.

### Task 3: Mapping inputs: aou-on-mondo SSSOM and HPO

**Files:**
- Create: `rapidaudit/aou_mondo_sssom.py`, `rapidaudit/hpo.py`
- Test: `tests/test_aou_mondo_sssom.py`, `tests/test_hpo.py`

**Interfaces:**
- Produces (`aou_mondo_sssom`): `RELEASE = "mapping-guards-v6-2026-12-29-r2"`, `FILES = {name: sha256}` for the three files in Global Constraints; `fetch_release(cache_dir: Path) -> dict[str, Path]`; `read_sssom(path) -> pd.DataFrame` (drops leading `#` lines); `ladder_links(main: pd.DataFrame, climb: pd.DataFrame, hpo: pd.DataFrame) -> pd.DataFrame` with columns `concept_id: int64, mondo_id: str, step: int` (1 = source_exact keyed on the source concept, 2 = standard_exact, 4 = climb); `hpo_rows(hpo: pd.DataFrame) -> pd.DataFrame` with `concept_id: int64, hp_id: str, ladder_resolution: str`.
- Produces (`hpo`): `HPO_VERSION = "2026-06-23"`; `fetch_hpo_obo(version, cache_dir) -> Path`; `parse_hpo_dag(obo_text) -> tuple[dict, dict]` (labels, parents); `children_of(parents: dict) -> dict[str, list[str]]`; `descendants(children: dict, root: str) -> set[str]` (includes root).

- [ ] **Step 1: Write failing tests.**
  - `test_ladder_links_rungs_and_keys`: tiny frames with `aou_rung` source_exact (`omop_concept_id` 10 → MONDO:1), standard_exact (20 → MONDO:1), climb (30 → MONDO:2) → rows `(10, MONDO:1, 1)`, `(20, MONDO:1, 2)`, `(30, MONDO:2, 4)`.
  - `test_ladder_links_rejects_overlap`: a climb row on concept 20 (already standard_exact) → `ValueError` mentioning `disjoint`; a climb row on a concept whose HPO row has `ladder_resolution == "hpo"` → same.
  - `test_hpo_rows_keeps_both_resolutions`: rows with `hpo` and `mondo` survive with their flag.
  - `test_read_sssom_skips_yaml_header`: a file with `# curie_map:` lines then a TSV header.
  - `test_parse_hpo_dag_drops_obsolete` and `test_descendants_includes_root`.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement.** Release URL pattern `https://github.com/oneilsh/aou-on-mondo/releases/download/{RELEASE}/{name}`. `parse_hpo_dag` is copied from aou-on-mondo `aou_mondo/hpo.py` at `b7ed5fb` (itself ported from CHARMPheno `analysis/cloud/mondo_usage_cloud.py` 7f7883c); keep both provenance lines. HPO URL `https://purl.obolibrary.org/obo/hp/releases/{v}/hp.obo`.
- [ ] **Step 4:** run → PASS.
- [ ] **Step 5: Commit** `twentyq: aou-on-mondo SSSOM r2 and HPO inputs`.

### Task 4: Lookup sets (pure)

**Files:**
- Create: `audits/twentyq_sets.py`
- Test: `tests/test_twentyq_sets.py`

**Interfaces:**
- Consumes: `Disorder`, `Phenotype`, `FREQUENT_BINS` (Task 2); `ladder_links`, `hpo_rows` frames (Task 3); `hpo.children_of`, `hpo.descendants`; `rapidaudit.mondo_to_omop_mapping._disease_child_adjacency`, `_descendants`.
- Produces:
  - `mondo_depths(child_adj: dict, root: str = "MONDO:0000001") -> dict[str, int]` (shortest is_a distance from the root).
  - `label_targets(d_ids: list[str], child_adj: dict, label_ids: set[str]) -> pd.DataFrame` columns `mondo_id, d_idx` — for disease `d_ids[i]`, every label in {D} ∪ Mondo-descendants(D) that occurs in the links.
  - `ancestor_targets(d_ids, child_adj, label_ids, depths, top_depth: int = 2) -> pd.DataFrame` columns `mondo_id, d_idx, dist` — strict Mondo ancestors of D present in the links, shortest distance, excluding ancestors with `depths[a] <= top_depth`.
  - `label_std_concepts(links: pd.DataFrame, targets: pd.DataFrame) -> dict[int, set[int]]` — d_idx → standard concept ids (steps 2 and 4) whose label is in D's closure.
  - `phenotype_table(disorders: list[Disorder], hpo_children: dict, hpo_known: set[str], hrows: pd.DataFrame, omop_desc: pd.DataFrame, label_std: dict[int, set[int]]) -> pd.DataFrame` one row per (d_idx, phenotype): `d_idx, hp_id, name, frequency, frequent: bool, diagnostic: bool, n_concepts: int, askable: bool, flag_only: bool, unmapped: str | None` with `unmapped` ∈ {`no_hp_id`, `hp_unknown`, `no_omop`, `only_label_codes`, None}. `omop_desc` columns `concept_id, descendant_id` (self rows included). Concepts of X = descendants of every concept mapped to X or an HPO descendant of X, minus `label_std[d_idx]`. `flag_only` = askable and every contributing mapped concept has `ladder_resolution == "mondo"`.
  - `y_tags(hrows, omop_desc) -> tuple[pd.DataFrame, list[str]]` — frame `concept_id, y_idx` (descendant concept → index of an HP term it is mapped under) and the y index list.
  - `dxy_triples(ptable, hpo_children, y_index: list[str]) -> tuple[pd.DataFrame, list[str]]` — frame `d_idx, x_idx, y_idx` for askable phenotypes X, every mapped Y in {X} ∪ HPO-descendants(X), and the x index list.

- [ ] **Step 1: Write failing tests** on one toy world (fixture function `_world()`): Mondo `MONDO:0000001` → `MONDO:0700096` → `MONDO:A` (depth 2) → `MONDO:NP` (3) → `MONDO:NPC` (4); links with labels NP and NPC (and A); DisMech disorders NPC (phenotypes HP:X VERY_FREQUENT, HP:Z OCCASIONAL, HP:Q with only NPC's label concept, HP:GONE absent from hp.obo, one with no HP id) and NP.
  - `test_mondo_depths`: NPC → 4.
  - `test_label_targets_include_descendants`: NP's closure holds NP and NPC; NPC's only NPC.
  - `test_ancestor_targets_skip_top_levels`: NPC → `[(NP, 1)]` (A at depth 2 excluded); with `top_depth=1` → NP 1 and A 2.
  - `test_phenotype_table_reasons_and_counts`: HP:X askable via child HP:Y mapped to concept 100 with OMOP descendant 101 → `n_concepts == 2`, `frequent`; HP:Q → `only_label_codes`, not askable; HP:GONE → `hp_unknown`; no id → `no_hp_id`; HP:Z mapped only through a `mondo`-flagged row → `flag_only` True.
  - `test_dxy_triples_expand_hpo_descendants`: X's triple uses Y's index.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement** in `audits/twentyq_sets.py` (BFS for depths and ancestor distances over the inverted child adjacency).
- [ ] **Step 4:** run → PASS.
- [ ] **Step 5: Commit** `twentyq: lookup sets (label, ancestor, phenotype concepts)`.

### Task 5: Packed arrays and the four queries

**Files:**
- Create: `audits/twentyq_sql.py`
- Test: `tests/test_twentyq_sql.py`

**Interfaces:**
- Consumes: frames from Task 4 and `ladder_links`.
- Produces:
  - Field specs (name, bits), low bits last: `LINKS = (("concept_id", 34), ("label", 24), ("step", 2))` (the field holds `step - 1`: steps 1, 2, 4 → 0, 1, 3), `LD = (("label", 24), ("d_idx", 16))`, `ANC = (("label", 24), ("d_idx", 16), ("dist", 8))`, `YT = (("concept_id", 34), ("y_idx", 16))`, `DXY = (("d_idx", 16), ("x_idx", 16), ("y_idx", 16))`. Mondo labels enter as their integer number (`MONDO:0012345` → 12345).
  - `pack(df: pd.DataFrame, spec) -> list[int]` (raises `ValueError` naming the field when a value is negative or ≥ 2^bits); `unpack(ints, spec) -> pd.DataFrame` (Python mirror); `unpack_sql(param: str, spec) -> str` (BigQuery subquery over `UNNEST(@param)` using `DIV` / `MOD`).
  - `fill(sql: str, tables: dict[str, str], params: dict[str, str]) -> str` for `{t:name}` / `{p:name}` placeholders; `{sample}` / `{bg_sample}` filled with `""` or a person filter.
  - `sample_clause(pct: int | None, col: str = "person_id") -> str` → `""` or `AND MOD(ABS(FARM_FINGERPRINT(CAST({col} AS STRING))), 100) < {pct}`.
  - SQL constants, each returning only aggregated rows: `HPO_DESC_SQL` (vocabulary: `concept_ancestor` descendants of `@hpoc` concepts, standard `Condition` domain; columns `concept_id, descendant_id`), `YIELD_SQL`, `HEAD_SQL`, `SIGNAL_SQL`, `BG_SQL`.

  Shared CTEs (`BASE_CTES`): `cond` (person_id, src, std, d DATE) from `{t:condition_occurrence}` with `{sample}`; `links` from `{t:links}`; `res` = per record its labels: step-1 links on `src`, else steps 2/4 on `std` when `src` is not a step-1 key (as aou-on-mondo `counting.COUNT_SQL`); `dx` = `res ⨝ {t:ld}` grouped to `(person_id, d_idx, first_dx, n_dates)`; `rules` = `(SELECT 1 AS rule UNION ALL SELECT 2)`; `cases` = `dx × rules` where `n_dates >= rule`; `new` = cases with `first_dx >= {p:cutoff}`; `known` = persons with any row before cutoff in condition_occurrence, drug_exposure, measurement, procedure_occurrence or visit_occurrence (start date columns), restricted to persons in `new`.
  - `YIELD_SQL` → columns `d_idx, rule, cases, new, new_known`, and for domain ∈ {condition, drug, measurement, procedure} and k ∈ {1, 5, 20}: `{domain}_{k}` = new known cases with ≥ k distinct concepts in that domain before cutoff.
  - `HEAD_SQL` → `d_idx, rule, dist_bin, n` (dist_bin `1`, `2`, `3+`): new known cases whose nearest pre-cutoff ancestor label (via `{t:anc}`) is at that distance.
  - `SIGNAL_SQL` → `d_idx, rule, n_x1, n_x3`: new known cases with ≥ 1 / ≥ 3 distinct askable phenotypes X before cutoff (`cond.std ⨝ {t:yt}` then `⨝ {t:dxy}` on `(d_idx, y_idx)`).
  - `BG_SQL` → `d_idx, den, n_x1, n_x3` over persons in `{bg_sample}` with a condition row before cutoff and no label of D on any date (anti-join `dx`): `den` such persons, `n_x*` as above. Uses `rule`-free definitions.

- [ ] **Step 1: Write failing tests.**
  - `test_pack_roundtrip` and `test_pack_overflow_names_field` (concept_id 2^34 → `ValueError` with `concept_id`).
  - `test_unpack_sql_parses_as_bigquery` and every query, after `fill` with BigQuery placeholders, `sqlglot.parse_one(..., read="bigquery")`.
  - DuckDB semantics (`duckdb` importorskip): a fixture CDR of ~10 persons registered as tables; `{t:links}` etc. filled with registered DataFrames from `unpack(pack(...))`; `{p:cutoff}` → `DATE '2023-10-01'`; samples → `""`.
    - `test_yield_counts_new_and_rules`: person 1 NPC dates 2024-01-05 and 2024-02-01 with 6 distinct pre-cutoff conditions → counted in rules 1 and 2, `condition_5 == 1`; person 2 one NPC date in 2024 → rule 1 only; person 3 first NPC in 2022 → case, not new; person 4 NPC in 2024 with no pre-cutoff rows → new, not known.
    - `test_yield_source_key_wins`: a record whose `src` is a step-1 key resolves only through it even if its `std` has a step-2 link to another label.
    - `test_one_person_counts_once_with_fanout`: one concept linked to NP and NPC; NP's `cases == 1`.
    - `test_head_nearest_distance`: person 1 has a pre-cutoff NP code → NPC `dist_bin '1'` n 1.
    - `test_signal_counts_distinct_phenotypes`: person 1 has pre-cutoff concepts for X and Z → `n_x1 == 1`, `n_x3 == 0`.
    - `test_bg_excludes_cases`: non-case person 5 with X before cutoff counts in `den` and `n_x1`; person 1 (an NPC case) does not count for NPC.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement.** SQL in the BigQuery/DuckDB common subset: `CAST(x AS DATE)`, `COUNT(DISTINCT …)`, `SUM(CASE WHEN … THEN 1 ELSE 0 END)` (no `COUNTIF`), every anti-join a `LEFT JOIN … IS NULL`. On BigQuery, `{t:links}` etc. become `unpack_sql(...)`; CDR tables become `` `{cdr}.{name}` ``.
- [ ] **Step 4:** run → PASS.
- [ ] **Step 5: Commit** `twentyq: packed lookups and the four aggregate queries (DuckDB-tested)`.

### Task 6: Summary, shortlist and report (pure)

**Files:**
- Create: `audits/twentyq_report.py`
- Test: `tests/test_twentyq_report.py`

**Interfaces:**
- Consumes: query outputs (Task 5 column names), `phenotype_table` (Task 4), `Disorder` list, `rare: dict[str, bool]` (any of Mondo subsets `orphanet_rare`, `gard_rare`, `nord_rare`).
- Produces:
  - `disease_table(disorders, ptable, yld, head, sig, bg, rare) -> pd.DataFrame` one row per (disease, rule) with raw counts: identity (`mondo_id, name, category, rare, rule`), coverage (`n_pheno, n_askable, n_askable_frequent, n_askable_diagnostic, n_flag_only, n_unmapped`), yield, head (`head_1, head_2, head_3plus`), signal (`sig_x1, sig_x3`), background (`bg_den, bg_x1, bg_x3`). Diseases with no query rows get 0.
  - `add_rates(t) -> pd.DataFrame`: `sig_rate1 = sig_x1/new_known`, `bg_rate1 = bg_x1/bg_den`, `lift1 = sig_rate1/bg_rate1`, each `NaN` unless every count behind it is ≥ 20.
  - `shortlist(t, rule: int, min_rich: int = 20, rich_col: str = "condition_5", min_askable_frequent: int = 3) -> pd.DataFrame` sorted by `lift1` then `rich_col`, descending.
  - `pooled(t) -> pd.DataFrame` sums by (`category`, `rare`, `rule`).
  - `mapping_tsv(ptable, disorders) -> pd.DataFrame` (per disease × phenotype, no person counts).
  - `format_report(t, pooled, short, meta: dict) -> str` markdown: header (pins, cutoff, sample note), skip counts, pooled table, shortlist, nested-columns note (`cases ≥ new ≥ new_known ≥ condition_1 ≥ condition_5 ≥ condition_20`; head and signal are subsets of `new_known`).
  - `masked(t) -> pd.DataFrame` passing every count column through `mask_counts`.
- [ ] **Step 1: Write failing tests.** `test_rates_only_when_all_inputs_ge_20` (new_known 25, sig_x1 19 → `sig_rate1` NaN; 25/30 → value); `test_masked_has_no_small_counts` (every count cell is `0`, `<20` or ≥ 20); `test_missing_disease_gets_zero_row`; `test_shortlist_filters_and_orders`; `test_report_mentions_sample_and_pins` (meta `sample_pct=5` → text contains `sample` and no shortlist section).
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4:** run → PASS.
- [ ] **Step 5: Commit** `twentyq: disease table, rates, shortlist and masked report`.

### Task 7: Driver, make target and docs

**Files:**
- Create: `audits/twentyq_feasibility.py`
- Modify: `Makefile` (target + help line), `README.md` (layout row and a usage paragraph)
- Test: `tests/test_twentyq_feasibility.py`

**Interfaces:**
- Consumes: everything above.
- Produces: `main(argv=None) -> int`; CLI `--out-dir` (required), `--after 2023-10-01`, `--dismech-commit`, `--mondo-version 2026-06-02`, `--hpo-version 2026-06-23`, `--cache-dir data`, `--top-depth 2`, `--bg-sample-pct 10`, `--sample-pct` (trial: all queries), `--max-gb 200`, `--timeout-min 30`, `--shortlist-rule 2`, `--min-rich 20`, `--min-askable-frequent 3`. Writes `<out-dir>/<CDR dataset>/<run>_report.md`, `_table.tsv` (masked), `_pooled.tsv` (masked), `_mapping.tsv`, `_run.json` (args, pins, skip counts, GB billed, slot-hours). Run name `twentyq_<after>` plus `_sample<pct>` when sampled.

- [ ] **Step 1: Write failing test** `test_main_end_to_end_with_fakes`: monkeypatch the fetchers to the Task 4 toy world and `guarded_query` to run the filled SQL on the Task 5 DuckDB fixture; run `main([...])` into `tmp_path`; assert the five files exist, `_table.tsv` has no count in 1..19, and `_run.json` holds the four pins.
- [ ] **Step 2:** run → FAIL.
- [ ] **Step 3: Implement** `main`: load inputs → build sets → `HPO_DESC_SQL` (vocabulary) → four guarded queries → report. Makefile: `twentyq-feasibility: $(WORKSPACE_ENV) runs-dir` running `$(RUN) -m audits.twentyq_feasibility --out-dir $(RUNS_DIR)/twentyq-feasibility --cache-dir $(REPO_ROOT)/data $(ARGS)`, plus `twentyq-feasibility-trial` passing `--sample-pct 1`. README: layout row and two sentences on what the report holds and that the trial target goes first.
- [ ] **Step 4:** `uv run pytest -q` → all PASS.
- [ ] **Step 5: Commit** `twentyq: feasibility audit driver and make targets` and push.

After the plan: the user runs `make twentyq-feasibility-trial`, then the full target, on the Workbench and pastes the masked report; file it under `results/twentyq-feasibility/` per the repo rules.

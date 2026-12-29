# Twenty Questions feasibility audit: design

Date: 2026-12-29. Status: draft, for approval.

## Intent

RAPID asked, on Monarch's behalf, for a challenge that uses DisMech with All of Us data.
The candidate is **Twenty Questions**: an agent diagnoses a hidden patient with at most
~20 yes/no questions to an oracle ("does the patient have any descendant of OMOP concept
C?"), then names the disease. DisMech's role is the agent's knowledge: with so few
questions it has to reason over phenotypes and translate them into EHR concepts. Test
patients are people first diagnosed between the V9 and V10 cutoffs, their record cut at
the V9 cutoff, so no label is anywhere a team can read. Literature:
[`docs/twentyq-literature.md`](../../twentyq-literature.md).

This audit answers, before anyone builds an oracle: **are there diseases with enough new
diagnoses per release, a usable record before diagnosis, and DisMech phenotypes that the
EHR can answer questions about and that show up before diagnosis?** V8 → V9 stands in for
V9 → V10, as `wearables-events-split` does.

## Goals

One BigQuery audit, `audits/twentyq_feasibility.py` (`make twentyq-feasibility`), that
writes per DisMech disease:

1. **Mapping coverage** (no patient data): DisMech phenotypes with an HPO id; how many are
   *askable* (reach at least one OMOP condition concept after the exclusions below); how
   many askable among the frequent ones (OBLIGATE, VERY_FREQUENT, FREQUENT) and among
   those marked `diagnostic: true`.
2. **Yield** (V9, masked): cases; cases first diagnosed on or after the cutoff (`new`);
   of those, `known` persons (any condition record before the cutoff); and bins of usable
   record before the cutoff (≥ 1, ≥ 5, ≥ 20 distinct condition concepts).
3. **Leakage**: of the new known cases, how many already carry a code for a near Mondo
   ancestor of the disease before the cutoff (the "parents" problem).
4. **Signal**: of the new known cases, how many have ≥ 1 and ≥ 3 distinct askable
   phenotypes before the cutoff, against the background rate among non-cases with
   records before the cutoff. Rates and the ratio only where every count behind them is
   ≥ 20.

Plus pooled rows by DisMech `category` and Mondo rare flag, and a ranked shortlist of
diseases that pass thresholds on all four.

## Non-goals

- Questions about drugs, labs, procedures, visits or demographics (conditions only).
  Lab-type phenotypes that don't map are counted as unmapped, not dropped silently.
- Matched controls. The background rate is crude (record length and age differ); it is a
  feasibility signal, not an effect size.
- The oracle, the agent baselines, the challenge rules, V10.
- Choosing the panel. The shortlist informs it.

## Anti-goals

- Any count leaving the Workbench unmasked, or a rate computed from a masked count.
- A disease list chosen by looking at outcomes in ways the challenge could not repeat on
  V10 (thresholds are fixed in the args and recorded in the run file).

## Approaches

| | approach | trade-off |
|---|---|---|
| A | two stages: local mapping coverage first, then BigQuery on the diseases that pass | coverage known today; two things to run |
| **B (chosen)** | **one Workbench script doing coverage and counts in one run** | **one command, one report; nothing learned until it runs; queries every DisMech disease** |
| C | mapping coverage only, then decide | cheapest; doesn't answer V10 yield, the likeliest killer |

Shawn picked B.

## Inputs (pinned, downloaded and cached at run time, never committed)

- **DisMech** `kb/disorders/*.yaml` at a pinned commit (`--dismech-commit`, default
  `3038dfcf845af3f865ea67513fbfe1e1aa95cc5c`, main on 2026-12-29). Per file:
  `disease_term` Mondo id, `name`, `category`, and per phenotype the `phenotype_term.term.id`
  (HP), `frequency`, `diagnostic`. Files without a usable Mondo id are counted and skipped.
- **aou-on-mondo release** `mapping-guards-v6-2026-12-29`: `aou_mondo.sssom.tsv`
  (source_exact, standard_exact) and `aou_mondo_climb.sssom.tsv` (climb), joined on
  `omop_concept_id`. These define each disease's **label codes**.
- **HPO → SNOMED**: `hp-snomed-xref.sssom.tsv` from monarch-mapping-commons at commit
  `0707f87` (sha256 checked, aou-on-mondo's `COMMONS_PIN`), with the `hp.obo` 2026-06-23
  hierarchy. *Not* the ladder's `aou_mondo_hpo.sssom.tsv`: the ladder gives a concept
  that has an exact Mondo match no HPO row, but many DisMech phenotypes (aortic aneurysm,
  seizure) are such concepts.
- **Mondo** 2026-06-02 (the repo's cached download) for descendants and ancestors.

## Definitions

- **Label codes of disease D**: codes whose Mondo label (any rung, ladder precedence as
  aou-on-mondo's `counting.COUNT_SQL`: a source-keyed link wins over standard-keyed ones)
  is D or a Mondo descendant of D. A **case** has label codes on ≥ `--min-dx-dates`
  distinct dates (default 2); **first dx** is the earliest.
- **Leak codes of D**: codes labelled with a Mondo ancestor of D at most `--leak-depth`
  steps up (default 2), excluding the root grouping classes Mondo's top two levels hold.
- **Phenotype concepts of HP:X**: SNOMED codes cross-referenced to X or an HPO
  descendant of X → OMOP concept → standard via 'Maps to' → OMOP descendants
  (`concept_ancestor`, in SQL), condition domain only, **minus D's label codes and leak
  codes** (the askable list excludes label-mapped codes in both directions, the
  literature's main exploit). A phenotype is **askable** if any concept is left.
- **Cutoff**: `--after` (default 2023-10-01, the V8 data cutoff). "Before the cutoff" is
  strictly earlier.

## Output

`<RUNS_DIR>/twentyq-feasibility/<CDR dataset>/<run>_report.md`, `_table.tsv` (per
disease, masked), `_pooled.tsv`, `_mapping.tsv` (per disease and phenotype: HP id,
frequency, askable, concept count; **no person counts**, safe to file), `_run.json` (all
args, pins, thresholds, bytes billed). Filed results follow the repo rules
(`results/twentyq-feasibility/`, YAML header, index row).

## Constraints

- Repo rules: BigQuery not Spark; lookup tables as array query parameters (the link
  tables may be large: pack them into one INT64 array as aou-on-mondo's
  `vocab.pack_links` does, copied with a provenance line); only aggregated rows into
  pandas; person ids stay in BigQuery; all counts through `cell`; nested columns flagged.
- A cost guard (`maximum_bytes_billed`, as the challenge kit does), set by an arg.
- Pure functions (DisMech parse, HPO and Mondo closures, label / leak / phenotype set
  construction, report formatting and masking) tested locally with small fixtures.

## Left to the builder

SQL layout and how many queries; whether DisMech arrives as a tarball or sparse clone;
PyYAML availability on the Workbench (add to `make deps` if missing); confirming that the
released SSSOM files already omit the curated exclusions; shortlist thresholds' defaults
(suggested: ≥ 20 new known cases with ≥ 5 concepts before the cutoff, ≥ 3 askable
frequent phenotypes); report wording.

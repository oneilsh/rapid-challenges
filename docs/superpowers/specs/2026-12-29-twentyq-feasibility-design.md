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
   of those, `known` persons (any EHR record before the cutoff); and bins of usable
   record before the cutoff (≥ 1, ≥ 5, ≥ 20 distinct concepts), per domain: conditions,
   drugs, measurements, procedures. Every yield column is given twice, for cases with ≥ 1
   and ≥ 2 distinct diagnosis dates, so the case rule can be chosen after seeing both.
3. **Head start**: of the new known cases, how many already carry a code for a Mondo
   ancestor of the disease before the cutoff (the "parents" problem: a Niemann-Pick code
   before the Niemann-Pick type C one), by the nearest such ancestor's distance: 1, 2,
   3 or more steps up. Whether the challenge allows, redacts or stratifies on these codes
   is a challenge-design decision (open); this count informs it. Often the ancestor code
   is the same diagnosis coded less specifically (ICD-10-CM has an unspecified
   Niemann-Pick code next to the type-specific ones), so a large depth-1 share would
   argue for redacting.
4. **Signal**: of the new cases with a condition record before the cutoff (`n_cond`, a
   subset of the new known cases), how many have ≥ 1 and ≥ 3 distinct askable
   phenotypes before the cutoff, against the background rate among non-cases with
   condition records before the cutoff. Rates and the ratio only where every count behind them is
   ≥ 20.

Plus pooled rows by DisMech `category` and Mondo rare flag, and a ranked shortlist of
diseases that pass thresholds on all four.

## Non-goals

- Mapping DisMech to drugs, labs or procedures (its `treatments` and `diagnosis`
  sections). The challenge will likely allow questions in those domains, evaluated on V10
  with records cut at the cutoff; a drug given before diagnosis is then legitimate
  pre-diagnosis information. This audit only measures how rich those domains are before
  the cutoff. Phenotype signal stays condition-only, and lab-type phenotypes that don't
  map are counted as unmapped, not dropped silently.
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
- **HPO → OMOP**: the expanded `aou_mondo_hpo.sssom.tsv` from the next aou-on-mondo
  release (Shawn, in progress): every available HPO mapping, with a flag marking
  concepts that have a preferred Mondo map. The audit uses all rows and reports how many
  askable phenotypes rest only on flagged concepts. HPO hierarchy: `hp.obo` 2026-06-23.
  (The current file drops concepts with an exact Mondo match, such as aortic aneurysm
  and seizure, which many DisMech phenotypes are.)
- **Mondo** 2026-06-02 (the repo's cached download) for descendants and ancestors.

## Definitions

- **Label codes of disease D**: codes whose Mondo label (any rung, ladder precedence as
  aou-on-mondo's `counting.COUNT_SQL`: a source-keyed link wins over standard-keyed ones)
  is D or a Mondo descendant of D. A **case** has label codes on ≥ 1 date; the yield
  columns are also given for ≥ 2 distinct dates. **First dx** is the earliest date
  either way.
- **Ancestor codes of D**: codes labelled with any Mondo ancestor of D, excluding the
  grouping classes in Mondo's top two levels, each tagged with its shortest distance from
  D. Counted (head start), not excluded from the phenotype concept sets.
- **Phenotype concepts of HP:X**: OMOP concepts mapped to X or an HPO descendant of X in
  the HPO SSSOM, plus their OMOP descendants (`concept_ancestor`, in SQL), condition
  domain only, **minus D's own label codes** (so the signal is not the diagnosis itself;
  for new cases those codes postdate the cutoff anyway). A phenotype is **askable** if any
  concept is left.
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
released SSSOM files already omit the curated exclusions; the flag's column name in the
expanded HPO file (take it from that release); shortlist thresholds' defaults
(suggested: ≥ 20 new known cases with ≥ 5 condition concepts before the cutoff, ≥ 3
askable frequent phenotypes); report wording.

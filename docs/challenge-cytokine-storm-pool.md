# A pooled cytokine-storm challenge: concept and All of Us feasibility

Draft, 2026-12-29. Audience: RAPID challenge planning, with Monarch as the DisMech partner.

This note does three things: it describes a challenge that integrates Monarch's
[DisMech](https://dismech.monarchinitiative.org/) with EHR data, it reports what is and
is not findable in All of Us for the diseases DisMech groups by mechanism, and it sets
out how organizers could use the submitted models' outputs to say something back about
the mechanisms themselves.

The feasibility numbers are specific to All of Us. The challenge design is not: if RAPID
lands a different EHR resource, sections 1 and 3 carry over and section 2 has to be rerun.

---

## 1. The challenge

### 1.1 Premise

Several diseases are thought to run through the same inflammatory machinery: an immune
trigger drives myeloid cells into a self-amplifying cytokine loop, which damages organs
through IL-6, IFN-γ or IL-1 depending on the disease. DisMech encodes this as reusable
*mechanism modules* that individual disorders declare conformance to.

Whether that grouping holds up in patient data is an open question, and it is the kind of
question a prediction challenge can answer as a by-product. Teams compete on two ordinary
prediction tasks over a pooled cohort of these diseases. The organizers then analyse the
submitted predictions to test DisMech's claims.

The single-disease alternative — pick one rare disease and predict its diagnosis and
outcomes — fails on counts (section 2) and does not use DisMech for anything except
choosing the disease.

### 1.2 Prediction output 1: which disease

For a patient with a new diagnosis in the holdout window, teams return a probability over
the pooled disease classes, from the record **before** the diagnosis date.

- Probabilities over all classes, not a single label. The full vector is what makes the
  organizer analyses in section 3 possible.
- A "none of these" or mimic class (sepsis, lymphoma, ordinary infection) reflects the
  real differential and stops the task from being a closed-world guess.
- Scored on multiclass metrics, plus top-k accuracy, with per-class results reported for
  classes that clear the disclosure floor.

### 1.3 Prediction output 2: what outcomes

For patients already carrying a diagnosis, teams predict a **wide panel** of outcomes over
the following twelve months, from several prediction dates per patient.

Candidate outcomes, all readable from a structured record:

| family | outcomes |
|---|---|
| disease activity | flare, remission lasting ≥ 6 months, hospitalisation for the disease |
| organ injury | acute kidney injury, liver injury, cytopenias, cardiac involvement, respiratory failure |
| care intensity | ICU admission, emergency visit, length of stay above a threshold |
| treatment | start of each targeted agent, treatment failure or switch, steroid escalation |
| laboratory trajectory | CRP, ferritin or platelets crossing a defined threshold |

A wide panel is deliberate. Six disease classes give a thin target for the output-level
analyses in section 3; thirty outcomes across the pool give a rich one. **Treatment
failure is the most valuable single outcome**, because refractory disease is where the
mechanistic unknowns live.

### 1.4 Held-out data

Split by **time**, not by disease: train on the current CDR release, score on diagnoses
and events that appear in the next one. Splitting by disease was considered and rejected —
it is hard to construct cleanly, and holding out whole diseases makes the multiclass task
incoherent.

Scoring runs in the organizers' workspace against derived tables, not the raw CDR, so a
submission cannot read anything the organizers did not hand it. This matters for the
ablation and genetic analyses in section 3.

---

## 2. All of Us feasibility, by mechanism module

### 2.1 How to read these tables

**Source.** [aou-on-mondo dashboard](https://oneilsh.github.io/aou-on-mondo/)
(`dashboard/mondo_usage.json`), All of Us CDR v9 queried 2026-12-29, Mondo 2026-06-02,
OMOP vocabulary v5.0 30-AUG-24, guards-v6. Module membership is from DisMech at commit
`3038dfcf845af3f865ea67513fbfe1e1aa95cc5c`, taken from the `conforms_to` fields in
`kb/disorders/*.yaml`.

**What a count is.** Distinct participants with a `condition_occurrence` row attributed to
the *most specific* mapped Mondo term reachable. **own** counts people whose most specific
term is this one; **subtree** adds its Mondo descendants. Counts are rounded and cells
below 20 are suppressed, so small numbers are approximate and `<20` means 1–19.

**Three kinds of empty**, distinguished throughout:

| marker | meaning |
|---|---|
| **unmapped** | No OMOP code reaches this Mondo term. The disease is invisible in All of Us EHR data, whatever its true prevalence. |
| **0** | The term has codes, but no participant carries them. |
| **<20** | Below the disclosure floor. |

**These are prevalent counts.** Both tasks need more than prevalence: task 1 needs *new*
diagnoses in the holdout window, task 2 needs prevalent patients with follow-up. As a rough
guide, a release interval of roughly fourteen months yields new diagnoses on the order of
5–15% of the prevalent count. The `twentyq-feasibility` audit in this repo measures the
new-diagnosis yield directly and should replace that guess.

### 2.2 Module: `il6_hypercytokinemia`

The IL-6 axis proper: sustained IL-6 oversupply, gp130 engagement, JAK-STAT3 activation in
responder cells, hepatic acute-phase reprogramming, B-lineage differentiation.

| disorder | Mondo | AoU participants | nodes it conforms to |
|---|---|---:|---|
| cytokine release syndrome | MONDO:0600008 | 230 | (via the storm module; see 2.4) |
| Takayasu arteritis | MONDO:0017991 | 170 | sustained IL-6 oversupply |
| adult-onset Still disease | MONDO:0019355 | 80 | gp130 receptor complex engagement |
| idiopathic multicentric Castleman disease | MONDO:0035838 | **unmapped** | 4 nodes: IL-6 oversupply, JAK-STAT3, hepatic acute phase, B-lineage |
| HHV-8-associated multicentric Castleman disease | *none* | **no Mondo id in the DisMech file** | 4 nodes, as above |

**Findings.**

- The module's two most fully annotated members are the two that cannot be reached:
  iMCD is unmapped, and the HHV-8 entry has no `disease_term` at all.
- Of what remains, only Takayasu arteritis and adult-onset Still disease are
  chronic diseases with follow-up, totalling about 250 participants.
- Adult-onset Still disease also conforms to the NLRP3 module (2.5), so it straddles the
  IL-1 / IL-6 boundary the challenge is testing. That makes it the most informative single
  member despite its size.

### 2.3 The Castleman branch in detail

Castleman disease is the clinical motivation most often proposed for this area, so it
deserves its own table.

| term | Mondo | own | subtree | status |
|---|---|---:|---:|---|
| Castleman disease (umbrella) | MONDO:0015564 | 60 | 60 | reported |
| multicentric Castleman disease | MONDO:0019754 | — | — | **unmapped** |
| idiopathic multicentric Castleman disease | MONDO:0035838 | — | — | **unmapped** |
| unicentric Castleman disease | MONDO:0019753 | — | — | **unmapped** |
| Castleman-Kojima disease (TAFRO) | MONDO:0018702 | — | — | **unmapped** |
| pediatric Castleman disease | MONDO:0019752 | — | — | **unmapped** |

**Every subtype is unmapped.** The only Castleman codes in the entire OMOP mapping are
ICD-10-CM D47.Z2 (30 participants) and SNOMED 207036003 (10), both resolving to the
umbrella term. All 60 participants sit on the umbrella and the subtree adds nobody.

**Consequences for any Castleman-centred design.**

1. **The cohort is 60 people**, and new diagnoses per release will be in the single digits.
2. **Subtypes cannot be separated by code.** Idiopathic, unicentric and HHV-8-associated
   disease are clinically and mechanistically different, are treated differently, and are
   indistinguishable in the structured record.
3. **A "find the patients" task is circular or expensive.** If the chart-confirmed answer
   key is built by reviewing charts that carry D47.Z2, the task is recovering that code.
   Finding uncoded patients means reviewing a sample of uncoded suspects, which is costly
   and yields very few cases.

Castleman works as the *motivating story* for a pooled challenge. It does not work as the
challenge's cohort in All of Us.

### 2.4 Module: `cytokine_storm_hyperinflammation`

The acute systemic storm: an uncontrolled trigger, unrestrained myeloid cytokine
amplification, IL-6-driven storm, endothelial activation and capillary leak, shock and
multiorgan dysfunction.

| disorder | Mondo | AoU participants | nodes it conforms to |
|---|---|---:|---|
| cytokine release syndrome | MONDO:0600008 | 230 | all four: trigger, myeloid amplification, endothelial leak, shock |
| hemophagocytic lymphohistiocytosis | MONDO:0015541 (hereditary) | **<20** | trigger only |
| idiopathic multicentric Castleman disease | MONDO:0035838 | **unmapped** | endothelial activation and capillary leak |
| Lujo hemorrhagic fever | MONDO:0017872 | **0** | IL-6-driven systemic cytokine storm |

**Findings.**

- **The module states a falsifiable prediction.** Its own description says HLH "conforms at
  the trigger only", because "its amplification runs through IFN-gamma, which is why the
  agent approved for primary HLH is anti-IFN-gamma (emapalumab) rather than an IL-6-axis
  drug", and that an IFN-γ arm "would be a separate module". So DisMech predicts HLH should
  diverge from the IL-6 diseases downstream despite sharing a trigger. Section 3.1 tests
  exactly this.
- **DisMech points at the wrong HLH term for EHR work.** It uses hereditary HLH
  (MONDO:0015541, fewer than 20 participants). The term All of Us codes actually reach is
  the umbrella, hemophagocytic syndrome (MONDO:0015540): 160 own, 190 with subtree.
  Secondary HLH (MONDO:0015542) — the adult form of interest — is **unmapped**.
- **Cytokine release syndrome is the strongest member** at 230 participants, and uniquely
  has a datable index event (CAR-T or bispecific infusion). Its numbers should also be
  growing fastest as cellular therapy spreads.
- **Macrophage activation syndrome has no DisMech entry at all.** It is named in the
  module's notes as a trigger substitution but has no disorder file.

### 2.5 Module: `nlrp3_inflammasome_activation` (the IL-1 arm)

DisMech names this as the IL-1 arm of the same storm, deliberately kept separate from the
IL-6 module. It is the natural contrast group.

| disorder | Mondo | AoU participants |
|---|---|---:|
| ischemic stroke | MONDO:1060198 | 53,920 |
| contact dermatitis | MONDO:0005480 | 51,460 |
| multiple sclerosis | MONDO:0005301 | 9,040 |
| scorpion envenomation | MONDO:0018755 | 310 |
| adult-onset Still disease | MONDO:0019355 | 80 |
| silicosis | MONDO:0005960 | 40 |
| post-traumatic epilepsy | MONDO:0043264 | 20 |
| Muckle-Wells syndrome | MONDO:0008633 | **0** |
| silicotuberculosis | MONDO:0021804 | **0** |
| familial cold autoinflammatory syndrome | MONDO:0018768 | **unmapped** |
| inflammatory bowel disease 30 | MONDO:0033643 | **unmapped** |
| NLRP1-associated autoinflammation with arthritis and dyskeratosis | MONDO:0060457 | **unmapped** |

**Finding: this is not the IL-1 disease set a clinician would recognise.** It is dominated
by diseases where NLRP3 is one contributing mechanism among many (stroke, contact
dermatitis, MS) rather than the autoinflammatory syndromes defined by IL-1 biology. The
cryopyrin-associated syndromes that *are* here — Muckle-Wells, familial cold
autoinflammatory syndrome — have no participants at all.

An IL-1 contrast arm therefore has to be assembled by hand rather than taken from module
membership. Candidates, with counts:

| disease | Mondo | AoU participants | status |
|---|---|---:|---|
| familial Mediterranean fever | MONDO:0018088 | 110 | reported |
| Kawasaki disease | MONDO:0012727 | 90 | reported |
| Schnitzler syndrome | MONDO:0018304 | 10 | **<20** |
| TNF receptor-associated periodic syndrome | MONDO:0007727 | 0 | **0** |

At roughly 200 participants in total, a monogenic IL-1 contrast arm is not viable in
All of Us.

### 2.6 Diseases with no module annotation

**None of the following carries a `conforms_to` field in DisMech**, despite being the
diseases for which IL-6 blockade is actually licensed or routine:

| disease | Mondo | own | subtree |
|---|---|---:|---:|
| rheumatoid arthritis | MONDO:0008383 | 36,590 | 48,090 |
| polymyalgia rheumatica | MONDO:0019735 | 3,690 | 3,690 |
| juvenile idiopathic arthritis | MONDO:0011429 | 1,220 | 1,970 |
| giant cell arteritis | MONDO:0008538 | 1,740 | 1,750 |

This is the central tension. **DisMech's module annotation and All of Us coverage are
close to inverted**: the diseases DisMech annotates most carefully are the ones with no
patients, and the diseases with tens of thousands of patients carry no mechanism
annotation at all.

That is a finding worth reporting, not just an obstacle. It is also a concrete
contribution the challenge could make back to Monarch: annotating the tocilizumab-indicated
diseases against the IL-6 module.

### 2.7 Trigger comparators

| disease | Mondo | own | subtree | status |
|---|---|---:|---:|---|
| bacterial infectious disease with sepsis | MONDO:0005229 | 21,360 | 21,750 | reported |
| sepsis (the term DisMech's `Sepsis.yaml` uses) | MONDO:1040015 | — | — | **unmapped** |

DisMech's storm module names sepsis as its canonical trigger substitution, but
`Sepsis.yaml` conforms only to `thrombogenesis`, and the Mondo term it carries is one that
no OMOP code reaches.

### 2.8 Broad comparator bench

None of these are module conformers. They are included to give the multiclass task
discriminant power and the outcome task volume.

| disease | Mondo | own | subtree |
|---|---|---:|---:|
| systemic lupus erythematosus | MONDO:0007915 | 12,700 | 12,700 |
| Sjögren syndrome | MONDO:0010030 | 12,120 | 12,120 |
| sarcoidosis | MONDO:0019338 | 5,560 | 7,870 |
| psoriatic arthritis | MONDO:0011849 | 6,080 | 6,090 |
| hidradenitis suppurativa | MONDO:0006559 | 4,310 | 4,310 |
| ankylosing spondylitis | MONDO:0005306 | 3,660 | 3,680 |
| systemic sclerosis | MONDO:0005100 | 2,070 | 2,690 |
| antiphospholipid syndrome | MONDO:8000010 | 2,570 | 2,590 |
| dermatomyositis | MONDO:0016367 | 1,020 | 1,370 |
| granulomatosis with polyangiitis | MONDO:0012105 | 900 | 1,040 |
| secondary mast cell activation syndrome | MONDO:0100006 | 670 | 670 |
| IgG4-related mesenteritis | MONDO:0016544 | 580 | 580 |
| Behçet disease | MONDO:0007191 | 450 | 450 |
| polyarteritis nodosa | MONDO:0019170 | 300 | 310 |
| eosinophilic granulomatosis with polyangiitis | MONDO:0015943 | 140 | 140 |
| microscopic polyangiitis | MONDO:0019124 | 130 | 130 |
| primary myelofibrosis | MONDO:0009692 | 120 | 120 |
| AA amyloidosis | MONDO:0019439 | 40 | 40 |
| Erdheim-Chester disease | MONDO:0018153 | 10 | **<20** |
| POEMS syndrome | MONDO:0017364 | 10 | **<20** |

Multiple sclerosis (9,040) is worth keeping as a **discriminant control**: inflammatory and
well coded, but not an IL-6 storm, and IL-6 blockade does not treat it. A model whose
"IL-6-likeness" fires on MS is measuring inflammation in general.

### 2.9 What is viable

| arm | participants | verdict |
|---|---:|---|
| DisMech IL-6 / storm core (CRS, hemophagocytic syndrome, Takayasu, Still, Castleman) | ≈ 730 | Too small to score as a standalone cohort; viable as minority classes and as outcome-task contributors |
| Monogenic IL-1 contrast | ≈ 200 | Not viable |
| IL-6-responsive bench (RA, PMR, JIA, GCA) | ≈ 55,000 | Viable for both tasks |
| Broad comparator bench | ≈ 60,000 | Viable |

**The split that falls out of this.** The two tasks have different data requirements, and
that resolves the size problem:

- **Task 1 (which disease)** needs *new* diagnoses, so the rare core contributes only a
  handful per release. Run it over the large diseases, with the rare ones present as
  minority classes that the confusion-matrix analysis can still use.
- **Task 2 (outcomes)** needs *prevalent* patients with follow-up, which the rare core has.
  All 730 can contribute events. This is where the rare diseases genuinely participate.

### 2.10 Defects to report upstream to Monarch

Found while assembling this, and useful to DisMech independently of the challenge:

1. `Sepsis.yaml` carries MONDO:1040015, a term no OMOP code reaches. The codeable term is
   MONDO:0005229 (21,750 All of Us participants).
2. `HHV-8-Associated_Multicentric_Castleman_Disease.yaml` has no `disease_term`, so it
   cannot be linked to any data. It is one of 73 such files at this commit.
3. The HLH entry points at hereditary HLH (MONDO:0015541) rather than the umbrella
   hemophagocytic syndrome (MONDO:0015540), which is the term EHR coding reaches.
4. Macrophage activation syndrome is named in the storm module's notes but has no entry.
5. The NLRP3 module omits the autoinflammatory syndromes most associated with IL-1 biology
   (FMF, TRAPS, Schnitzler) while including stroke and contact dermatitis.
6. The tocilizumab-indicated diseases (RA, PMR, GCA, JIA) carry no module annotation.

---

## 3. Using model outputs to inform or validate DisMech

Everything in this section is **organizer analysis after scoring**. It needs no extra work
from teams beyond the submission format in section 1, and it is invisible to the
leaderboard. The inputs are the predictions, the patient list, and the organizers' own
hold on those patients' labs, drugs, genotypes and outcomes.

All of it is observational and hypothesis-generating. None of it demonstrates a mechanism.
Framed as *what the crowd learned, what it missed, and how that compares with what DisMech
claims*, it is a defensible contribution; framed as mechanism discovery, it is not.

### 3.1 Confusion structure against module overlap

**The analysis.** Build a soft confusion matrix: for each true disease, the mean predicted
probability assigned to every class. Separately, build a disease × disease matrix of
DisMech mechanism-node overlap. Test whether the two agree (rank correlation or a Mantel
test), and compare the trees produced by clustering each.

**What it can show.** Whether diseases that DisMech groups by mechanism actually look alike
in patient records. The sharpest single test available is the storm module's own claim that
HLH diverges from the IL-6 diseases despite sharing a trigger (2.4).

**Caveats.** Use mean probabilities, not counts — a count matrix over rare diseases is
almost entirely suppressed cells. Suppress rows below 20 patients. Averaging across teams
steadies the estimate.

**Confounding to separate out.** Diseases are also confused because they share workups and
drugs, not only biology. Run an organizer baseline restricted to laboratory features: its
confusion matrix is closer to physiology, and the gap between it and the full-feature
matrices is itself interesting.

**This is the recommended primary analysis.** It falls directly out of task 1 with no
additional submission requirements.

### 3.2 Surrogate models on mechanism axes

**The analysis.** Define a handful of axes from DisMech's mechanism nodes, each a set of
routine measurements:

| axis | readouts |
|---|---|
| IL-6 / acute phase | CRP, fibrinogen (up), albumin (down), polyclonal IgG, platelets |
| IFN-γ / macrophage activation | ferritin (very high), triglycerides (up), fibrinogen (down), cytopenias, soluble IL-2R where measured |
| VEGF / vascular leak | anasarca, effusion and edema codes, thrombocytopenia |
| mTOR / refractory | failure of IL-6 blockade, response to sirolimus |

Then fit a sparse interpretable model (L1 logistic regression or a GAM) predicting each
team's outputs from those axes. Report, per team, how much of its predictions the axes
explain and which axes carry the weight.

**What it can show.** Whether independent teams converge on the same physiological signals,
and whether those signals differ by disease in the way DisMech's modules predict.

**Caveats.** It explains the predictions, not the truth. Correlated labs blur attribution
between axes. Whether a test was ordered at all encodes clinician suspicion, so models
partly learn who was worried about what.

**Practical support.** Ship these axes as a pre-made derived table — long format, one row
per person, date, axis and value, each tagged with its DisMech node, plus rolling
summaries. That lowers the barrier and makes the DisMech link concrete without mandating
anything.

### 3.3 Residual analysis: what the crowd missed

**The analysis.** Take the ensemble prediction across teams and find the events it failed
to anticipate — flares nobody saw coming, organ injury with no warning. Then ask what
those misses have in common in mechanism terms.

**What it can show.** This is the most direct route to the actual unknowns. If the missed
flares are the ones without a CRP rise, those are IL-6-independent events, which is
evidence bearing on DisMech's hypothesis that something else drives refractory disease. The
same logic applies to the outcomes DisMech links to nothing — in the iMCD entry,
thrombocytopenia, kidney injury and marrow fibrosis all sit in a box with no incoming edge.
An outcome the crowd predicts well has upstream signal in the record; one it misses does
not.

**Caveats.** "Unpredictable" conflates genuinely stochastic events with events whose
predictors are not recorded.

### 3.4 Factor analysis and endotypes

**The analysis.** Stack predictions into a patients × teams matrix (× classes for task 1)
and factor it. Examine whether the leading factors align with the mechanism axes.

**What it can show.** Whether data-driven endotypes exist, which DisMech explicitly lists
as an open hypothesis for Castleman disease. A negative result is informative too: if the
factors track the existing clinical labels exactly, the current nosology already captures
what the data holds.

### 3.5 Mixed membership: patients between diseases

**The analysis.** Each patient's mean predicted probability vector places them on a
simplex. Cluster on it, then describe the clusters using the organizers' own data: labs,
treatment response, genotype, outcomes.

**What it can show.** Whether patients the crowd places "between" two diseases behave
differently — flare more, respond differently to IL-6 blockade. This is the
patient-level version of 3.1 and speaks to contested boundaries such as TAFRO versus
macrophage activation syndrome.

### 3.6 Reliance testing (organizer-run ablation)

**The analysis.** At scoring time, run each submission twice: once normally, once with the
mechanism tables shuffled across patients within each date. Report the score drop.

**What it can show.** How much each model relies on the mechanism features, measured
identically for every team and for any architecture.

**Why not ask teams for feature importances.** Gain, SHAP and permutation importance are
not comparable across teams, and self-reported numbers are easy to flatter. Organizer-run
ablation is the enforceable version.

**Caveat, and a design requirement.** If a team rebuilds the same labs from the raw CDR,
shuffling the provided table removes nothing. This measures *reliance on the provided
tables*, and is only tight if holdout scoring hands submissions derived tables rather than
CDR access (section 1.4).

### 3.7 Genetic validation (optional)

**The analysis.** If run on All of Us, hold genotypes out of the modelling entirely and use
them only at analysis time. Teams score a population sample at a fixed date, producing a
continuous "disease-likeness" trait defined for everyone, not just cases. Then test:

- **IL6R p.Asp358Ala (rs2228145)**, which proxies reduced IL-6 signalling: does it lower
  IL-6-disease likeness and flare propensity while leaving IFN-γ-disease likeness alone?
- **Pathway polygenic scores** built from DisMech's gene annotations per mechanism node,
  tested against each disease-likeness score.
- **Rare-variant burden** in each node's gene set, at gene-set level only.

**What it can show.** Genetic support, from population data, for DisMech's grouping of
diseases by pathway. Because the trait is defined for the whole cohort, power comes from
the cohort size rather than the case count — which is the only way these rare diseases get
genetic power at all.

**Caveats, and they are serious.**

1. Models must never see genotype. Only holdout scoring on derived tables enforces this.
2. A GWAS on an EHR-derived score partly maps healthcare utilisation. Adjust for record
   density, site and ancestry components, and run a utilisation-only null model.
3. Treating predicted labels as truth produces spurious associations; use a method such as
   POP-GWAS that combines predictions with the confirmed labels available in the holdout.
4. Pre-register the targeted tests before the holdout release.
5. Report gene-set burden, not per-variant carrier counts, to stay above the disclosure
   floor.

**Recommendation:** treat this as a stretch analysis contingent on a genotyped cohort, not
as a load-bearing part of the design.

### 3.8 Summary of what each analysis buys

| analysis | extra burden on teams | what it can claim |
|---|---|---|
| 3.1 confusion vs module overlap | none | Whether DisMech's mechanism grouping is visible in patient data |
| 3.2 surrogate models | none (helped by a provided table) | Which physiological signals the crowd converged on, per disease |
| 3.3 residual analysis | none | Where current mechanistic knowledge runs out |
| 3.4 factor analysis | probabilities, several dates | Whether data-driven endotypes exist |
| 3.5 mixed membership | probabilities | Where disease boundaries actually fall |
| 3.6 reliance ablation | none (organizer-run) | How much models depend on mechanism features |
| 3.7 genetics | one population-wide scoring pass | Genetic support for pathway grouping |

Analyses 3.1 through 3.6 require only that submissions return **calibrated probabilities
over all classes and outcomes, at multiple dates per patient**. That single format decision
is what makes the mechanism work possible, and it should be fixed before the submission
spec is written.

---

## 4. Open decisions

1. **Does the pool include Castleman disease at all?** It is the strongest motivating
   story and has 60 participants. Including it as a minority class costs little; leading
   with it as the cohort is not defensible on these numbers.
2. **Is the mechanism analysis scored or reported?** Reported, as organizer analysis, is
   recommended: scoring a mechanism track means defining and policing it, and the
   bottleneck designs that would make it enforceable are not verifiable from a submission.
3. **Which outcomes make the panel**, and which are reliably ascertainable rather than
   artefacts of scheduled care (siltuximab and tocilizumab are given on planned cycles, so
   "treatment change" is partly a calendar).
4. **Does All of Us host this at all?** Section 2 says the rare core is thin there. A
   future RAPID dataset with deeper rare-disease coverage would change the arithmetic but
   not the design.
5. **Should the challenge contribute module annotations back to DisMech** for the
   tocilizumab-indicated diseases (2.6), as an explicit deliverable to Monarch?

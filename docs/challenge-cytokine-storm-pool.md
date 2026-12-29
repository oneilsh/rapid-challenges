# A pooled cytokine-storm challenge: concept, All of Us feasibility, and a DisMech curation worklist

Draft, 2026-12-29. Audience: RAPID challenge planning, with Monarch as the DisMech partner.

This note does three things: it describes a challenge that integrates Monarch's
[DisMech](https://dismech.monarchinitiative.org/) with EHR data, it reports what is and
is not findable in All of Us for the diseases that belong to each shared mechanism, and
it sets out how organizers could use the submitted models' outputs to say something back
about the mechanisms themselves.

The disease panels in section 2 are **unions**: the diseases DisMech already annotates to
a module, plus the diseases that belong there on clinical grounds and are not yet
annotated. Each row carries an action, so section 2 doubles as the worklist for a DisMech
pull request (collected in 2.9).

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

## 2. Mechanism panels: membership, All of Us feasibility, and curation actions

### 2.1 How to read these tables

**Sources.** Counts from the [aou-on-mondo dashboard](https://oneilsh.github.io/aou-on-mondo/)
(`dashboard/mondo_usage.json`), All of Us CDR v9 queried 2026-12-29, Mondo 2026-06-02,
OMOP vocabulary v5.0 30-AUG-24, guards-v6. DisMech membership from the `conforms_to`
fields in `kb/disorders/*.yaml` at commit `3038dfcf845af3f865ea67513fbfe1e1aa95cc5c`.

**Panel membership.** Each table is the union of (a) disorders DisMech already annotates
to that module and (b) disorders that belong there clinically — in practice, the diseases
for which the module's target pathway is drugged in routine care. The **DisMech** column
says which.

**AoU column.** Distinct participants with a `condition_occurrence` row attributed to the
most specific mapped Mondo term reachable, including that term's Mondo descendants.
Counts are rounded and cells below 20 are suppressed, so small numbers are approximate.

| marker | meaning |
|---|---|
| **unmapped** | No OMOP code reaches this Mondo term. Invisible in All of Us EHR data whatever its true prevalence. |
| **0** | The term has codes, but no participant carries them. |
| **<20** | Below the disclosure floor. |

**DisMech column.**

| value | meaning |
|---|---|
| conforms | The entry declares conformance to this module |
| conforms (other) | The entry exists and conforms to other modules, but not this one |
| entry, no link | An entry exists and declares no module conformance at all |
| no entry | No DisMech disorder file carries this Mondo term |

**These are prevalent counts.** Task 1 needs *new* diagnoses in the holdout window; task 2
needs prevalent patients with follow-up. As a rough guide, a release interval of roughly
fourteen months yields new diagnoses on the order of 5–15% of the prevalent count. The
`twentyq-feasibility` audit in this repo measures the new-diagnosis yield directly and
should replace that guess.

### 2.2 IL-6 axis — `il6_hypercytokinemia`

Sustained IL-6 oversupply, gp130 engagement, JAK-STAT3 activation, hepatic acute-phase
reprogramming, B-lineage differentiation. The clinical membership test used here: an
IL-6 or IL-6R blocker (tocilizumab, sarilumab, siltuximab, satralizumab) is licensed or
routine.

| disease | Mondo | AoU | DisMech | action |
|---|---|---:|---|---|
| rheumatoid arthritis | MONDO:0008383 | 48,090 | entry, no link | **add conformance** — tocilizumab and sarilumab both licensed |
| COVID-19 | MONDO:0100096 | 66,290 | conforms (other) | **add conformance** for the severe/hyperinflammatory phase — tocilizumab licensed; entry currently carries only antiviral modules |
| polymyalgia rheumatica | MONDO:0019735 | 3,690 | entry, no link | **add conformance** — sarilumab licensed 2023 |
| systemic sclerosis | MONDO:0005100 | 2,690 | entry, no link | **add conformance** — tocilizumab licensed for SSc-ILD |
| juvenile idiopathic arthritis | MONDO:0011429 | 1,970 | entry, no link | **add conformance** — tocilizumab licensed; see systemic-onset subtype below |
| giant cell arteritis | MONDO:0008538 | 1,750 | entry, no link | **add conformance** — tocilizumab licensed |
| neuromyelitis optica spectrum disorder | MONDO:0019100 | 360 | entry, no link | **add conformance** — satralizumab (anti-IL-6R) licensed |
| cytokine release syndrome | MONDO:0600008 | 230 | conforms (other) | **add conformance** — tocilizumab is the licensed treatment; currently only on the storm module |
| Takayasu arteritis | MONDO:0017991 | 170 | conforms | none |
| systemic-onset juvenile idiopathic arthritis | MONDO:0019434 | 130 | no entry | **create entry** — the JIA subtype that is actually IL-6/IL-1 driven |
| adult-onset Still disease | MONDO:0019355 | 80 | conforms | none — also conforms to NLRP3 (2.4), which is correct |
| Castleman disease (umbrella) | MONDO:0015564 | 60 | no entry | **create entry** — this is the only codeable Castleman term (2.3) |
| idiopathic multicentric Castleman disease | MONDO:0035838 | **unmapped** | conforms | mapping work, not curation (2.3) |
| HHV-8-associated multicentric Castleman disease | *none* | — | conforms | **fix: no `disease_term`** in the file |

**Findings.**

- **Annotation and data coverage are close to inverted.** Every disease above 1,000
  participants carries no IL-6 module link; the two best-annotated members (iMCD and the
  HHV-8 entry) cannot be reached in the data at all.
- Takayasu arteritis and adult-onset Still disease are the only annotated members that are
  both chronic and findable, totalling about 250 participants.
- Adult-onset Still disease conforms to both this module and NLRP3, so it straddles the
  IL-1 / IL-6 boundary the challenge is testing. That makes it the most informative single
  member despite its size.
- Adding the six "add conformance" rows would take this module from ~250 findable
  participants to over 55,000.

### 2.3 The Castleman branch in detail

Castleman disease is the clinical motivation most often proposed for this area, so it
deserves its own table.

| term | Mondo | own | subtree | DisMech | status |
|---|---|---:|---:|---|---|
| Castleman disease (umbrella) | MONDO:0015564 | 60 | 60 | no entry | the only codeable term |
| multicentric Castleman disease | MONDO:0019754 | — | — | no entry | **unmapped** |
| idiopathic multicentric Castleman disease | MONDO:0035838 | — | — | conforms | **unmapped** |
| unicentric Castleman disease | MONDO:0019753 | — | — | no entry | **unmapped** |
| Castleman-Kojima disease (TAFRO) | MONDO:0018702 | — | — | no entry | **unmapped** |
| pediatric Castleman disease | MONDO:0019752 | — | — | no entry | **unmapped** |

**Every subtype is unmapped.** The only Castleman codes in the entire OMOP mapping are
ICD-10-CM D47.Z2 (30 participants) and SNOMED 207036003 (10), both resolving to the
umbrella term. All 60 participants sit on the umbrella and the subtree adds nobody.
DisMech, conversely, has entries only for the subtypes and none for the umbrella.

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

### 2.4 Acute cytokine storm — `cytokine_storm_hyperinflammation`

An uncontrolled trigger, unrestrained myeloid cytokine amplification, IL-6-driven storm,
endothelial activation and capillary leak, shock and multiorgan dysfunction. Clinical
membership test: an acute, systemic, life-threatening hyperinflammatory state.

| disease | Mondo | AoU | DisMech | action |
|---|---|---:|---|---|
| COVID-19 | MONDO:0100096 | 66,290 | conforms (other) | **add conformance** — severe phase; the module's notes already name "severe viral pneumonitis" as a trigger substitution |
| bacterial infectious disease with sepsis | MONDO:0005229 | 21,750 | no entry | **retarget the Sepsis entry here** (see next row) |
| sepsis — the term `Sepsis.yaml` carries | MONDO:1040015 | **unmapped** | conforms (other) | **fix the Mondo term, then add conformance** — the module names sepsis as its canonical trigger, but the entry conforms only to `thrombogenesis` and its term is unreachable |
| cytokine release syndrome | MONDO:0600008 | 230 | conforms | none — the only fully annotated member (all four nodes) |
| acute graft-versus-host disease | MONDO:0020546 | 230 | no entry | **create entry** — a classic trigger substitution |
| hemophagocytic syndrome (umbrella) | MONDO:0015540 | 190 | no entry | **create entry or retarget** — this is the term EHR coding reaches |
| macrophage activation syndrome | MONDO:0015545 | 20 | no entry | **create entry** — named in the module's notes as a trigger substitution but has no file |
| hereditary HLH | MONDO:0015541 | **<20** | conforms | the entry points here; see 2.6 |
| Lujo hemorrhagic fever | MONDO:0017872 | **0** | conforms | none — correctly annotated, simply absent from the cohort |
| Castleman-Kojima disease (TAFRO) | MONDO:0018702 | **unmapped** | no entry | **create entry** — the acute Castleman variant that behaves like a storm |
| secondary HLH | MONDO:0015542 | **unmapped** | no entry | mapping work; the adult form of interest |
| idiopathic multicentric Castleman disease | MONDO:0035838 | **unmapped** | conforms | mapping work (2.3) |

**Findings.**

- **The module states a falsifiable prediction.** Its own description says HLH "conforms at
  the trigger only", because "its amplification runs through IFN-gamma, which is why the
  agent approved for primary HLH is anti-IFN-gamma (emapalumab) rather than an IL-6-axis
  drug", and that an IFN-γ arm "would be a separate module". Section 3.1 tests exactly
  this, and section 2.6 is that missing module.
- **DisMech points at the wrong HLH term for EHR work:** hereditary HLH (fewer than 20
  participants) rather than the umbrella (190). Secondary HLH, the adult form, is unmapped.
- **Cytokine release syndrome is the strongest member** at 230 participants, and uniquely
  has a datable index event (CAR-T or bispecific infusion). Its numbers should be growing
  fastest as cellular therapy spreads.
- Fixing the sepsis term alone would give this module its highest-volume member by two
  orders of magnitude.

### 2.5 IL-1 arm — `nlrp3_inflammasome_activation`

DisMech names this as the IL-1 arm of the same storm, deliberately kept separate from the
IL-6 module. Clinical membership test: an IL-1 blocker (anakinra, canakinumab,
rilonacept) is licensed or routine.

| disease | Mondo | AoU | DisMech | action |
|---|---|---:|---|---|
| gout | MONDO:0005393 | 42,180 | conforms (other) | none — correctly on its own `gout_urate_crystal_inflammation` module |
| pericarditis | MONDO:0005904 | 4,000 | conforms (other) | **add conformance** — currently only `fibrotic_response`; rilonacept and anakinra are licensed for the recurrent form |
| Behçet disease | MONDO:0007191 | 450 | entry, no link | **add conformance** — anakinra and canakinumab used |
| chronic recurrent multifocal osteomyelitis | MONDO:0009813 | 450 | entry, no link | **add conformance** — IL-1 blockade used |
| familial Mediterranean fever | MONDO:0018088 | 110 | entry, no link | **add conformance** — canakinumab licensed; the archetypal IL-1 autoinflammatory disease |
| adult-onset Still disease | MONDO:0019355 | 80 | conforms | none |
| cryopyrin-associated periodic syndrome (umbrella) | MONDO:0016168 | 40 | no entry | **create entry** — canakinumab licensed; the umbrella term EHR coding reaches |
| PFAPA syndrome | MONDO:0018540 | 20 | no entry | **create entry** |
| idiopathic recurrent pericarditis | MONDO:0016662 | 20 | no entry | **create entry** — rilonacept licensed specifically for this |
| Schnitzler syndrome | MONDO:0018304 | **<20** | entry, no link | **add conformance** — anakinra is first-line |
| familial cold autoinflammatory syndrome 1 | MONDO:0007349 | **<20** | no entry | **retarget** — this is the codeable FCAS term (see next row) |
| familial cold autoinflammatory syndrome — the term DisMech carries | MONDO:0018768 | **unmapped** | conforms | **fix the Mondo term** |
| Muckle-Wells syndrome | MONDO:0008633 | **0** | conforms | none |
| CINCA / NOMID syndrome | MONDO:0011776 | **0** | entry, no link | **add conformance** — the third CAPS phenotype, and its siblings are already annotated |
| TNF receptor-associated periodic syndrome | MONDO:0007727 | **0** | entry, no link | **add conformance**, with the caveat that TRAPS is TNF-driven rather than strictly NLRP3 |

**Findings.**

- **DisMech's current NLRP3 membership is not the IL-1 disease set a clinician would
  recognise.** Beyond adult-onset Still disease and the two CAPS entries, its other
  conformers are ischemic stroke (53,920), contact dermatitis (51,460), multiple sclerosis
  (9,040), scorpion envenomation (310), silicosis (40), post-traumatic epilepsy (20) and
  silicotuberculosis (0) — diseases where NLRP3 is one contributing mechanism among many
  rather than the defining one. Those rows are omitted from the table above because they
  are not candidates for this challenge's pool; they are listed here for completeness.
- **The monogenic IL-1 syndromes are all tiny in All of Us.** FMF (110), CAPS (40), PFAPA
  (20), Schnitzler (<20), TRAPS (0), Muckle-Wells (0), CINCA (0) total roughly 200
  participants. A monogenic IL-1 contrast arm is not viable here.
- A viable IL-1 contrast arm would have to be built from the larger acquired diseases —
  pericarditis (4,000), Behçet (450), CRMO (450) — with gout (42,180) as a high-volume
  anchor on its own crystal module.

### 2.6 IFN-γ arm — the module DisMech says should exist

The storm module's own text argues that IFN-γ amplification "would be a separate module
rather than a widening of this one". That module does not exist, so there is nothing for
these diseases to conform to.

| disease | Mondo | AoU | DisMech | action |
|---|---|---:|---|---|
| hemophagocytic syndrome (umbrella) | MONDO:0015540 | 190 | no entry | **create module + entry** |
| macrophage activation syndrome | MONDO:0015545 | 20 | no entry | **create module + entry** |
| hereditary HLH | MONDO:0015541 | **<20** | conforms to storm (trigger only) | **add conformance** to the new module |
| secondary HLH | MONDO:0015542 | **unmapped** | no entry | mapping work; the adult form of interest |

**This is the highest-value curation item in the note.** The IFN-γ arm is the explicit
contrast that makes the whole challenge interpretable: it is the one case where DisMech
commits in advance to two diseases sharing a trigger but diverging downstream. Without the
module, the prediction in 2.4 has no structured representation to test against.

It is also the most data-starved arm, at roughly 210 findable participants.

### 2.7 Broad comparator bench

Not module conformers and not proposed as such. Included to give the multiclass task
discriminant power and the outcome task volume.

| disease | Mondo | own | subtree |
|---|---|---:|---:|
| systemic lupus erythematosus | MONDO:0007915 | 12,700 | 12,700 |
| Sjögren syndrome | MONDO:0010030 | 12,120 | 12,120 |
| multiple sclerosis | MONDO:0005301 | 8,750 | 9,040 |
| sarcoidosis | MONDO:0019338 | 5,560 | 7,870 |
| psoriatic arthritis | MONDO:0011849 | 6,080 | 6,090 |
| hidradenitis suppurativa | MONDO:0006559 | 4,310 | 4,310 |
| ankylosing spondylitis | MONDO:0005306 | 3,660 | 3,680 |
| antiphospholipid syndrome | MONDO:8000010 | 2,570 | 2,590 |
| dermatomyositis | MONDO:0016367 | 1,020 | 1,370 |
| granulomatosis with polyangiitis | MONDO:0012105 | 900 | 1,040 |
| secondary mast cell activation syndrome | MONDO:0100006 | 670 | 670 |
| IgG4-related mesenteritis | MONDO:0016544 | 580 | 580 |
| polyarteritis nodosa | MONDO:0019170 | 300 | 310 |
| eosinophilic granulomatosis with polyangiitis | MONDO:0015943 | 140 | 140 |
| microscopic polyangiitis | MONDO:0019124 | 130 | 130 |
| primary myelofibrosis | MONDO:0009692 | 120 | 120 |
| AA amyloidosis | MONDO:0019439 | 40 | 40 |
| Erdheim-Chester disease | MONDO:0018153 | **<20** | **<20** |
| POEMS syndrome | MONDO:0017364 | **<20** | **<20** |

Multiple sclerosis is worth keeping as a **discriminant control**: inflammatory and well
coded, but not an IL-6 storm, and IL-6 blockade does not treat it. A model whose
"IL-6-likeness" fires on MS is measuring inflammation in general. Note it is currently an
NLRP3 conformer in DisMech, which that analysis should take into account.

### 2.8 What is viable

| arm | as DisMech annotates it today | with the curation in 2.9 |
|---|---:|---:|
| IL-6 axis | ≈ 250 | ≈ 55,000 (RA, PMR, SSc, JIA, GCA, NMOSD) + COVID-19 |
| Acute cytokine storm | ≈ 230 | ≈ 22,000 (sepsis retargeted) + COVID-19 |
| IL-1 / NLRP3 | ≈ 80 relevant | ≈ 5,000 (pericarditis, Behçet, CRMO) |
| IFN-γ | module does not exist | ≈ 210 |
| Broad comparator bench | n/a | ≈ 60,000 |

**Two conclusions.**

1. **The curation work is what makes the challenge feasible.** Annotated as DisMech stands
   today, every mechanism arm is in the low hundreds. The same modules, annotated to the
   diseases their own drug patterns point at, reach tens of thousands. This is the strongest
   argument for doing the DisMech PR regardless of what happens to the challenge.
2. **The rare core stays rare.** The IFN-γ arm and the monogenic IL-1 syndromes do not get
   bigger with better annotation; they are simply uncommon. The task split handles this:
   - **Task 1 (which disease)** needs *new* diagnoses, so run it over the large diseases,
     with the rare ones present as minority classes the confusion-matrix analysis can
     still use.
   - **Task 2 (outcomes)** needs *prevalent* patients with follow-up, which the rare arms
     have. This is where they genuinely participate.

### 2.9 DisMech curation worklist

Collected from the action columns above. Each is independently useful to Monarch whatever
happens to the challenge.

**Defects to fix**

| # | item |
|---|---|
| 1 | `Sepsis.yaml` carries MONDO:1040015, which no OMOP code reaches; the codeable term is MONDO:0005229 (21,750 AoU participants) |
| 2 | `HHV-8-Associated_Multicentric_Castleman_Disease.yaml` has no `disease_term` (one of 73 such files at this commit) |
| 3 | The HLH entry points at hereditary HLH (MONDO:0015541) rather than the umbrella hemophagocytic syndrome (MONDO:0015540), which is what EHR coding reaches |
| 4 | `Familial_Cold_Autoinflammatory_Syndrome.yaml` carries MONDO:0018768 (unmapped); the codeable term is MONDO:0007349 |

**Conformances to add to existing entries**

| module | diseases |
|---|---|
| `il6_hypercytokinemia` | rheumatoid arthritis, polymyalgia rheumatica, systemic sclerosis, juvenile idiopathic arthritis, giant cell arteritis, neuromyelitis optica spectrum disorder, cytokine release syndrome, COVID-19 (severe phase) |
| `cytokine_storm_hyperinflammation` | sepsis (after the term fix), COVID-19 (severe phase) |
| `nlrp3_inflammasome_activation` | pericarditis, Behçet disease, chronic recurrent multifocal osteomyelitis, familial Mediterranean fever, Schnitzler syndrome, CINCA/NOMID, TRAPS (with a caveat) |

**Entries to create**

| disease | Mondo | AoU | why |
|---|---|---:|---|
| macrophage activation syndrome | MONDO:0015545 | 20 | named in the storm module's notes, no file |
| acute graft-versus-host disease | MONDO:0020546 | 230 | classic trigger substitution |
| hemophagocytic syndrome (umbrella) | MONDO:0015540 | 190 | the codeable HLH term |
| systemic-onset juvenile idiopathic arthritis | MONDO:0019434 | 130 | the IL-6/IL-1-driven JIA subtype |
| Castleman disease (umbrella) | MONDO:0015564 | 60 | the only codeable Castleman term |
| cryopyrin-associated periodic syndrome (umbrella) | MONDO:0016168 | 40 | the codeable CAPS term |
| PFAPA syndrome | MONDO:0018540 | 20 | — |
| idiopathic recurrent pericarditis | MONDO:0016662 | 20 | rilonacept licensed specifically for it |
| Castleman-Kojima disease (TAFRO) | MONDO:0018702 | unmapped | the acute Castleman variant |

**Module to create**

An IFN-γ amplification module, as the storm module's own text proposes, with HLH,
secondary HLH and macrophage activation syndrome conforming to it (2.6).

**A pattern worth raising separately.** Items 1, 3 and 4 are all the same failure: DisMech
has selected a Mondo term that clinical coding never reaches, usually a specific subtype
where coding uses the umbrella, or a term with no cross-references at all. A general check
— "does any OMOP standard concept reach this entry's `disease_term`?" — would catch these
across the whole knowledge base. The `aou_mondo.sssom.tsv` release is a ready-made input
for it.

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
HLH diverges from the IL-6 diseases despite sharing a trigger (2.4, 2.6).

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

1. **Does the DisMech PR happen first?** Section 2.8 shows the mechanism arms are in the
   low hundreds as annotated today and in the tens of thousands after curation. If the
   challenge depends on module membership, the curation is a prerequisite, not a
   by-product.
2. **Does the pool include Castleman disease at all?** It is the strongest motivating
   story and has 60 participants. Including it as a minority class costs little; leading
   with it as the cohort is not defensible on these numbers.
3. **Is the mechanism analysis scored or reported?** Reported, as organizer analysis, is
   recommended: scoring a mechanism track means defining and policing it, and the
   bottleneck designs that would make it enforceable are not verifiable from a submission.
4. **Which outcomes make the panel**, and which are reliably ascertainable rather than
   artefacts of scheduled care (siltuximab and tocilizumab are given on planned cycles, so
   "treatment change" is partly a calendar).
5. **Does All of Us host this at all?** The rare arms are thin there. A future RAPID
   dataset with deeper rare-disease coverage would change the arithmetic but not the
   design.

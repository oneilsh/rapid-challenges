# A pooled fibrosis challenge: concept, All of Us feasibility, and a DisMech curation worklist

Draft, 2026-12-29. Audience: RAPID challenge planning, with Monarch as the DisMech partner.
Sister note to [challenge-cytokine-storm-pool.md](challenge-cytokine-storm-pool.md).

The cytokine-storm note found a good design attached to a thin cohort: as DisMech annotates
that mechanism today, about 240 All of Us participants are reachable. This note applies the
same design to the DisMech module that ranks first of 259 on reachable diseases:
`fibrotic_response`. It has 59 conforming disorders, 35 of them findable in All of Us, across
seven organ systems, and DisMech itself records an open question about the mechanism that
the challenge's outputs can test.

Section 1 describes the challenge, section 2 the feasibility by organ with curation actions,
section 3 how organizers could use model outputs to inform the mechanism, and section 4 the
open decisions. The design in sections 1 and 3 does not depend on All of Us; section 2 does.

---

## 1. The challenge

### 1.1 Premise

Fibrosis is the scarring response that destroys organ architecture in the liver, lung,
kidney, heart, skin and elsewhere. DisMech models it as one conserved chain that disorders
in every organ conform to:

| stage | role | node class | scale |
|---|---|---|---|
| Tissue Injury | trigger | injury | tissue |
| Inflammatory Recruitment and Amplification | amplifier | inflammation | tissue |
| Mesenchymal Cell Activation | central effector | cell activation | cellular |
| Excessive ECM Deposition | effector | fibrosis / remodelling | tissue |
| Architectural Distortion and Organ Dysfunction | consequence | — | tissue |

Two experimental-model nodes attach to the chain (a "Scar-in-a-Jar" fibroblast assay and a
3D liver spheroid co-culture). The module has no treatment node.

**DisMech states the open question itself.** The module carries a discussion,
`interp_fibrotic_chain_organ_divergence`, with status OPEN: *"How far below the core chain
does this module's conserved-fibrosis claim hold, given that the TGF-beta arms engaged, the
baseline ECM programme, and the response to a core-pathway inhibitor all differ by organ?"*
Its rationale, from tissue-slice studies: the precursor cell lineage is conserved across
organs, but 70% of ECM genes differ by organ at baseline, TGF-β signalling engages different
arms in intestine than in liver and kidney, and a drug aimed at the shared receptor gives
organ-specific responses.

So the claim under test is specific: **the core chain is shared; how much else is shared is
unknown, and intestine is where it is expected to diverge most.** A pooled challenge across
organs produces evidence on exactly that.

### 1.2 Prediction output 1: which disease

For a patient with a new diagnosis in the holdout window, teams return a probability over
the pooled disease classes, from the record before the diagnosis date. Probabilities over
all classes, a "none of these" class, multiclass and top-k scoring, as in the sister note.

One difference matters here: the classes have a natural two-level structure, **organ** and
**disease within organ**. Scoring should report both. Confusion *within* an organ is
expected and uninteresting; confusion *across* organs is the signal section 3 uses.

### 1.3 Prediction output 2: what outcomes

For patients already carrying a diagnosis, teams predict a wide panel of outcomes over the
following twelve months, at several prediction dates per patient. Fibrosis is unusually well
suited to this, because every organ has a routine quantitative readout of progression:

| organ | progression readouts in a structured record | hard outcomes |
|---|---|---|
| liver | FIB-4 (age, AST, ALT, platelets), albumin, bilirubin, INR, elastography | decompensation (ascites, varices, encephalopathy), transplant, hepatocellular carcinoma |
| lung | FVC, DLCO, oxygen saturation, home oxygen orders | respiratory failure, transplant, antifibrotic start |
| kidney | eGFR slope, albuminuria | dialysis, transplant, CKD stage transition |
| heart | BNP / NT-proBNP, echo ejection fraction where coded | heart-failure admission, arrhythmia, device implant |
| skin / soft tissue | procedure codes (release, excision) | repeat procedure, contracture surgery |
| any | — | ICU admission, death in record, steroid or immunosuppressant escalation |

"Progressed" can therefore be defined from measurements, not only from codes, which makes
this outcome task considerably stronger than its cytokine-storm counterpart.

### 1.4 Held-out data

Split by time: train on the current CDR release, score on diagnoses and events in the next.
Scoring runs in the organizers' workspace on derived tables, not the raw CDR.

---

## 2. All of Us feasibility, by organ

### 2.1 How to read these tables

**Sources.** Counts from the [aou-on-mondo dashboard](https://oneilsh.github.io/aou-on-mondo/)
(`dashboard/mondo_usage.json`), All of Us CDR v9 queried 2026-12-29, Mondo 2026-06-02,
guards-v6. DisMech membership from `conforms_to` fields at commit
`3038dfcf845af3f865ea67513fbfe1e1aa95cc5c`.

**AoU column.** Distinct participants attributed to the Mondo term, including its
descendants; rounded, cells under 20 suppressed. **Counts for different diseases are not
additive into distinct people**: one participant can carry several of these diagnoses, so
pooled totals below are upper bounds. They are prevalent counts; new diagnoses per release
will be a fraction (the `twentyq-feasibility` audit measures that directly).

**Nodes column.** Which stages of the chain the disorder's entry conforms to:
**I** injury, **A** inflammatory amplification, **M** mesenchymal activation, **E** ECM
deposition, **D** distortion and dysfunction. `IAMED` means all five.

**DisMech column.** *conforms* — linked to this module today. *entry, fibrosis node, no
link* — the entry has its own fibrosis node but does not declare conformance. *entry, no
link* — an entry with no fibrosis node. *no entry* — no DisMech file for the term.

**Panels are unions:** DisMech's conformers plus diseases that belong on clinical grounds,
each with an action. Section 2.10 collects the actions.

**A caution on "rare".** Mondo's rare tags are noisy at the top of this list: uterine
leiomyoma (49,300) and radiodermatitis (16,320) both carry them. Treat the tag as a filter
to review, not a fact.

### 2.2 Where the conformers attach

Among the 35 conformers with at least 20 participants:

| stage | diseases conforming here | participants (upper bound) |
|---|---:|---:|
| Tissue Injury | 11 | 15,700 |
| Inflammatory Recruitment and Amplification | 9 | 8,820 |
| Mesenchymal Cell Activation | 23 | 62,880 |
| Excessive ECM Deposition | 24 | 100,220 |
| Architectural Distortion and Organ Dysfunction | 11 | 36,450 |

Annotation is concentrated on the two middle stages, which are also the two the open
discussion attaches to. Only seven of the 35 conform at all five stages (Dupuytren
contracture, localized scleroderma, idiopathic pulmonary fibrosis, asbestosis, chronic
pyelonephritis, coal workers' pneumoconiosis, proliferative vitreoretinopathy). Completing
the partial conformances is routine curation and would make the per-stage analyses in
section 3 much better powered.

### 2.3 Lung

| disease | Mondo | AoU | nodes | DisMech | action |
|---|---|---:|---|---|---|
| interstitial lung disease (umbrella) | MONDO:0015925 | 25,000 | — | no entry | **create entry** — the term most coding reaches |
| pulmonary fibrosis (umbrella) | MONDO:0002771 | 10,970 | — | no entry | **create entry** |
| idiopathic interstitial pneumonia | MONDO:0002429 | 2,620 | IMD | conforms | complete nodes |
| cystic fibrosis | MONDO:0009061 | 1,920 | — | entry, fibrosis node, no link | **add conformance** (airway remodelling) |
| idiopathic pulmonary fibrosis | MONDO:0800504 | 1,230 | IAMED | conforms | none — the reference disease; nintedanib and pirfenidone licensed |
| hypersensitivity pneumonitis | MONDO:0017853 | 780 | ED | conforms | complete nodes |
| alpha-1 antitrypsin deficiency | MONDO:0013282 | 590 | M | conforms | complete nodes |
| asbestosis | MONDO:0016466 | 390 | IAMED | conforms | none |
| radiation pneumonitis | MONDO:0043919 | 320 | M | conforms | complete nodes |
| coal workers' pneumoconiosis | MONDO:0006654 | 90 | IAMED | conforms | none |
| silicosis | MONDO:0005960 | 40 | ME | conforms | complete nodes |
| pulmonary alveolar microlithiasis | MONDO:0009928 | <20 | D | conforms | none |
| silicotuberculosis, tuberculous empyema | — | 0 | E | conforms | none |
| deployment-related constrictive bronchiolitis | *none* | — | IAMED | conforms | **fix: no Mondo id** |
| paraquat, sulfur mustard, formaldehyde poisoning | — | unmapped | various | conforms | mapping work |

The lung panel is the best curated and has the only licensed antifibrotics, so it anchors
the mechanism. The umbrella terms hold most of the patients, as with Castleman disease in
the sister note, but here the specific diseases are also codable.

### 2.4 Liver and biliary

| disease | Mondo | AoU | nodes | DisMech | action |
|---|---|---:|---|---|---|
| fatty liver disease (umbrella) | MONDO:0004790 | 46,830 | — | no entry | **create entry** or retarget MASLD |
| liver cirrhosis | MONDO:0005155 | 20,310 | M | conforms | complete nodes — the end state of every row here |
| hepatitis C virus infection | MONDO:0005231 | 14,890 | — | entry, fibrosis node, no link | **add conformance** |
| alcoholic liver disease | MONDO:0043693 | 9,410 | — | entry, no link | **add conformance** |
| MASLD | MONDO:0013209 | 6,410 | — | entry, no link | **add conformance** |
| metabolic dysfunction-associated steatohepatitis | MONDO:0007027 | 5,840 | — | no entry | **create entry** |
| primary biliary cholangitis | MONDO:0005388 | 670 | — | entry, fibrosis node, no link | **add conformance** |
| primary sclerosing cholangitis | MONDO:0013433 | 320 | — | entry, fibrosis node, no link | **add conformance** |
| Budd-Chiari syndrome | MONDO:0010947 | 290 | M | conforms | complete nodes |
| congestive splenomegaly | MONDO:0037251 | 160 | E | conforms | none |
| Wilson disease | MONDO:0010200 | 70 | ME | conforms | complete nodes |
| biliary atresia | MONDO:0008867 | 30 | ME | conforms | complete nodes |
| alveolar echinococcosis | MONDO:0017282 | 30 | E | conforms | none |
| IgG4-related sclerosing cholangitis | MONDO:0018645 | 20 | A | conforms | complete nodes |
| Caroli disease | MONDO:0010913 | <20 | E | conforms | none |
| glycogen storage disease VI; hepatic veno-occlusive disease–immunodeficiency | — | 0 | M / ME | conforms | none |
| progressive familial intrahepatic cholestasis; hepatic fibrinogen storage disease | — | unmapped | M / ME | conforms | mapping work |

Liver is the organ where the curation gap is widest: the common causes of cirrhosis (viral,
alcoholic, metabolic) all have entries, most with their own fibrosis node, and none is
linked. It is also the organ with the best progression readout (FIB-4 from routine labs).

### 2.5 Kidney

| disease | Mondo | AoU | nodes | DisMech | action |
|---|---|---:|---|---|---|
| chronic kidney disease | MONDO:0005300 | 154,010 | — | entry, fibrosis node, no link | **add conformance** — has a "Tubulointerstitial Fibrosis" node; currently on two ageing modules only |
| diabetic kidney disease | MONDO:0005016 | 24,020 | ED | conforms | complete nodes |
| chronic pyelonephritis | MONDO:0001110 | 270 | IAMED | conforms | none |
| familial vesicoureteral reflux | MONDO:0017329 | 0 | IAMED | conforms | none |

### 2.6 Heart and vessels

| disease | Mondo | AoU | nodes | DisMech | action |
|---|---|---:|---|---|---|
| rheumatic heart disease | MONDO:0006955 | 5,840 | E | conforms | complete nodes |
| mitral valve prolapse | MONDO:0004910 | 5,750 | E | conforms | complete nodes |
| dilated cardiomyopathy | MONDO:0005021 | 4,780 | — | entry, fibrosis node, no link | **add conformance** ("Myocardial Fibrosis") |
| pericarditis | MONDO:0005904 | 4,000 | IE | conforms | complete nodes |
| hypertrophic cardiomyopathy | MONDO:0005045 | 3,010 | — | entry, fibrosis node, no link | **add conformance** ("Myocardial Fibrosis") |
| primary aldosteronism | MONDO:0001422 | 210 | AE | conforms | complete nodes |
| Takayasu arteritis | MONDO:0017991 | 170 | M | conforms | complete nodes — also on the IL-6 module in the sister note |
| Chagas disease | MONDO:0001444 | 50 | E | conforms | none |
| idiopathic hypereosinophilic syndrome | MONDO:0011895 | 50 | IE | conforms | none |
| endomyocardial fibrosis; cardiac tuberculosis; DCM 1P; HCM 30; PKP2 cardiomyopathy | — | unmapped | various | conforms | mapping work — gene-level subtypes, coded at the parent |

Heart failure (181,180) and atrial fibrillation (79,920) both have remodelling nodes in
DisMech and no link. They are better used as graded comparators (2.9) than as cases.

### 2.7 Skin, soft tissue and reproductive tract

| disease | Mondo | AoU | nodes | DisMech | action |
|---|---|---:|---|---|---|
| uterine leiomyoma | MONDO:0007886 | 49,300 | E | conforms | review — a fibrotic tumour; decide whether it belongs in the pool |
| radiodermatitis | MONDO:0043771 | 16,320 | M | conforms | complete nodes |
| frozen shoulder | MONDO:0006763 | 14,500 | — | no entry | **create entry** — capsular fibrosis |
| adenomyosis | MONDO:0010888 | 4,320 | M | conforms | complete nodes |
| Dupuytren contracture | MONDO:0006345 | 3,970 | IAMED | conforms | none |
| lichen sclerosus | MONDO:0007899 | 3,280 | — | no entry | **create entry** |
| systemic sclerosis | MONDO:0005100 | 2,690 | — | entry, fibrosis node, no link | **add conformance** — the archetypal fibrotic disease; nintedanib licensed for its lung disease |
| localized scleroderma | MONDO:0019562 | 2,600 | IAMED | conforms | none |
| Peyronie disease | MONDO:0008231 | 2,150 | — | no entry | **create entry** |
| Asherman syndrome | MONDO:0015299 | 440 | IMED | conforms | none |
| mucous membrane pemphigoid | MONDO:0018746 | 160 | ME | conforms | complete nodes |
| eosinophilic fasciitis | MONDO:0009175 | 40 | M | conforms | complete nodes |
| proliferative vitreoretinopathy | MONDO:0700115 | 40 | IAMED | conforms | none |
| volumetric muscle loss | *none* | — | IAMED | conforms | **fix: no Mondo id** |

### 2.8 Intestine and systemic

| disease | Mondo | AoU | nodes | DisMech | action |
|---|---|---:|---|---|---|
| Crohn disease | MONDO:0005011 | 15,120 | — | entry, fibrosis node, no link | **add conformance** — see below |
| sarcoidosis | MONDO:0019338 | 7,870 | M | conforms | complete nodes |
| IgG4-related disease | MONDO:0017287 | 700 | ME | conforms | complete nodes |
| primary myelofibrosis | MONDO:0009692 | 120 | — | entry, no link | **add conformance** — marrow fibrosis; currently JAK-STAT module only |
| Erdheim-Chester disease | MONDO:0018153 | <20 | E | conforms | none |

**Crohn disease is the single most valuable addition.** The module's own open discussion
says intestine is where the conserved-chain claim is expected to break (only the canonical
TGF-β arm is engaged), and notes that there is "currently no intestinal conformer", naming
Crohn disease as having a "Fibrosis and Stricture Formation" node without the link. Until
it is linked, the organ the hypothesis is about is absent from the panel. With 15,120
participants it is also one of the larger members.

### 2.9 Comparators

Same organs, chronic and well coded, not primarily fibrotic. They give the multiclass task
discriminant power and the outcome task a reference rate.

| organ | comparator | Mondo | AoU | note |
|---|---|---|---:|---|
| lung | asthma | MONDO:0004979 | 242,960 | has an "Airway Remodeling" node — graded, not clean |
| lung | COPD | MONDO:0005002 | 119,620 | graded (emphysema, airway remodelling) |
| lung | bronchiectasis | MONDO:0004822 | 10,950 | |
| heart | heart failure | MONDO:0005252 | 181,180 | graded (ventricular remodelling) |
| heart | atrial fibrillation | MONDO:0004981 | 79,920 | graded (atrial fibrosis) |
| heart | myocardial infarction | MONDO:0005068 | 53,670 | replacement scar rather than progressive fibrosis |
| gut | ulcerative colitis | MONDO:0005101 | 12,910 | the natural contrast to Crohn: inflammation without stricturing |
| skin | psoriasis | MONDO:0005083 | 25,320 | clean: inflammatory, non-fibrotic |
| liver | hereditary hemochromatosis | MONDO:0006507 | 1,340 | becomes fibrotic late — graded |
| kidney | nephrotic syndrome | MONDO:0005377 | 2,690 | |
| reproductive | endometriosis | MONDO:0005133 | 14,230 | graded |

**Most comparators are graded, not clean.** Fibrosis is a late feature of many chronic
inflammatory diseases, so few same-organ diseases are fibrosis-free. That is a property of
the biology and should be used, not hidden: label each comparator clean (psoriasis,
ulcerative colitis, bronchiectasis) or graded, and expect model scores for graded
comparators to fall between cases and clean comparators. If they do, that is evidence the
models are tracking the mechanism and not the organ.

### 2.10 What is viable, and the curation worklist

| | as DisMech annotates it today | with the curation below |
|---|---:|---:|
| conforming disorders | 59 | about 75 |
| findable in All of Us (≥ 20) | 35 | about 52 |
| largest pool members | uterine leiomyoma 49,300; diabetic kidney disease 24,020; cirrhosis 20,310 | + CKD 154,010; fatty liver 46,830; ILD 25,000; Crohn 15,120; hepatitis C 14,890 |
| organs with a codable member | 6 | 7 (adds intestine) |
| the same figures for cytokine storm | 4 conformers, 2 findable, about 240 participants | |

Unlike the cytokine-storm pool, this one is **viable without any curation**, and both tasks
can run on it: several members will yield hundreds of new diagnoses per release. Curation
improves it, most of all by adding the intestine.

Of the 24 current conformers that are not usable: 3 are under 20, 7 have no participants,
12 are unmapped (mostly gene-level subtypes and poisonings that coding records at a parent
term), and 2 have no Mondo id.

**Worklist for a DisMech pull request**

| kind | items |
|---|---|
| Add conformance (entry already has a fibrosis node) | Crohn disease, systemic sclerosis, chronic kidney disease, hepatitis C, dilated cardiomyopathy, hypertrophic cardiomyopathy, primary biliary cholangitis, primary sclerosing cholangitis, cystic fibrosis |
| Add conformance (entry needs a fibrosis node) | alcoholic liver disease, MASLD, primary myelofibrosis |
| Create entry | interstitial lung disease (umbrella), pulmonary fibrosis (umbrella), fatty liver disease or MASH, frozen shoulder, lichen sclerosus, Peyronie disease |
| Complete partial conformance | the 28 usable conformers linked at fewer than five stages; liver cirrhosis and diabetic kidney disease first |
| Fix | two conforming entries with no Mondo id (deployment-related constrictive bronchiolitis, volumetric muscle loss) |
| Add a treatment node | the module has none; nintedanib and pirfenidone against Mesenchymal Cell Activation / ECM Deposition would encode the antifibrotic drug pattern that section 3.3 tests |
| Review | uterine leiomyoma's membership and its rare tag |

---

## 3. Using model outputs to inform or validate DisMech

As in the sister note, everything here is organizer analysis after scoring, from the
predictions, the patient list, and the organizers' own data on those patients. All of it is
observational and hypothesis-generating. The general methods (surrogate models, residuals,
factor analysis, mixed membership, organizer-run ablation, optional genetics) are described
in sections 3.2 to 3.7 of that note and apply unchanged. What follows is what fibrosis adds.

### 3.1 Testing the organ-divergence question directly

DisMech's open discussion makes three checkable predictions. Each maps onto an output.

| DisMech's statement | what the challenge can show |
|---|---|
| The core chain is conserved across organs | Cross-organ structure in the confusion matrix: do fibrotic diseases of different organs get confused with each other more than with same-organ non-fibrotic comparators? |
| Below the core, organs diverge | Factor analysis of predictions: is there one shared "fibrosis" factor plus organ factors, and how much variance does each carry? |
| Intestine diverges most | Where Crohn disease sits: with the other fibrotic diseases, or with ulcerative colitis? Needs Crohn linked (2.8) |

The first is the recommended primary analysis. It needs organ-matched comparators, which is
why section 2.9 pairs them by organ: within the lung, is idiopathic pulmonary fibrosis
predicted more like liver cirrhosis or more like asthma? If organ always wins, the conserved
chain leaves no trace in clinical data. If mechanism sometimes wins, the trace is there, and
the pattern of where it wins is the result.

A two-level soft confusion matrix (organ, then disease) keeps this readable and keeps cells
above the disclosure floor.

### 3.2 A shared progression signature

The outcome task predicts progression in each organ from that organ's readouts (1.3). The
mechanism question is whether anything *outside* the organ predicts it.

- **Surrogate models, organ-blind features.** Fit the sparse surrogate on features that are
  not organ-specific: inflammatory markers (CRP, ESR), platelets, albumin, eosinophils,
  age, and prior fibrotic diagnoses in other organs. If these explain a meaningful share of
  progression predictions in every organ, that is a systemic fibrotic signature.
- **Multi-organ fibrosis.** Does fibrosis in one organ raise predicted and observed risk in
  another, beyond shared causes such as diabetes? Participants with two fibrotic diagnoses
  in different organs are countable from the pool, and whether models learned that
  dependence is visible in their outputs.
- **Transfer across organs.** Organizers can train their own reference model on
  progression in one organ and score it on another. Above-chance transfer is direct evidence
  for shared mechanism; teams are not asked to do this, so no held-out-disease split is
  needed.

### 3.3 Antifibrotic and pathway-drug response

Nintedanib and pirfenidone are licensed for idiopathic pulmonary fibrosis, and nintedanib
for systemic-sclerosis lung disease and progressive fibrosing interstitial lung disease.
Every other disease in the pool shares the modelled mechanism and has no licensed
antifibrotic. Three observational checks, weakest to strongest:

1. **Incidental exposure.** Participants on an antifibrotic for a lung indication who also
   carry a fibrotic diagnosis in another organ: does that organ's readout (FIB-4, eGFR
   slope) progress more slowly than in matched unexposed patients? Numbers will be small.
2. **Drugs that touch the pathway for other reasons.** Renin–angiotensin blockers,
   mineralocorticoid antagonists, SGLT2 inhibitors, GLP-1 agonists and statins all have
   proposed antifibrotic effects and are widely used. Exposure is common, so this is
   powered; confounding by indication is severe, so it supports a hypothesis and settles
   nothing.
3. **Residuals.** Among patients the ensemble predicted would progress and who did not,
   which exposures are over-represented? This uses the models as the expected-course
   baseline, which is what a prediction challenge uniquely provides.

DisMech's discussion predicts organ-specific responses to a core-pathway inhibitor. A
uniform drug association across organs would count against that; organ-specific
associations would agree with it.

### 3.4 Residuals by stage

Section 2.2 shows conformers attach unevenly to the five stages. Group the ensemble's missed
progression events by which stage the disease is annotated at, and by what preceded the
event: an injury code (exposure, infection, radiation) or an inflammatory flare. Misses with
no recorded injury or inflammation upstream mark where the chain's first two stages are not
observable in records, which bounds what any EHR-based test of this mechanism can claim.

### 3.5 Genetics (optional)

If genotypes are available and held out of modelling, the targeted tests are well defined:
MUC5B rs35705950 and telomere-maintenance genes (lung), PNPLA3 I148M and TM6SF2 (liver),
APOL1 risk genotypes (kidney). The mechanism question is cross-organ: does a variant
established for fibrosis in one organ associate with predicted fibrosis-likeness in another?
A null result is informative here, since the open discussion predicts organ-specific
biology below the core chain. The cautions in the sister note (utilisation confounding,
inference on predicted traits, pre-registration, gene-set-level reporting) all apply.

### 3.6 What each analysis buys

| analysis | extra burden on teams | what it can claim |
|---|---|---|
| 3.1 cross-organ confusion and factors | none | Whether the conserved chain is visible in patient data, and where organs diverge |
| 3.2 shared progression signature | none | Whether progression has a systemic component beyond the organ |
| 3.3 drug response | none | Whether pathway-directed drugs associate with slower progression, by organ |
| 3.4 residuals by stage | none | Which stages of the chain records can and cannot see |
| 3.5 genetics | one population scoring pass | Whether organ-specific fibrosis variants act across organs |

All of them require the same submission format as the sister note: **calibrated
probabilities over all classes and outcomes, at several dates per patient.**

---

## 4. Open decisions

1. **Fibrosis or cytokine storm?** On reachable diseases, participants, measurable
   outcomes and a stated open hypothesis, fibrosis is the stronger basis for a challenge on
   All of Us. Cytokine storm has the sharper clinical story and the rarer diseases. They
   are not exclusive: the design is the same and Takayasu arteritis sits on both.
2. **How rare must the pool be?** RAPID's remit is rare disease. Twenty-five of the 35
   usable conformers carry a rare tag, but most participants sit in common diseases
   (cirrhosis, diabetic kidney disease, and CKD if added). One framing: common fibrotic
   diseases supply the training volume, and the leaderboard metric is computed on the rare
   members.
3. **Does uterine leiomyoma stay?** It is the largest current conformer and biologically
   the least like the others. Excluding it costs volume and removes a likely source of
   noise in the cross-organ analysis.
4. **Is Crohn disease linked before the challenge is specified?** Without it the
   hypothesis's key organ is missing (2.8).
5. **Which progression definitions are used**, and who validates them. Lab-derived
   definitions (FIB-4 thresholds, eGFR slope) depend on test ordering, which varies by site
   and by how worried the clinician was.
6. **Are comparators scored classes or background?** Scoring them makes the multiclass task
   larger and the cross-organ analysis possible; treating them as "none of these" is
   simpler and loses the graded-comparator test in 2.9.

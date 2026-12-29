# Twenty Questions diagnosis: research landscape

Compiled 2026-12-29 for a candidate RAPID challenge: an agent diagnoses a hidden All of Us
patient with at most ~20 yes/no questions to an oracle ("does the patient have any
descendant of OMOP concept C?"), using Monarch's DisMech as knowledge, on open-weights
models under a parameter cap. Sources were checked against arXiv, ACL, PMLR/NeurIPS or
PubMed abstracts; **[mem]** marks items from memory, not checked. Kaggle writeups did not
render; Kaggle facts come from team repos and slides.

## Theory, active feature acquisition, experimental design

- **Gorry & Barnett 1968**, Comput Biomed Res 1:490 ([MIT](https://dspace.mit.edu/handle/1721.1/47538)): the
  original sequential Bayesian diagnosis paper, choosing tests by cost for congenital heart disease.
- **Nowak 2011**, IEEE Trans IT ([arXiv 0910.4397](https://arxiv.org/abs/0910.4397)): generalized binary search
  (ask the question that splits the remaining hypotheses most evenly); conditions under which greedy reaches the
  optimal number of queries.
- **Golovin, Krause & Ray 2010**, NeurIPS ([arXiv 1010.3091](https://arxiv.org/abs/1010.3091)): with noise-free
  answers greedy search is near-optimal; **with noisy answers it can do very poorly.** EC² keeps guarantees under
  noise and with tests of different costs.
- **Jedynak, Frazier & Sznitman 2012**, J Appl Prob 49:114
  ([link](https://resolve.cambridge.org/core/journals/journal-of-applied-probability/article/twenty-questions-with-noise-bayes-optimal-policies-for-entropy-loss/6F51F7E5CE7D0B1ED4CEF0221D0B6E08)):
  twenty questions with noise; under an entropy loss, the greedy one-step information-gain question is optimal.
- **Hardness [mem]:** the optimal decision tree is NP-complete (Hyafil & Rivest 1976); greedy splitting is within
  O(log n) of optimal (Kosaraju 1999; Dasgupta 2005), and no polynomial method does better unless P=NP
  (Chakaravarthy 2007).
- **Ma et al. 2019, EDDI**, ICML ([PMLR](https://proceedings.mlr.press/v97/ma19c.html)): partial VAE plus
  expected information gain on the target; cost-aware acquisition of health data.
- **Shim, Hwang & Yang 2018**, NeurIPS ([page](https://neurips.cc/virtual/2018/poster/11153)): RL learns when
  to acquire a feature and when to stop, jointly with the classifier.
- **Li & Oliva 2021**, ICML ([arXiv 2010.02433](https://arxiv.org/abs/2010.02433)): plans acquisitions with a
  generative surrogate model.
- **Covert et al. 2023**, ICML ([PMLR](https://proceedings.mlr.press/v202/covert23a.html)): a network that
  imitates greedy conditional-mutual-information selection, fast at test time.

## LLMs playing 20 Questions

- **Zhang, Lu & Jaitly 2024, Entity-Deduction Arena**, ACL ([anthology](https://aclanthology.org/2024.acl-long.82)):
  success on "Things" GPT-4 0.31, GPT-3.5 0.28, Vicuna-13B 0.18, Mistral-7B 0.13, Vicuna-7B 0.09. RL from game play
  took Vicuna-7B to 0.26, but it transferred poorly to a new domain. Failures: guessing early, repeating
  questions, contradicting earlier answers.
- **Hu et al. 2024, Uncertainty of Thoughts**, NeurIPS ([arXiv 2402.03271](https://arxiv.org/abs/2402.03271)):
  simulates answers and rewards questions by information gain; about +38% success on average across 20Q,
  medical diagnosis and troubleshooting.
- **Mazzaccara et al. 2024**, EMNLP Findings ([anthology](https://aclanthology.org/2024.findings-emnlp.291)):
  open models ask low-information questions; DPO toward high-information-gain questions fixes part of it.
- **Choudhury, Rainforth et al., BED-LLM**, ICLR 2026 ([arXiv 2508.21184](https://arxiv.org/abs/2508.21184)):
  the LLM proposes questions and an explicit expected-information-gain step chooses; +37.4 percentage points on 20Q
  over prompting alone.
- **Li, Kim & Wang, QuestBench**, NeurIPS 2025 D&B ([arXiv 2503.22674](https://arxiv.org/abs/2503.22674)):
  asking the right clarifying question is a separate skill from reasoning; 40–50% on its logic and planning sets.

## Clinical sequential diagnosis

- **Expert systems.** INTERNIST-1 (Miller, Pople & Myers 1982, NEJM 307:468) switched between ruling out
  (large differential) and pursuing a leading candidate. Pathfinder (Heckerman, Horvitz & Nathwani 1992) ranked
  the next finding by myopic value of information; a 1993 follow-up showed where one-step lookahead fails
  ([arXiv 1303.5720](https://arxiv.org/abs/1303.5720)).
- **RL symptom checkers**, all on small symptom sets: Kao et al. AAAI 2018
  ([OJS](https://ojs.aaai.org/index.php/AAAI/article/view/11902/11761)); Peng et al. REFUEL, NeurIPS 2018
  ([proc](https://proceedings.neurips.cc/paper/2018/hash/b5a1d925221b37e2e399f7b319038ba0-Abstract.html)); Wei
  et al. ACL 2018 ([P18-2033](https://aclanthology.org/P18-2033/)); Xu et al. AAAI 2019, knowledge-routed
  ([arXiv 1901.10623](https://arxiv.org/abs/1901.10623)).
- **DDXPlus** (Fansi Tchango et al., NeurIPS 2022 D&B, [arXiv 2205.09148](https://arxiv.org/abs/2205.09148)):
  1.3M synthetic patients, 49 conditions, 223 symptoms, labelled with differentials; training on the differential
  helped.
- **MediQ** (Li et al., NeurIPS 2024, [arXiv 2406.00922](https://arxiv.org/abs/2406.00922)): prompting LLMs to
  ask questions *lowered* accuracy by about 11%; a module deciding when to stop asking recovered about 20%.
- **AgentClinic** (Schmidgall et al. 2024, [arXiv 2405.07960](https://arxiv.org/abs/2405.07960)): turning MedQA
  cases into sequential encounters cut accuracy to as little as a tenth of the static score.
- **SDBench / MAI-DxO** (Nori et al. 2025, [arXiv 2506.22405](https://arxiv.org/abs/2506.22405)): 304 NEJM
  cases, an LLM gatekeeper answers questions, CPT-based costs, LLM judge. MAI-DxO 80% at $2.4k per case vs
  physicians 20%. **The gatekeeper invents plausible findings for tests not in the case, because "not available"
  leaked which questions were off-path.** The 56 most recent cases were held out.
- **Yu et al.**, ICLR 2023 ([arXiv 2302.10261](https://arxiv.org/abs/2302.10261)): RL lab-panel ordering on real
  EHR, up to 85% lower test cost.
- **MIMIC-CDM** (Hager et al., Nat Med 2024, [doi](https://doi.org/10.1038/s41591-024-03097-1)): the closest
  precedent. Real MIMIC-IV records, 2,400 patients, 4 abdominal conditions; models request exams and labs one at a
  time. **Open Llama-2 models only, because of the data use agreement.** Significantly worse than physicians.
- **DiagGym / DiagAgent** (Qiu et al. 2025, [arXiv 2510.24654](https://arxiv.org/abs/2510.24654)): an
  EHR-trained generator simulates exam results; an open Qwen-7B agent is trained in it with multi-turn RL.

## Rare disease

- **Phenomizer** (Köhler et al., AJHG 2009, [PMC2756558](https://pmc.ncbi.nlm.nih.gov/articles/PMC2756558)):
  HPO semantic similarity weighted by term specificity; already suggested features that best separate the top
  candidates.
- **BOQA** (Bauer et al., Bioinformatics 2012, [PMC3463114](https://pmc.ncbi.nlm.nih.gov/articles/PMC3463114)):
  Bayesian network over HPO, robust to noisy phenotypes.
- **LIRICAL** (Robinson 2020) and **Exomiser/PhenIX** (Zemojtel 2014) **[mem]**.
- **PhenoDP** (Wen et al., Genome Med 2025, [doi](https://doi.org/10.1186/s13073-025-01496-8)): includes a
  symptom-recommendation module (numbers not checked).
- **RareBench** (Chen et al., KDD 2024, [arXiv 2402.06341](https://arxiv.org/abs/2402.06341)): GPT-4 on par
  with senior doctors on HPO-based differentials; IC-weighted few-shot examples help small models.
- **Monarch LLM benchmark** ([PMC11302616](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11302616/), EJHG 2026):
  5,213 phenopackets; best LLM top-1 23.6% vs Exomiser 35.5%.
- **Ada DX** (Ronicke et al., OJRD 2019, [PMID 30898118](https://pubmed.ncbi.nlm.nih.gov/30898118/)): correct
  rare diagnosis in the top 5 at the first visit in 33% of 93 cases.
- **Interactive rare-disease work is just appearing:** HPOQuest (Zaripova et al., Sep 2026,
  [arXiv 2609.18431](https://arxiv.org/abs/2609.18431)) picks HPO questions over a probabilistic ranking without
  training, up to +30 points Recall@1; CausalOdyssey (Oct 2026, [arXiv 2610.32995](https://arxiv.org/abs/2610.32995)):
  an LLM interrogator was no better than simple baselines at finding hidden phenotypes.

## EHR as oracle; knowledge base vs data

- **Ravuri et al., MLHC 2018** ([PMLR](https://proceedings.mlr.press/v85/ravuri18a.html)): models trained on
  QMR-simulated patients beat QMR itself.
- **Rotmensch et al., Sci Rep 2017** ([PMC5519723](https://pmc.ncbi.nlm.nih.gov/articles/PMC5519723/)): a
  noisy-OR disease–symptom graph learned from 273k ED records, compared with Google's health knowledge graph.
- No study found that compares a knowledge-base question policy and an EHR-trained one on the same real patients.

## Kaggle LLM 20 Questions (2024, ~832 teams)

- 2v2 cooperative pairs (each agent asks or answers), 8B-class models on a T4, 60 s a turn, reward 21 minus
  questions; the private keyword set did not overlap the public list.
- **Every gold-medal team ran an alphabetical binary search over a precomputed keyword list**, coordinated by an
  "Is it Agent Alpha?" handshake; answerers handled those questions with regex, not the LLM. Impostor bots
  caused losses. As far as could be checked, the host did not ban it.
- The approach that did not rely on Alpha: a precomputed keyword × question table of P(yes) averaged over LLMs,
  greedy uncertainty reduction, guess the most probable keyword. Keyword coverage was decisive; answerer
  disagreement was the main difficulty, handled with soft scoring.
- Sources: [9th place](https://github.com/Isaka-code/llm-20-questions),
  [Recruit deck](https://speakerdeck.com/recruitengineers/kaggle2024),
  [65th place](https://github.com/KindYAK/kaggle_20q).

## Lessons for the challenge

- **The query language is the attack surface.** Kaggle's free-text oracle became binary search. Here: unions of
  thousands of concepts that halve the candidates; questions on visit counts, dates or demographics; label codes
  leaking through ancestors or descendants, or through disease-specific drugs and procedures. Mitigations: one
  concept (or a small capped set) per question, a vetted list of askable concepts that excludes label-mapped codes
  both ways, and a held-out V10 evaluation.
- **"No" is not a negative.** In EHR, absence mostly means not coded. Policies that prune hard on a "no" break
  under noise (Golovin); SDBench saw "not available" leak information.
- **Scoring:** accuracy at each question budget (an anytime curve), optionally a question cost; partial credit by
  IC-weighted Mondo distance; abstaining as a legitimate move (MediQ).
- **Disease set:** closed and published. An open set rewards whoever enumerates candidates best (Kaggle).
- **Likely winners under an open-model cap:** hybrids, where the LLM translates HPO terms to OMOP concepts and an
  explicit information-gain loop chooses questions (BED-LLM, UoT). Plain 7B prompting is weak; RL or DPO narrows
  the gap.
- **Contamination:** a hidden later test set (SDBench's recent cases; our V10).

## Where the challenge would be novel

- A real structured EHR as a deterministic oracle over ontology-descendant queries (others use LLM-simulated
  patients, synthetic data or a generative world model; MIMIC-CDM is closest, with 4 diseases).
- A head-to-head of knowledge-base and EHR-learned question policies on the same hidden patients.
- HPO → OMOP translation as part of the task.
- Interactive rare-disease diagnosis on population EHR.

**Not verified:** the Kaggle 1st-place method and host rulings; INTERNIST-1's exact rules; LIRICAL, PhenIX and
Phen2Disease details; PhenoDP's metrics; the journal venue for Nori 2025; HPOQuest's datasets and budget.

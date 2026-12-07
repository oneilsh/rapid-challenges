# AoU Wearables - Predicting Inpatient and ED Episodes for Rare Autoimmune Disorders

**Developers/Writers of the Challenge:** Shawn O’Neil,  Eric Hurwitz

## Purpose and Scope

*Define the rare disease problem, target population or use context, intended users, boundaries of the challenge, and the decision or capability the challenge is intended to improve.*

Here we propose a challenge to test whether daily data from consumer wearables, alone or combined with EHR, survey, or environmental data, can anticipate emergency and inpatient care in patients with rare systemic autoimmune disease.

  - **Problem:** Rare systemic autoimmune diseases such as Sjögren syndrome, systemic lupus erythematosus (SLE) and myasthenia gravis follow a relapsing course. Flares, infections under immunosuppression and crises frequently end in an emergency department (ED) visit or hospital admission. Between clinic visits, care teams have little visibility into how a patient is doing, and flares or other complications are difficult to predict or prevent.
  - **Need:** A signal between visits that changes before an acute episode, early enough that it could support proactive care. Consumer wearables record heart rate, activity and sleep continuously, but whether these data carry useful early warning in rare autoimmune disease has not been tested at any meaningful scale.
  - **Opportunity:** *All of Us* links wearables data to EHR records for tens of thousands of participants: Fitbit data for more than 68,000 participants in V9, and Apple HealthKit data released alongside V9 as a separate dataset (Figure 1) [1, 2]. Therefore, this could be one of the largest wearables-linked cohorts of rare autoimmune patients available to researchers. Timing the challenge with the upcoming V10 release (expected mid-2027) makes a prospective holdout on unseen data for evaluation possible. Moreover, *All of Us* recently released the CLAD Hexagonal Environmental Linkage (CHEL) dataset, linking patients to geographical locations at a resolution of approximately 62 miles, alongside a wide array of area-level environmental and social variables that may inform analyses (Figure 2).
  - **Target population:** *All of Us* participants with a rare autoimmune diagnosis and wearables data. We define rare autoimmune diseases as those in the Mondo autoimmune disease subtree tagged rare by Orphanet, GARD, NORD or Mondo, each mapped to the OMOP EHR data through existing SNOMED mappings. In V9, 23,481 participants carry one of these diagnoses and 2,838 of them have Fitbit data, including 993 with Sjögren syndrome, 645 with SLE and 169 with myasthenia gravis (Figure 2).
  - **Expected outputs:** Models that, on any day with recent wearables data, estimate the probability that an ED or inpatient episode begins in the next 30 days. All challenge models will require the use of wearables data, and teams may add EHR and survey data, CHEL data, or both, according to their interest and skillset. All modeling and evaluation will happen inside the *All of Us* Researcher Workbench, and no participant-level data will be exportable; model exports will be restricted until deemed free of potentially re-identifying information.
  - **Users:** Initial users will be researchers developing digital biomarkers and multimodal risk models for rare disease, and developers of wearable and remote monitoring tools. In later translational work, clinical teams and remote monitoring programs may use challenge results to evaluate whether such tools are worth pursuing. Finally, the RAPID program itself will gain a reusable benchmark.
  - **Boundaries:** The challenge evaluates retrospective and prospective-holdout prediction, not a deployed alerting system, and prediction begins after diagnosis rather than aiming to diagnose. Wearables data are limited to what *All of Us* already holds. All work stays within *All of Us* data use and egress rules.
  - **Capability improved:** Methods and evidence for risk stratification between visits in rare autoimmune disease, along with a direct measure of what each data type contributes: wearables on their own, and the gain from adding EHR or CHEL data.

*(Figure 1: image in the Google Doc.)*

**Figure 1:** Wearable data availability in the *All of Us* research program. **a**, Cumulative count of participants contributing Fitbit data over time from the BYOD program (black line) and the WEAR study (blue line). Vertical lines indicate the start of enrollment for the *All of Us* Research Program (gray) and WEAR study (blue). **b**, Geographic distribution of participants in the WEAR program (n = 25,072). **c**, Geographic distribution of participants in the BYOD study (n = 33,946). Reproduced from Patten et al. 2026 [1].

*(Figure 2: image in the Google Doc.)*

**Figure 2:** Heatmap distribution of rare autoimmune patients with overlapping wearables data in the H3 hex system; cells with fewer than 20 patients have been masked for patient privacy. Each cell is associated with a variety of area-level environmental and social variables which may provide additional signal for autoimmune patients.

## Scientific and Technical Rationale

*Explain why the problem is important now, the current state-of-the-art gap, relevant baselines, and why a challenge is an appropriate mechanism for accelerating progress.*

  - **Why now:** *All of Us* now holds one of the largest wearables datasets linked to health records [1]. Prior work has shown that resting heart rate, sleep and activity shift ahead of influenza-like illness [3] and COVID-19 [4], and that adding wearables to EHR data improves prediction of several chronic conditions in *All of Us* [5]. We hypothesize that autoimmune flares and infections under immunosuppression, which share much of the same systemic inflammatory response, provide similar signal.
  - **Gap:** Wearable studies in autoimmune disease have mostly been small, single-site, and focused on common conditions such as rheumatoid arthritis and inflammatory bowel disease, and large-scale wearables-plus-EHR work has targeted common diseases rather than acute events in rare ones [5]. Several key challenges remain for rare autoimmune disease: there is no shared benchmark or agreed outcome definition, small cohorts make overfitting easy and method comparison difficult, and no evaluation separates the value of wearables from that of the EHR history or other information that may accompany them.
  - **Feasibility (V9):** Among rare autoimmune patients with Fitbit data, 2,244 ED visits or inpatient stays after diagnosis are preceded by at least 14 days of Fitbit data in the prior 30 days. These occur in 789 participants, 405 of whom have two or more. The rate works out to about 1.2 episodes per 1,000 days of wear, or roughly a 3% chance of an episode in any 30-day window. Sjögren syndrome contributes 700 such episodes (260 participants), SLE 620 (190) and myasthenia gravis 234 (61); ED visits alone account for 1,615 (639 participants). Most episodes, however, have no wearables data at all in the month before them (72%).
  - **Prospective holdout size:** Splitting V9 at the V8 data cutoff stands in for the V10 holdout. In the 14 months after that date, participants already diagnosed and wearing a Fitbit had 538 covered episodes (307 participants), and newly enrolled or newly wearing participants added 28 more. If V10 adds a similar span of follow-up, we expect a holdout of roughly 500 episodes in roughly 300 participants.
  - **Baselines:** Minimal baseline models will provide a lower performance floor, as well as demonstrations of the submission format and scoring pipeline.
      - **Personal-baseline heuristic (wearables only):** for each prediction date, the change in the past week's resting heart rate (or median daytime heart rate where resting heart rate is unavailable) and daily steps relative to the person's own previous two months can serve as a minimal predictive signal.
      - **Wearables + EHR + surveys:** Baseline models utilizing both wearables and EHR data will combine wearables-only heuristic metrics as well as EHR signals such as age, sex, and prior utilization (counts of past ED and inpatient episodes and outpatient visits) in basic regularized logistic regression.
      - **Wearables + CHEL:** whether area-level environmental or social variables adds anything here is an open question. The variables provided by CHEL within the *All of Us* workbench are a recent snapshot in time, and the baseline model will use a subset of these; participants may identify longitudinal datasets that provide both spatial and temporal resolution.
  - **Why a challenge:** Methods for sparse, irregular, multimodal time series are evolving quickly, including time-series foundation models and self-supervised pretraining on wearables, and a common task with blinded scoring is the most direct way to compare them fairly. Teams may also train on the tens of thousands of wearables users without these diagnoses and be evaluated on the rare cohort, which rewards methods that transfer from common to rare data. Community challenges with blinded evaluation have a strong track record in biomedicine: the DREAM Challenges, running since 2006, have posed dozens of prediction problems on held-out clinical and molecular data [6], and the Critical Assessment of Genome Interpretation (CAGI) has run 50 blinded challenges predicting phenotypes from genetic variants, scored by independent assessors [7].

## Objectives and Intended Impact

*Specify the capabilities or innovations to be stimulated or measured and the expected value to patients, caregivers, providers, researchers, developers, or health systems.*

**Objectives**

  - Predict the occurrence of an ED or inpatient episode in the next 30 days from preceding wearables data, with or without EHR and survey data and CHEL data, in rare autoimmune patients.
  - Measure what each data type contributes: wearables alone, and the gain from adding EHR and survey data or CHEL data, overall and per rare autoimmune disease.
  - Encourage methods that learn from the large general wearables population and transfer to small rare disease cohorts.

**Impact**

The challenge itself produces methods, a benchmark and evidence. The impacts below depend on later validation and deployment work that the challenge is meant to inform.

  - **Patients and caregivers:** If wearables prove informative, they could eventually support earlier contact before a flare or infection becomes an admission, using devices that many patients already own.
  - **Providers:** Validated models could later feed risk lists for proactive outreach or earlier appointments, in diseases where specialist time is scarce. A negative result is also useful, as it would steer clinical programs away from monitoring that does not pay off.
  - **Researchers and developers:** A standard outcome definition, cohort and benchmark for wearables in rare disease, with baselines and failure analyses for later studies to build on.
  - **Health systems:** Early evidence on whether passive remote monitoring merits investment for high-cost rare disease populations, before committing to deployment studies.

## Challenge Structure

*Recommend the competition format, phases, timeline, participant tasks, expected submissions, eligibility, team rules, judging, and any progression or down-selection process.*

  - **Format:** A challenge run on the *All of Us* Researcher Workbench:
      - **Wearables required:** Every submission must use wearables data.
      - **Data combinations:** Each entry declares one of four combinations: wearables only; wearables + EHR and survey data (treated as one data type); wearables + CHEL data; or wearables + EHR and survey + CHEL data. Teams may enter one or several.
      - **Enforcing declarations:** The rules require each entry to use only its declared data types, and entries in line for a prize are verified before awards (see Technical Implementation).
      - **Organizer-prepared data:** To avoid misunderstandings about the outcome and leakage of future information, challenge organizers will prepare the cohorts, the prediction dates, and the outcome labels for training data.
  - **Participant task:** For each prediction date, defined as a day with at least 14 days of wearables data in the prior 30, teams output the probability that an ED or inpatient episode starts within the next 30 days, using only data dated before the prediction date. An episode is a run of ED or inpatient visit starts no more than 7 days apart. An inpatient visit counts only as part of a stay: a visit that ends after the day it starts, or inpatient visits on consecutive days. Some sites code recurring same-day encounters as inpatient visits, and without this rule one site supplies nearly half of all episodes.
  - **Expected submissions:** Teams may submit one model per data combination (wearables, EHR and survey, and CHEL data), up to four in total. For each submission:
      - **Code and models:** All code and models will be required to be submitted in *All of Us* workbench Google storage buckets, which can be shared between Controlled Tier workspaces across data releases, supporting development on V9 data and evaluation on V10 data. At the cutoff date organizers will make frozen copies into a V10 workspace. Teams’ submissions must manage dependencies, perform necessary data pre-processing, and generate predictions in a specified tabular output format for organizer inspection and evaluation. Phase 0 will finalize submission formats, including reproducible scripts and execution harnesses.
      - **Declaration** of the data types used.
      - **Report:** a short methods report (no more than 4 pages) describing the approach, the data types used and why, and an analysis of failure cases. The required contents are to be finalized in Phase 0.
  - **Eligibility:** Researchers with *All of Us* Controlled Tier access, which requires an institutional data use agreement and completed training and covers the wearables, EHR, survey, and CHEL data. Teams from ineligible institutions may participate through an eligible member, provided they follow all *All of Us* data use and results export policies. While some data combinations are available in the Registered Tier with fewer access requirements, these data are date shifted, preventing using dates to identify new episodes in V10 vs V9 data.
  - **Team rules:** Teams of up to 5, with one team per person.
  - **Judging and prizes:** Prizes go to the best absolute scores within each declared combination:
      - **Best wearables-only**, **best wearables + EHR and survey**, **best wearables + CHEL** and **best wearables + EHR and survey + CHEL:** the highest primary score among entries declaring that combination.
      - A combination requires at least 3 eligible entries to be awarded. We announce this at launch, so an unpopular combination goes unawarded.
      - A panel of clinicians (rheumatology, neurology) and data scientists reviews the top submissions' reports. The panel can disqualify a submission but does not reorder rankings.

## Evaluation Framework

*Define primary and secondary metrics, evaluation datasets, statistical methods, qualitative review where needed, success thresholds, tie-breaking, and requirements for robustness, calibration, generalizability, reproducibility, interpretability, fairness, and failure analysis.*

Only the primary metric, AUPRC as described below, will decide rankings and prizes. Everything else is computed by the organizers from the submitted predictions and reported alongside the rankings, so it adds no work for teams but provides additional valuable information on challenge results.

  - **Evaluation datasets:**
      - **Primary:** the V10 prospective holdout (prediction dates after the V9 data cutoff).
      - **Evaluation unit:** person-days, with every eligible prediction date scored.
  - **Primary metric:** Area under the precision-recall curve (AUPRC) for the pooled rare autoimmune cohort, which suits a positive rate of roughly 3% per 30-day window.
  - **Value of each data type:** The allowed combinations of data modalities provide a unique opportunity to assess the relative value of additional data modalities beyond wearables:
      - **Across the field:** To assess the potential impact of additional data modalities beyond wearables, we will compare the best score among entries using a data type against the best score among entries without it (e.g., the best wearables + EHR entry against the best wearables-only entry), compared by paired bootstrap. Because these are each group's best entries, no team can inflate the difference artificially, and it answers the question at the level of current methods.
      - **Within methods:** for teams that enter more than one combination, the difference between their own entries (e.g., their wearables + EHR entry against their wearables-only entry), summarized across teams. This shows how consistently added data helps, as context for the field-level result.
  - **Statistical methods:** 95% confidence intervals for AUPRC will come from bootstrap resampling of participants rather than person-days (1,000 resamples), so that repeat episodes from a single person do not inflate certainty. Each team is compared with the top entry in its combination by paired bootstrap; teams whose difference from the leader is not significant share first place, and the remaining teams are ranked by point estimate.
  - **Tie-breaking:** Better calibration (lower Brier score), then earlier final submission.
  - **Calibration:** Brier score for every submission.
  - **Site heterogeneity:** *All of Us* EHR data come from many health care provider organizations, each recorded as an obfuscated source code (src\_id), and coding and utilization practices differ between them. For each submission we will report the spread and variance of AUPRC across sites. This is scored and reported but not prized; a held-out-site evaluation is not feasible, since teams see every site in V9 and per-site counts of rare disease are small.
  - **Robustness:** Results per named disease (Sjögren syndrome, SLE, myasthenia gravis) where counts allow, and by amount of recent wear (14–20 vs 21 or more days in the 30-day window).
  - **Subgroups:** AUPRC and calibration by sex, age band, and race and ethnicity, wherever each subgroup has at least 20 participants.
  - **Interpretability and failure analysis:** Covered in each team's report, reviewed qualitatively by the panel for clinical plausibility.
  - **Data protection:** All metrics are computed inside the Workbench. Per *All of Us* policy, only aggregate results may be exported, with counts from 1 to 19 masked and no statistic derived from a masked count. It is possible that some models themselves may be exportable, but challenge organizers will take care to evaluate the potential for re-identification risk.

## Technical Implementation

*Describe the platform configuration, submission format, compute environment, security model, evaluation pipeline, anti-gaming controls, auditability, baseline implementation, and infrastructure constraints.*

  - **Platform configuration:** All work happens in Controlled Tier workspaces on the Researcher Workbench:
      - **Challenge workspace (organizers; shared read-only with registered teams):** the derived V9 tables (cohort, prediction dates, outcome labels, disease assignments), documentation, starter notebooks and baselines. Controlled Tier workspaces can be shared with any researcher who has Controlled Tier access [8].
      - **Team workspaces:** each team's own workspaces, as copies of the challenge workspace, for development on V9. Each team will work in a team-workspace-specific sharable Google bucket in-platform, and add organizers as read-only members for eventual evaluation and to assist teams with technical issues during office hours where necessary.
      - **Scoring workspace (organizers only):** where frozen submissions are run on V10.
  - **V10 as evaluation holdout:** Once V10 is released, Controlled Tier researchers can open it in their own workspaces, team members included. The holdout stays blind because frozen copies of team submissions will be made before V10 is released.
  - **Submission format:** As discussed above, teams will develop their solutions in shared Google workspace buckets, so that evaluators can make copies and execution on V10 data in a V10 evaluation workspace after the cutoff date.
      - **Code:** For ease of evaluation and reproducibility, we intend teams to submit a script-based analysis that manages dependency installation, data pre-processing, and production of predictions in tabular format. To facilitate team work, we intend to provide example baselines using both R and Python, and will investigate script-run notebooks as well.
      - **Model files:** kept in the team's workspace bucket alongside submitted code. This also supports the sharing of large model files, such as LLM or other deep learning models. Copies between Controlled Tier workspaces are supported [8].
      - **Declaration:** the data combination, and the resources requested (VM type and GPU type if required, estimated expected runtime and memory) within the published limits.
      - **Output:** one table with person ID, prediction date and predicted probability. A submission is rejected if any row is missing, any probability is outside \[0, 1\], or there are extra columns.
  - **Compute environment:**
      - **Scoring runs:** organizers run each submission on a Workbench VM in the scoring workspace, using the specified VM type and GPU if requested.
      - **Published limits:** published limits on scoring compute (for example, GPU type and hours per submission) keep inference costs bounded and the same for every team.
      - **Development costs:** teams pay for their own development compute; Workbench accounts start with $300 of credits. There is no practical way to cap what a well-funded team spends on training, and the rules will be transparent about this. Wearables data can be expensive to query due to its volume; we will provide sample code and baseline models that minimize costs, made possible by the small size of the rare disease cohort of interest.
  - **Evaluation pipeline:**
  - Freeze submissions: code and model snapshots, declarations, and reports shared with organizers.
  - After V10 is released, build the holdout labels using the same cohort, prediction date and outcome code as for V9, applied to dates after the V9 cutoff, for existing participants and for participants new to V10.
  - Run each submission once against the V10 CDR.
  - Validate the output tables.
  - Compute the primary and secondary metrics, bootstrap intervals and stratified results.
  - Verify the submissions in line for a prize (see Anti-gaming controls).
  - Export the aggregate results for dissemination (see Data protection).
  - **Anti-gaming controls:** Teams' code queries *All of Us* data directly, and V10 contains every outcome, so care must be taken to stop a model from looking ahead or reading undeclared data. We therefore trust by default and verify the winners, as many academic challenges do:
      - **Rules:** predictions may use only data dated before the prediction date, and only the declared data types.
      - **Example code for baselines:** the starter code will demonstrate data preparation following these rules. It makes compliance easy and accidental leakage unlikely, at no extra running cost.
      - **One submission per team per combination:** so a team cannot spread entries across many variants.
      - **Verify the winners:** every submission is run once and scored. Before prizes are announced, an organizer carefully reviews the code of each submission in line for a prize: the top entry in each combination and any entries sharing first place. The reviewer checks for data dated on or after the prediction date, undeclared data types and hard-coded data, assisted by LLM screening and, if Phase 0 testing shows it is feasible, the history of the queries the submission ran. A violation means disqualification, and the next entry is verified in turn.
      - **Built-in deterrents:** winners' code and reports are reviewed by the panel and published, and a model that sees its outcome would score suspiciously well.
      - **Limits:** entries below the prize line are not audited. Their scores are reported, and feed the comparison of data types, on trust, and the results are transparent.
  - **Security model:** All participant-level work stays inside the *All of Us* perimeter, in Controlled Tier workspaces. Export of results and models follows the Data protection rules under Evaluation Framework, aligned with standard *All of Us* policies on results export.
  - **Auditability:** For every scored submission, the scoring workspace keeps everything needed to rerun the score:
      - execution code and model checksums;
      - the input versions (CDR release and derived-table version);
      - run logs and random seeds;
      - verification notes for prize contenders;
      - The scoring code itself lives in a public repository with no data for transparency.
  - **Baseline implementation:** The organizer baselines described above are packaged in the submission format: code, requirements, and model files. They set the score floor, serve as a template for teams, and are the first submissions run through the pipeline.
  - **Infrastructure constraints:**
      - *All of Us* data is billed by data scanned, which makes the minute-level wearables tables expensive to query carelessly.
      - GPUs are available, at the scoring team's cost.
  - **Platform tests (first step of Phase 0):** Exercise the parts of this design most likely to fail:
      - reproducibility of code submissions across workspace environments;
      - whether the query history of a scoring run (tables read, query text) is easy to pull, to help verify winners;
      - whether a training slice of the data can be published as its own data collection under the *All of Us* perimeter policy [9]; this is not a requirement, but may simplify running the challenge and pave the way for future challenges on *All of Us* data.

## Participant Experience and Support

*Identify target participant communities and the documentation, tutorials, data dictionaries, starter code, baseline models, office hours, help desk, and accessibility support needed for successful participation.*

To be eligible for prizes or recognition, participants must agree that RAPID can use their solution after the challenge ends. “Use” means rare disease research, validation and program purposes. Participants keep ownership of their work, and RAPID will credit them whenever it uses a solution. Participants must also confirm that they have the right to share their solution and that it does not infringe anyone else’s rights. The use of the winning software solution will be provided to the program at cost.

**Target communities:**

  - Machine learning for health researchers working on time series, irregular sampling and foundation models.
  - Machine Learning for Health (ML4H)
  - ACM Conference on Health, Inference, and Learning (CHIL)
  - Digital biomarker and wearables groups.
  - Biomedical informatics groups already working in *All of Us*.
  - Rheumatology and neurology researchers with an interest in data.
  - NIH Rare Diseases Clinical Research Network (RDCRN)
  - Undiagnosed Diseases Network (UDN)
  - Trainees: graduate students and postdocs, through their institution's data use agreement.
  - **What we will reuse from *****All of Us*****:** The program already maintains:
      - Workbench documentation and the User Support Hub;
      - training required for Controlled Tier access;
      - tutorial and featured workspaces, including some covering wearables data;
      - the Data Dictionary and Public Data Browser;
      - its office hours.

The challenge materials link to these rather than duplicating them.

  - **What the challenge adds:**
      - **Challenge handbook:** the task, outcome and episode definitions, prediction dates, data combinations, submission rules, timeline, scoring and prize rules, in one place.
      - **Data dictionary for the derived tables:** cohort, prediction dates, labels, disease mapping (Mondo to OMOP), and how the cohort and labels were built. It links to the *All of Us* documentation for wearables, EHR, survey and CHEL data.
      - **Tutorials and starter code:** notebooks in the challenge data workspace showing how to load the derived tables and query wearables data cheaply, a worked example from features to a prediction table, and a code template showing how to submit.
      - **Baseline models:** the organizer baselines, with code and V9 validation scores.
      - **Example submission format:** packaging the baseline models in the same format teams will be submitting to expedite their development.
      - **Challenge office hours:** every two weeks during Phase 1, at alternating times for different time zones, plus a launch webinar and one session before the submission deadline. Sessions are recorded and captioned.
      - **Help desk:** Workbench access and billing questions go to the *All of Us* support desk. Challenge questions go to a challenge forum or mailbox, with answers that apply to everyone added to a public FAQ.
  - **Office Hours and Help Desk

    **Each challenge will hold scheduled virtual office hours, run by the challenge scientific lead and an evaluation engineer, with clinical or patient advisors joining at key points. Sessions will be weekly during the first month after launch, when questions about data, baselines and submissions come up most, then every two weeks for the rest of the challenge, with extra sessions before phase transitions and final deadlines. Topics will rotate: data walkthroughs, baseline code, evaluation metrics, and the clinical context for the rare disease problem. Topic will also cover questions submitted to the challenge organizers via a challenge support email prior to sessions. Sessions will be held at different times to fit participants in different time zones and posted with written summaries so teams that can’t attend live get the same information. Answers covered during sessions will go into the public FAQ so all teams get the same guidance.

  - **Accessibility Support

    **All participant-facing materials, including the challenge platform pages, rules, documentation, data dictionaries, tutorials and office hours, will meet Section 508 and WCAG 2.1 AA standards, to the extent supported by the challenge platform. That means screen-reader-compatible pages, captioned and transcribed videos, alt text for figures, and accessible formats for notebooks and documents. Participants can ask for accommodations through the challenge support email, such as live captioning, or alternative formats for materials, and a named accessibility lead will review those requests. To widen who can take part, the program will also provide plain-language summaries of each challenge’s rare disease context, and starter materials for participants without clinical backgrounds. Clinical providers will review public-facing materials to make sure they are clear and appropriate for the community.

## Incentives, Outreach, and Partnerships

*Recommend monetary and/or non-monetary incentives, communications and recruitment channels, patient and provider engagement, and partnerships that would strengthen participation, credibility, or downstream adoption.*

  - **Monetary incentives:**
      - **Prizes:** a prize for the winner of each awarded data combination (amounts to be set to the budget; for example, an equal amount per combination), with an optional smaller runner-up prize. Combinations with fewer than 3 eligible entries are not awarded, so the prize budget should assume some go unawarded. Some categories for prizes:
          - **Best Student Team**, to bring in and develop early-career talent
          - **Best Open Science Contribution**, for teams that release well-documented, reusable code, models or methods
          - Additional categories may be added in Q2.
  - **Non-monetary incentives:**
      - Co-authorship for top teams on the challenge overview paper.
      - Invitations to present at a results session, for example a workshop at AMIA or a machine learning for health venue.
      - Publication of winning methods as *All of Us* featured workspaces, with credit to the team.
      - A lasting benchmark for later papers to cite.
  - **Communications and recruitment:**
      - *All of Us* researcher newsletters and the Research Hub.
      - AMIA working groups.
      - Machine learning for health communities, as well as relevant mailing lists and preprint announcements.
      - The RAPID program's own channels.

Announce at least 8 weeks before Phase 1 opens, so that teams have time to get Controlled Tier access.

  - **Patient and provider engagement:**
      - Patient organizations for the named diseases (for example, the Sjögren's Foundation, the Lupus Foundation of America and the Myasthenia Gravis Foundation of America) and NORD for the rare disease community overall. They can review the outcome definition and how results are described, help explain what an early warning would mean to patients, and share the results.
      - Clinicians on the review panel, together with the patient organizations, can say which kinds of error matter most, such as how many false alarms would be acceptable.
  - **Partnerships:**
      - ***All of Us***** program and Data and Research Center:** V10 timing, scoring workspaces, policy review of exported results and model exports, and possible co-promotion.
      - **Verily Workbench:** for technical platform support.
      - **CHEL data team:** documentation of the area-level variables, and their own interest in seeing the data used.
      - **Academic rheumatology and neurology groups:** the clinical panel and later translational work.

## Execution Plan and Resources

*Provide a launch schedule, critical path, responsible parties, staffing, budget assumptions, approvals, dependencies, procurement needs, and operational plan through closeout and results dissemination.*

**Launch schedule (tentative, set by the V10 release, expected mid-2027):**

| **Period** | **Phase** | **Main work** |
| --- | --- | --- |
| Dec 2026 – Mar 2027 | Phase 0, preparation | Platform tests first (workflows, cross-workspace copies, evaluation execution); program approvals, rules and prize terms; announcement and pre-registration open by early February; final cohort and outcome definitions, derived tables, baselines, scoring pipeline; end-to-end test on a V9 split |
| Apr – Jun 2027 | Phase 1, open development | Teams develop; office hours; submissions freeze at the end, before V10 is released |
| V10 release + \~6 weeks | Phase 2, blinded evaluation | Build the V10 holdout labels, run submissions, compute scores, verify prize contenders |
| Following 2 months | Phase 3, analysis and reporting | Stratified results, panel review of reports, winners announced, results exported after masking |
| Following \~4 months | Dissemination and closeout | Results session, overview paper with the top teams, featured workspaces, archive of the scoring code and baselines |


**Critical Path and Dependencies**

The critical path runs through data access: partner commitment, data curation, scoring pipeline testing, and launch. Other dependencies include platform availability, ARPA-H legal review of the prize rules, recruitment of clinical and patient advisors.

**Responsible Parties and Staffing**

The following staffing roles are needed to provide adequate support for the challenge. Staffing peaks in Months 4–6 and drops during the challenge run.

| **Staffing** | **Responsibilities** |
| --- | --- |
| Challenge manager | Overall schedule, coordination and reporting to ARPA-H, outward communication (leaderboard and website management) |
| Challenge leads | Scientific design, evaluation and judging. |
| Data governance and partnerships leads | Agreements and partner relationships. |
| Engineering team | Platform, data pipeline and scoring |
| Community manager | Participant support |
| Legal, security and accessibility staff | Required reviews |
| Domain experts | Advising challenge leads |
| Clinical and patient advisors | Engaged throughout. |


**Budget Assumptions

**The budget assumptions covers personnel, prizes and participation stipends, platform (cost sharing) costs, data preparation and labeling, outreach and dissemination. This does not include publications, and registration fees for conferences. It assumes in kind partner contributions where possible. The team will confirm how prizes are paid with ARPA-H before launch.

| **Budget Item** | **Description** |
| --- | --- |
| Personnel | Staffing to provide support for the challenge.    See above table. |
| Platform (cost sharing) costs | Possible interagency cost sharing |
| Outreach and dissemination | Advertising, marketing, publication, conference attendance to reach target audiences |
| Prize | Amounts awarded to winners of various categories |


**Approvals

**Each challenge must clear these approvals before launch: ARPA-H plan acceptance; data readiness; rules and legal review; security and accessibility review; verification of the scoring workflow; and a final launch readiness review with ARPA-H authorization. Results will be certified before awards are announced.

**Procurement Needs**

Subcontract modifications will be the only procurement to accommodate the staffing during the challenges.

**Operational Plan**

During the challenge run, the team will provide office hours, and a designated email address to reach challenge teams for support. It will also guard against gaming and data leakage, manage rule or data changes openly, and send ARPA-H monthly status reports.

**Closeout and Results Dissemination**

When the challenge closes, the team will:

  - verify final results and reproduce the winning solutions
  - award prizes
  - release open-source code and benchmarks where required
  - share results through a challenge paper, conference presentations, a Winner Showcase webinar, the RAPID website, and plain-language summaries for patient communities

Top teams will be connected with partners for piloting and validation. The program will close with a final report to ARPA-H.

## Risks, Assumptions, and Open Decisions

*Identify scientific, data, legal, privacy/security, platform, participation, evaluation, and adoption risks; document key assumptions; and specify decisions or evidence needed before launch.*

**Risks**

  - **Scientific:** Wearables may carry little signal ahead of acute episodes in these diseases, or the signal may be swamped by prior utilization in the EHR. This is still a useful result, and the data-type comparison is designed to report it clearly.
  - **Data:** Fitbit wear is uneven and mostly absent before episodes (72% of episodes have no covered month). The cohort is skewed toward people who own and wear devices. Diagnosis codes may be loose (see Label quality below). CHEL variables are static snapshots at about 62-mile resolution. While rare autoimmune diseases comprise one of the largest available rare cohorts in *All of Us*, cohort size is nevertheless limited and sample size may preclude accurate predictions.
  - **Legal and policy:** Prize terms, or the *All of Us* program's agreement to organizer-run scoring, could be refused or delayed (see Approvals).
  - **Privacy and security:** Model exports could memorize participant data. Small subgroups invite derived small counts. Team repositories could carry participant data if notebook outputs are exported contrary to *All of Us *policy. Mitigations: keep all data preparation, team development, and evaluation inside the workbench platform. Counsel teams about policies and potential accidental leakage vectors such as notebooks pushed to Github with output data embedded.
  - **Platform:** While we have verified that code developed in a V8 workspace can execute in a V9 workspace via shared workbench storage in the same data release tier, this mechanism must be verified with *All of Us* as supported and planned for future releases as well. Workbench changes during the challenge could break the scoring pipeline. The V10 release date may move, in either direction.
  - **Participation:** Controlled Tier access takes time and is out of reach for some researchers. Compute costs fall on teams, and well-funded teams can spend more. The outcome is rare and noisy, which may discourage people. Some combinations may draw fewer than 3 entries.
  - **Evaluation:** The holdout is small (estimated to be about 500 episodes in about 300 participants using V8-\>V9 data), so confidence intervals will be wide and many teams may tie for first. Repeat episodes concentrated in a few participants or sites can dominate the score. Only prize contenders are verified in detail, but each submission requires manual execution by evaluators; a large number of teams and submissions may be difficult to manage.
  - **Anti-gaming review: **The nature of this challenge, involving per-day predictions per patient over time, necessitates rolling data filtration to ensure future data is not leaking into the prediction for any given day. We intend to evaluate submissions to ensure this with LLM assistance in code review, and will explore the possibility of helper functions for data pre-processing as part of baseline model development to assist teams in correct solutions.
  - **Adoption:** Results come from one research cohort with wearable devices and may not transfer to clinical populations or other devices.

**Assumptions**

  - V10 is released on the Workbench around mid-2027, with Fitbit, EHR and CHEL data continuing past the V9 cutoff.
  - Organizers can copy frozen model files into their own scoring workspace, run team code there on V10, and export aggregate scores under the dissemination policy.
  - Teams can obtain Controlled Tier access within the announcement-to-launch window.
  - The V9 split at the V8 cutoff is a reasonable stand-in for the size and makeup of the V10 holdout.

**Open items and decisions needed before launch:**

  - **Label quality:** Diagnosis counts look high relative to known prevalence (e.g., Sjögren syndrome in 5,474 V8 participants). This may reflect enrollment that over-represents people with chronic disease, loose coding, or both. Requiring codes on at least 2 dates, or a specialist visit or disease-specific medication, would tighten labels at the cost of cohort size.
  - **Localized scleroderma:** The disease is largely skin-limited, and in V8 its diagnosis dates looked unreliable (more covered episodes before diagnosis than after; this no longer holds in V9). We propose keeping it in the pooled cohort only, not as a named sub-cohort.
  - **Outcome coding across sites:** Visit types are coded differently across EHR sites. The inpatient-stay rule removes the worst case, but one site still records stays as runs of same-day inpatient visits, and another has many repeat ED visits in a few participants (254 episodes in 26). We need to decide whether to keep ED and inpatient together or use ED visits alone (1,615 covered episodes; a holdout of roughly 400), and whether to limit how much any one participant can weigh in scoring.
  - **V10 and HealthKit:** The counts above are from the V9 Controlled Tier CDR and Fitbit only. V9 adds Apple HealthKit data as a separate dataset (about 19,900 participants, 4,067 of them also with Fitbit). In our cohort, HealthKit covers 774 more ED or inpatient episodes (261 persons) beyond Fitbit's 2,244 (789 persons). Most of that coverage comes from phone or other-app data such as step counts rather than an Apple Watch: watch data alone covers 199 episodes and starts only in 2020. HealthKit also differs from Fitbit in data types and sources (more than 100 device and app makers), and some rows carry placeholder 1969/1970 timestamps. As such we plan to keep Fitbit as the basis for the cohort and coverage rule.
  - **Verifying winners:** Decide what the review of prize contenders covers (code, query history of their runs if available), and whether LLM-assisted screening can be performed safely on submission code for anti-gaming and overall evaluation purposes.
  - **Report contents:** Settle the required sections of the team report.
  - **Visit types:** Decide whether observation stays (visit concept 581385) count as acute episodes.
  - **Incentives:** Set prize amounts, and whether there are runner-up prizes.
  - **Approvals:** Get *All of Us* program agreement on organizer-run scoring and on results export, plus prize terms from the funder, before the announcement.
  - **Freeze date:** Fix it against the earliest plausible V10 release, confirmed with the program.

## References

1. Patten, T. *et al.* The All of Us Research Program’s wearables dataset. *Nat. Med.* **32**, 2302–2310 (2026).
2. Our Largest Genomic Dataset: Curated Data Repository version 9. *User Support* https://support.researchallofus.org/hc/en-us/articles/50653909888788-Our-Largest-Genomic-Dataset-Curated-Data-Repository-version-9.
3. Radin, J. M., Wineinger, N. E., Topol, E. J. & Steinhubl, S. R. Harnessing wearable device data to improve state-level real-time surveillance of influenza-like illness in the USA: a population-based study. *Lancet Digit. Health* **2**, e85–e93 (2020).
4. Quer, G. *et al.* Wearable sensor data and self-reported symptoms for COVID-19 detection. *Nat. Med.* **27**, 73–77 (2021).
5. Wang, W. K. *et al.* Beyond the Clinic: A Large-Scale Evaluation of Augmenting EHR with Wearable Data for Diverse Health Prediction. in *Machine Learning for Health Symposium* 295–309 (PMLR, 2026).
6. Saez-Rodriguez, J. *et al.* Crowdsourcing biomedical research: leveraging communities as innovation engines. *Nat. Rev. Genet.* **17**, 470–486 (2016).
7. Critical Assessment of Genome Interpretation Consortium. CAGI, the Critical Assessment of Genome Interpretation, establishes progress and prospects for computational genetic variant interpretation methods. *Genome Biol.* **25**, 53 (2024).
8. Access control & sharing. *Verily Workbench* https://support.workbench.verily.com/docs/guides/workspaces/access\_control\_and\_sharing/ (2026).
9. Perimeter policy. *Verily Workbench* https://support.workbench.verily.com/docs/guides/governance/perimeter\_policy/ (2026).

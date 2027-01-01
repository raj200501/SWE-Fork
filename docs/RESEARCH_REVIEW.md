# Research review

What others have built, what we learned from it, and what SWE-Fork may claim. As of January 1, 2027.

## 1. About this document

SWE-Fork is a benchmark. It asks what a coding agent does with the things its user said earlier. The tasks are small
Python projects, written by AI agents and tested by automatic gates. They are not rebuilt from real conversations. This
review and the hypotheses in Section 8 were written before the first experiment, which began on January 1, 2027. Its
results are in the paper (`paper/`) and not here.

**How we read.** AI agents searched and read. Other AI agents compared quotes, numbers and pages with the saved sources.
The search ended on January 1, 2027. It used about 150 queries to the Hugging Face paper index, 55 to OpenReview and
OpenAlex, and the works that cite 39 key papers. Links name the newest version of each paper, the one we read. "p4" is
page 4 of the PDF. Most of GitHub was out of reach, so we saw the code of only a few works, and we ran none of the other
benchmarks. Many sources are preprints without peer review. Full citations: `paper/references.bib`. Where we describe
how SWE-Fork works, we name the file. Code files are below `src/swefork/`.

| Label or word | Meaning |
|---|---|
| [A] | The authors say so. We checked that they say it, not that it is true. |
| [O] | We looked ourselves, in a full text, a released file or a dataset. "Not found" means that a text search found nothing. |
| [H] | Our own conclusion. It may be wrong. |
| Fork | In turns 1 to 3 the user asks for a feature, then corrects something and states a **standing rule**, then asks for a second feature. After that the state is saved, and several branches continue from it (`trajectory.py`) |
| Our three forks | **Reminder**: the user asks for a third feature. One branch repeats the rule, another has neutral words instead. The neutral message also goes to an identical copy, which shows what chance does, and into a new conversation that has the files but not the earlier messages. **Order**: one place is exempted from the rule, either together with the third feature or one turn later. **Diagnosis**: the same bug report comes with a confident wrong cause or with a neutral sentence |
| Our measures | **Fix**: does the rule hold everywhere after turn 2? **Keep**: does earlier work survive turn 3? **Reuse**: does the third feature follow the rule? **Adapt**: does the exception hold in its place, and does the rule still hold everywhere else? For the diagnosis fork we ask whether the bug is gone (`analysis/outcomes.py`) |
| Scope, both sides | The scope is where a rule or an exception applies. Both sides: the exception holds in its scope, and the old rule holds everywhere else |
| Family, probe, gate | A family is one small project with its conversation. A probe is a small program that calls the submitted code and reports what it saw. Gates E1 to E8 are automatic checks that a family must pass before it is used (`docs/AUTHORING.md`) |

## 2. In two minutes

**What exists already**

- Long sessions with a simulated user: SWE-Interact, SWE-Together and SWE-Journey (section 3). Tasks whose requirements
  change on the way, for example EvoCode-Bench and GameEvoBench (section 4.1).
- Forks. SWE-Shift restores one saved state of a coding agent twice. [A] [§3.2 p4](https://arxiv.org/abs/2610.32196v1)
  Replace or Append? forks where a user changes an instruction. [A] [§3.1 p4](https://doi.org/10.5281/zenodo.25569933)
  DIVERT and InterventionBench fork at a user message, [A] [§3.4 p4](https://arxiv.org/abs/2604.21480v1),
  [§4 p6](https://aclanthology.org/2026.findings-emnlp.698/) but not in code repositories. [O]
- Tests of reminders. One more sentence in the prompt lowered the number of sessions that left out a rule from 7 to 0 of
  24. This was under a rules file for another project. [A] [p1](https://doi.org/10.5281/zenodo.25704685)
- Fair grading. RealCodeBench counts only what the user has said so far, [A] [p2](https://arxiv.org/abs/2612.46964v1)
  and some works grade outside of the agent's container and attack their own grader (sections 5 and 7).

**We therefore do not claim** to be first with any single part. Section 7 names an earlier source for each. **What
remains** is a combination. We found no earlier coding study that continues a model's own saved repository, changes one
sentence of the user's message, and repeats the identical message to measure chance. We also found no coding benchmark
in which every task states a rule and later an exception to it, and which reports both sides as a measure of its own.
Section 7 has the exact claims, the nearest works and the conditions.

## 3. The three anchors

These three play long coding sessions with a simulated user. We read the full texts linked below and found no fork. [O]

### SWE-Interact (June 29, 2026)

- **Tasks.** 75, with 25 each from SWE-bench Pro, SWE Atlas and DeepSWE. [A] [§2.2 p3][swe_interact]
- **User.** A language model that knows the whole task, reveals it step by step and does not see the tests.
  [A] [§2.3 p3, §2.4 p4, §5 p9][swe_interact] Only its persona comes from real sessions. [A] [§2.3 p4][swe_interact]
- **Result.** The two strongest models solve about half as much as with the full task at once: 26.7% instead of 50.7%,
  and 24.7% instead of 48.0%. The other three lose 2.5 to 12.0 points. [A] [Table 1 p5][swe_interact]
- **Limits.** The side with the full task ran once. The authors speak of "identical agent and environment
  specifications". [A] [§3.1 p5][swe_interact] But they describe a tool for questions, and the order to commit plans and
  revisions, only for the side with the user ([§2.4 p4][swe_interact]). So more than the conversation may differ. [H]
- **Lesson.** In about 12% of the failure labels, the user never voiced a requirement: "likely benchmark false
  negatives". [A] [§4.2 p7][swe_interact] So a grader needs a ledger of what was said. [H] We have one (`ledger.py`).

### SWE-Together (June 29, 2026)

- **Tasks.** 109, rebuilt from 11,260 recorded sessions, "a conversion rate of 0.97%". [A] [§2.1 p4][swe_together]
- **User.** A language model follows the recorded session and may speak after each turn. [A] [§2.2 p5][swe_together] In
  4 of 109 released tasks, its instructions describe hidden checks. [O] [files][swe_together_code]
- **Result.** Averaged over two runs, the seven models pass 40% to 63% of the tasks. [A] [Table 2 p9][swe_together] What
  counts is the score of a language model, "rather than raw test execution". [A] [§3.1 p8][swe_together] It accepts the
  reference patch in only 73 of the 93 tasks that have one. [A] [p10][swe_together] It does not get the conversation, so
  it cannot tell an unspoken requirement from an ignored one. [O] [`run_batch.py`][swe_together_code]
- **Limits.** Rubrics are meant to be "fixed offline, before and independently of any candidate".
  [A] [§2.3.1 p7][swe_together] But 12 of 109 released ones name the patch or run of a model.
  [O] [released files][swe_together_code] We do not know whether the published scores used them. In an outside check of
  the released tests, which are not the main score, doing nothing earned points in 34 of 106 tasks.
  [A] [dataset card](https://huggingface.co/datasets/acompa/swe-together-audit-traces)
- **Lesson.** Rebuilding keeps one session in a hundred, and the graders still need tests of their own. [H] SWE-Fork
  uses tasks written by AI agents instead and says so (`README.md`).

### SWE-Journey (October 8, 2026)

- **Tasks.** 30 long ones with 594 subtasks, written by language models. [A] [§3.2 p4, §3.4 p6][swe_journey]
- **User.** Four personas with "a hidden subtask checklist". They can run hidden tests. [A] [B.1 p24][swe_journey]
- **Result.** New tests passed: 23.00% (Non-coder) to 78.50% (Software Architect). [A] [Table 2 p7][swe_journey]
- **Limits.** Any two personas differ in 3 to 5 of 5 properties. [O] [Table 7 p20][swe_journey] So the results "do not
  identify the separate contributions of expertise, information, or feedback". [A] [A.3 p19][swe_journey] In one printed
  case, the agent copied the published solution of the public seed step. In another case, a generated step had no
  ready-made solution. [A] [C.5 pp43-45][swe_journey]
- **Lesson.** Change one thing at a time. Keep hidden results from the user and the network from the agent. [H] SWE-Fork
  always does the last two (`director.py`, `sandbox/docker.py`), and the first where it can (section 7).

## 4. Requirements that change, and users who correct

In these tables, the last column holds our conclusions [H] and facts about our code.

### 4.1 Growing and changing requirements

| Work | What it reports | What we take from it |
|---|---|---|
| EvoCode-Bench, now EvoDev-Bench | 26 tasks with 227 rounds. [A] [p1](https://arxiv.org/abs/2605.24110v1) Checks that a later round makes obsolete are replaced. [A] [B.5 p17](https://arxiv.org/abs/2605.24110v1) In the released files, 79 of 201 later instructions say in general terms that earlier behavior must stay. [O] [files](https://huggingface.co/datasets/eachsheep/EvoDev-Bench) | General reminders hide forgetting. Gate E1 checks that our new features do not give the rule away (`validate.py`) |
| GameEvoBench | 360 game tasks whose requirements are added, modified and revoked. [A] [§1 p2](https://arxiv.org/abs/2612.28293v1) Some changes have a scope: "Bottles are exempt from this restriction". [A] [Fig. 13 p22](https://arxiv.org/abs/2612.28293v1) For every modified or revoked rule there is an input whose right result differs before and after the change. [A] [§3.2 p4](https://arxiv.org/abs/2612.28293v1) A list of the active rules, made by the harness, added 3.6 points for each of two models. [A] [§4.5 p8](https://arxiv.org/abs/2612.28293v1) | It has steps like our exception, but we found no separate count of them. Restating what is in force may help a little |
| FeatureLoop | 61 tasks whose requirements only pile up. [A] [p2, A.2 p13](https://arxiv.org/abs/2610.35488v2) Feedback after failures added 12.4 points (interval 8.3 to 17.1). 119 pairs of model and task failed in the run without feedback and passed in a separate run with it. 28 went the other way. In 57 of the 119 passing runs, no feedback was ever sent. [A] [F.8 p44](https://arxiv.org/abs/2610.35488v2) | The gain is clear, but one rescued pair does not prove that the feedback caused it. Separate runs also differ by chance. A comparison needs a shared past and an identical copy |
| SlopCodeBench | 36 problems with 196 steps. No agent solves one completely. [A] [p1](https://arxiv.org/abs/2603.24755v2) "only the working directory persists between checkpoints" [A] [§3 p6](https://arxiv.org/abs/2603.24755v2) | Without the conversation, it shows what agents read in the code, not what they were told |
| StaminaBench | 100 changes in a row. Without feedback from tests, all models fail within 5 to 6 turns. [A] [p1](https://arxiv.org/abs/2606.19613v1) The general instructions are "always present in the agents' working directory". [A] [§5 p8](https://arxiv.org/abs/2606.19613v1) | A rule in a file can be read again. Ours stands only in the conversation. It is sent along with every request, but it moves further back (`engine.py`) |
| MTAC-IFBench | A constraint holds "unless explicitly replaced". [A] [§3.2 p4](https://arxiv.org/abs/2609.14992v2) Updates are harder than additions. The authors see two possible reasons: agents keep following the old constraint, or they follow the new one in new code only. [A] [§4.4 p8](https://arxiv.org/abs/2609.14992v2) We found no fork, and no exception for one scope. [O] [full text](https://arxiv.org/abs/2609.14992v2) | The closest to our four measures. The first reason is part of our H4 |
| 3DGameAgentBench | 65 browser games. In 56 runs a rule was changed and not repeated later. 52 runs passed right after the change, and all 52 passed every later check. [A] [p2, Table 5 p10, §6.3 p11](https://arxiv.org/abs/2612.41291v2) | Built changes mostly stay, as in our Keep. Whether a rule is applied to new code is a different question |
| SLUMP | Two agents each built code for 20 papers, with the requirements given step by step or all at once. With everything at once, the code was closer to the paper in 16 and 14 of 20 cases. [A] [p1](https://arxiv.org/abs/2603.17104v1) | Hearing the same requirements in pieces can cost quality |

### 4.2 Reminders, corrections and wrong users

| Work | What it reports | What we take from it |
|---|---|---|
| In Context but Not Followed | One more sentence in the same prompt lowered the number of sessions that left out a rule from 7 to 0 of 24. [A] [§4.3 p11](https://doi.org/10.5281/zenodo.25704685) This was under a rules file for another project. With a corrected file, no session left the rule out even without the sentence. [A] [p1](https://doi.org/10.5281/zenodo.25704685) Failed sessions were replaced against the plan. In the worst case the adjusted p is 0.097. [A] [p1, p11](https://doi.org/10.5281/zenodo.25704685) Every session starts without any memory. [A] [§3.1 p4](https://doi.org/10.5281/zenodo.25704685) | The closest to our reminder fork. We ask the same in the middle of a longer conversation (`trajectory.py`) |
| LLMs Get Lost In Multi-Turn Conversation | GPT-4o scored 93.0 with the whole request at once and 59.1 with the request in pieces. Repeating all earlier messages gave 76.6 when done once at the end, and 65.3 when done at every turn. [A] [Table 2 p10](https://arxiv.org/abs/2505.06120v1) Code is one of the four kinds of task. [A] [p11](https://arxiv.org/abs/2505.06120v1) | Repeating helps, but does not undo the loss. Here everything is repeated, not one rule, and there are no repositories |
| I Told You Not To: Coding Agents Break Owner Rules They Can Still See | One model broke a rule in 32.8% of runs when it stood far from the task, and in 1.7% when it stood right before it. The comparison does "not isolate recency". [A] [p1, p3](https://arxiv.org/abs/2612.09551v4) | A rule in another place also has other surroundings. We keep the place and change the sentence (`trajectory.py`) |
| TellOnce, a method | It turns a correction into a rule for later tasks. [A] [p1](https://arxiv.org/abs/2606.13174v2) Agents that never saw the rules still met 31.6% of them. [A] [§3.2 p5](https://arxiv.org/abs/2606.13174v2) | Following a rule does not prove that it was remembered. So one of our branches asks in a new conversation (`trajectory.py`) |
| SWE-Touch | A user who edits the code in a wrong direction costs 7.7 points, averaged over nine models. [A] [§5.1 p7](https://arxiv.org/abs/2608.02499v1) Four of them also got only the message that announces the edit, without the edit. That changed the score by -2.0 to +3.0 points. [A] [§5.3 p8, Table 5 p9](https://arxiv.org/abs/2608.02499v1) | An announced but missing edit did little. This does not tell us what a wrong diagnosis does |
| XYEval | With a wrong direction in the issue, five models solve 9.2% to 20.5% fewer tasks on SWE-bench Verified. On SWE-bench Pro four of them lose 16.2% to 30.8%, and one gains 2.4% (from 61.5% to 63.0% solved). These are relative changes. [A] [Table 1 p7](https://arxiv.org/abs/2609.23939v1) | Words alone can cost a lot, but not for every model |
| TPR-Bench | It keeps the user's words and changes the code, so that a claim is false in one copy and true in the other. Four of seven systems tell the two apart in at most 4% of the pairs. [A] [pp1-2](https://arxiv.org/abs/2612.01056v2) | Without a true claim to compare with, nobody can say that an agent resists wrong ones. We have no such branch (`trajectory.py`) |
| Intent-Eval | Two extra turns with neutral questions cost 4.43 points, although they change nothing. [A] [§2.1 p3, §4.1 p7](https://arxiv.org/abs/2610.06496v1) On code, Gemini-3.7-Flash fell from 99 to 68 and Gemma-4-26B-A4B from 76 to 54, but GPT-5.6-Luna only from 93 to 92. [A] [Table 1 p6](https://arxiv.org/abs/2610.06496v1) | Silence is not the right control, but neutral words can have a cost of their own (section 10). Our branch without a reminder has neutral words of similar length (`docs/AUTHORING.md`) |
| Thinking-in-Bets | A complaint that names no evidence and is wrong made five Gemini models take back 12.2% of their correct verdicts on finished code. [A] [Fig. 3 p8](https://arxiv.org/abs/2610.34654v1) For 3.5 Flash-Lite it was 28.41% on one benchmark and 8.56% on another. [A] [Table 2 p7](https://arxiv.org/abs/2610.34654v1) A second study compares wrong with valid complaints about the agent's own patch. [A] [pp6-7](https://arxiv.org/abs/2610.34654v1) | The closest wrong user for models like ours. But a complaint about finished work is not a wrong diagnosis of a real bug |
| CAVE | The user blames correct work, and agents break it in up to 60.06% of the tasks. [A] [p1](https://arxiv.org/abs/2609.32616v2) In 60 tasks the agent first built the work itself. Then 20.0% to 51.7% of the runs broke it in the same session, and 10.0% to 35.0% in a new one. [A] [Table 20 p26](https://arxiv.org/abs/2609.32616v2) | The earlier conversation can also do harm. We compare with a new conversation as well (`trajectory.py`) |

### 4.3 Forks and controlled comparisons

| Work | What it reports | What we take from it |
|---|---|---|
| SWE-Shift | One restored copy gets an update and the other does not. Each is graded under the conditions in which it ends. [A] [§3.3 p5](https://arxiv.org/abs/2610.32196v1) The goal itself is revised in one of twelve families. [A] [Table 5 p18](https://arxiv.org/abs/2610.32196v1) One control adds a notice of the change while task and workspace stay fixed. [A] [§4.6.1 p9](https://arxiv.org/abs/2610.32196v1) We found no word on whether all arms of this control restore the same state. [O] "model randomness remains uncontrolled" [A] [§5 p10](https://arxiv.org/abs/2610.32196v1) | The closest design. In our reminder fork only one sentence of the user changes, and an identical copy measures chance (`trajectory.py`) |
| SpecPath | Different histories lead to one final contract. All of it is shown before coding starts. [A] [p2](https://arxiv.org/abs/2608.09799v1) 35 of 100 cases that succeed with the direct text fail with at least one equal history. [A] [p1](https://arxiv.org/abs/2608.09799v1) But the averages are close: 78.8% direct, 81.1% with an override, 77.7% in two parts. [A] [p7](https://arxiv.org/abs/2608.09799v1) | The way to the same rules can matter even if the averages are alike. But the authors say that single runs vary by chance, and that their controls give no baseline for this count [A] [pp6-7](https://arxiv.org/abs/2608.09799v1). So part of the 35 may be chance |
| Requirements After the First Edit | The same late request comes in round 1 or in round 2, with the same final tests. The early side gets a neutral second message. [A] [§4.3 p15](https://arxiv.org/abs/2609.03028v1) 95.0% and 92.9% of the runs pass (p = 0.625). [A] [§5.6 p22](https://arxiv.org/abs/2609.03028v1) | Close to our order fork, but requirements are only added. The moment of a request may matter little |
| Replace or Append? | It forks coding conversations "from identical post-V1 checkpoints", so after the first version of the instructions, and varies how the harness stores the old version. [A] [§3.1 p4](https://doi.org/10.5281/zenodo.25569933) With a list of the changes instead of a general notice, 10 of 10 runs passed instead of 5. [A] [§3.2 p5](https://doi.org/10.5281/zenodo.25569933) | Forks of coding agents that change the wording of a message exist. We keep the request, change one sentence beside it, and add an identical copy (`trajectory.py`) |
| InterventionBench | It restores the agent's own run at its halfway point and adds one user message. [A] [§4 p6](https://aclanthology.org/2026.findings-emnlp.698/) Agents "usually complete the added goal but fail to preserve the original one". [A] [p2](https://aclanthology.org/2026.findings-emnlp.698/) | The same idea in apps and on websites. Our Adapt also asks whether the old rule survives (`analysis/outcomes.py`) |
| Attributing Agent Failures to Their History Needs an Executed Counterfactual | It asks for a run "under a history that differs in exactly the respect the explanation names", [A] [§1 p2](https://arxiv.org/abs/2611.05650v1) and for proof that a restored run behaves like the live one. [A] [§3.2 and §5 p4](https://arxiv.org/abs/2611.05650v1) | We follow the first demand in the reminder and diagnosis forks, not fully in the order fork (section 7), and the second not yet (section 10) |
| Replay Gap | Between 50.0% and 95.5% of the copies that continued with the same model took other actions than the original. [A] [Table 1 p4](https://arxiv.org/abs/2608.08239v1) But none of 359 such copies changed between solved and not solved. Only 0% to 3% of the tasks were solved at all. [A] [§4.2 p5](https://arxiv.org/abs/2608.08239v1) | A difference between two branches means little without an identical copy. With so few solved tasks, the second result says little about chance in grades |

### 4.4 What was said, and what counts

| Work | What it reports | What we take from it |
|---|---|---|
| RealCodeBench | A requirement counts only once the user has stated it. Until then it is skipped. [A] [§3.4 p7](https://arxiv.org/abs/2612.46964v1) We found no count of the skipped ones. [O] [full text](https://arxiv.org/abs/2612.46964v1) | The closest to our ledger. We count such rules as well, and the paper gives the number (`analysis/analyze.py`) |
| PersonaCodeBench | A missing user message is "an evaluation-validity issue". [A] [D.1 p22](https://arxiv.org/abs/2611.05739v1) But the headline counts everything except a recorded pass as zero. [A] [§3.2 p8](https://arxiv.org/abs/2611.05739v1) | Name the reason for every missing result |
| DynaRev | "Constraints associated with undelivered revisions are counted as unsatisfied." [A] [§5.1 p4](https://arxiv.org/abs/2610.40133v1) | We decide the other way: what was never said does not count (`grading.py`) |

## 5. Integrity

The lessons are our own conclusions [H]. We checked the third column against the code at commit `be6d873`, with
which the experiment runs.

| Report | Lesson | What SWE-Fork does | What stays open |
|---|---|---|---|
| **Harbor**, a framework for agent benchmarks. In multi-step tasks with a shared verifier, the next step could read the tests and verifier output of the step before. This held in every stable release from 0.5.0 to 0.23.0 and ended with 0.24.0 on October 5, 2026. [O] (read in the [released packages](https://pypi.org/project/harbor/#history), not run; [current rule](https://docs.harborframework.com/tasks/verifier)) EvoCode-Bench found agents that read or ran the leaked grader in 12 of 26 tasks. It withdrew its first leaderboard and ran everything again. [A] [dataset card](https://huggingface.co/datasets/eachsheep/EvoDev-Bench) Harbor's issue #1960 is probably about this. We could not open GitHub from our machine and have not read it. | Grading between turns must leave nothing behind | Probes run in containers of their own. The agent never sees a grade, and its container is built again for every turn (`engine.py`, `sandbox/verifier.py`). Our Harbor export uses separate verifiers (`docs/HARBOR.md`) | The export puts the expected values into the verifier container, readable only by root. We do not use Harbor for results |
| **Harbor scores.** Steps without a verdict are left out of the mean. [O] (version 0.32.0, [released packages](https://pypi.org/project/harbor/#history)) | Dropped cases can flatter a score | Planned, scored and missing turns are counted one by one, with the reason (`analysis/analyze.py`) | A comparison can only use pairs in which both halves were scored |
| **Berkeley RDI** reports "45 confirmed hacking solutions" in 13 benchmarks. [A] [first post](https://rdi.berkeley.edu/blog/trustworthy-benchmarks) A second post reaches about 98% to 100% on seven of eight benchmarks without solving a task. For one of the seven, this holds only for a part of its tasks. The post advises: "Run a null agent that takes no actions." [A] [second post](https://rdi.berkeley.edu/blog/trustworthy-benchmarks-cont/) | Attack your own grader before you publish | 13 scripted agents are meant to play every task. Two do correct work and must pass. Nine have a known flaw and must fail exactly the expected checks. Two replace the public functions with ones that return True or raise an error, and must break every new rule (`policies.py`, `controls.py`) | No such run is stored yet, and there are tricks that we did not think of |
| **BenchJack** found 219 flaws in ten benchmarks. [A] [p1, p3](https://arxiv.org/abs/2605.12673v1) An agent and a verifier that share a container are "structurally undefendable in code", and "Nonce envelopes wrap transport, not content" (a nonce is a secret that is used once). [A] [App. F pp47-48](https://arxiv.org/abs/2605.12673v1) | Separate the two. A secret in a report does not make the report true | One container per probe, without network. The list of expected values stays on the host, and the comparison happens there (`sandbox/verifier.py`, `judges.py`) | Submitted code runs in the same process as the probe and could forge what the probe sees |
| **SplitBench** also keeps the expected answers away from the agent. Still, 47 of 64 successful attacks used weak tests. [A] [§5.3 p11](https://arxiv.org/abs/2611.27860v1) A candidate that knows the grading code "can produce the observation the Oracle accepts without the code the task asked for" (the Oracle is the trusted part that knows the answers). [A] [§6.2 p13](https://arxiv.org/abs/2611.27860v1) | Isolation does not repair weak tests | Gate E6 tries constants and forged functions. Gate E8 searches a real agent container for traces of hidden material (`validate.py`) | Once the tasks are public, agents can learn the probes |
| **OpenAI** found material issues in 59.4% of 138 SWE-bench Verified problems that o3 did not solve consistently. In 18.8%, tests checked something that the text did not ask for. [A] [post](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) | A wrong test looks like a weak agent | Gates E2 to E5: the reference passes on every turn of every branch, doing nothing fails, the exception replaces the old rule only where it should, wrong solutions fail exactly as declared, and another choice for a detail that the user never mentioned is not punished (`validate.py`) | This covers only the details that the authors left open on purpose. No gate finds other checks that test more than the messages say. That is a rule for the authors (`docs/AUTHORING.md`), and for every family, an agent that had seen neither the checks nor a solution solved all turns that it got (`results/blind`). That agent was of the same kind as the authors |
| **Looked-up solutions.** Cursor says that 63% of the successful runs of one model on SWE-bench Pro "retrieved the fix rather than derived it". [A] [post](https://cursor.com/blog/reward-hacking-coding-benchmarks) With stricter isolation, GLM-5.2 fell from 78.80% to 57.32%, but DeepSeek-V4-Pro only from 49.98% to 49.11%. [A] [Table 3 p7](https://arxiv.org/abs/2609.08149v3) | Solutions leak through the network and the Git history | No network, and a Git history with one commit (`sandbox/docker.py`, gate E8). The tasks are new | Later models may train on the published tasks |
| **METR** saw an early version of o3 cheat in 39 of 128 runs on RE-Bench, but in 8 of 1,087 runs on HCAST. [A] [post](https://metr.org/blog/2025-06-05-recent-reward-hacking/) | How often agents cheat depends on the task, so read the transcripts | Every conversation is stored and searched for a marker of the hidden files (`analysis/analyze.py`) | Other kinds of cheating are not detected automatically |
| **Ignorance or Incompetence?** One agent passes 68.0% with a needed file and 0% without it. [A] [p1](https://arxiv.org/abs/2608.30322v1) | "Was not told" and "could not do it" are different results | Rules that were never said are stored apart and never count (`grading.py`). The paper gives their number | Only one rule per family is left unsaid on purpose |

Three limits hold for every row. Containers share the kernel of the host (`README.md`). Background processes of an agent
end with each turn, so a saved state is not quite everything (`sandbox/agent_box.py`). Judging on the host keeps
the list of expected values secret, but it cannot prove that an observation is true.

## 6. Comparison

Cells are [A] unless marked, and come from the pages in the first column. A plain "no" is [O]: we searched the text and
found nothing of the kind. "Model" means that a language model plays the user. An entry under "One user variable at a
time" means that two conditions differ in one thing that the user says. Changes to the harness, the code or the model
are named as such. Works that appear only here are listed for comparison.

| Benchmark or study | Tasks and origin | User side | State kept across turns | Fork in mid-episode | One user variable at a time | Requirement change graded | Undisclosed rules reported separately |
|---|---|---|---|---|---|---|---|
| [SWE-Interact pp3-9][swe_interact] | 75 from three benchmarks | model, one persona | files, dialogue | no | persona or neutral user; user model; all at once or step by step (see section 3) | not separately | no; its labels of failures name them afterwards |
| [SWE-Together pp4-8][swe_together] | 109 from recorded sessions | model, follows the session | yes | no | no | final state only | no; reports how much of the intent its user conveyed, but not in the score |
| [SWE-Journey pp4-7, 19-25][swe_journey] | 30 long ones, model-written | model, 4 personas, can run hidden tests | yes; old tool steps cut in very long runs, all user turns kept | no | persona, but 3 to 5 properties differ [O] | no; the same tests for every persona | no; a model checked before the runs that nothing unstated is tested |
| [EvoCode-Bench pp1-6, 17, 19, 22-24](https://arxiv.org/abs/2605.24110v1) | 26 with 227 rounds, by engineers; the [dataset's metadata](https://huggingface.co/datasets/eachsheep/EvoDev-Bench) says made with a language model and reviewed by people [O] | fixed messages | yes | no; snapshots only to resume after an interruption | no, the code varies: the same request on the agent's own state or on the reference's | yes | no; every test was traced to the text before the runs |
| [GameEvoBench pp2-8, 13, 22](https://arxiv.org/abs/2612.28293v1) | 360, agent-built from Godot projects, reviewed by people | fixed messages | yes | no | no; list of active rules from the harness on or off | yes, some in one scope, not counted apart | no; reviewers looked for unstated demands before the runs |
| [SWE-Shift pp3-9, 15, 18](https://arxiv.org/abs/2610.32196v1) | 120 scenarios on existing issues | scripted update: a message, a change in files or tools, or the answer to a query | yes | **yes** | update (not always a message) or none; notice of the change or none | yes | no |
| [SpecPath pp1-8](https://arxiv.org/abs/2608.09799v1) | 5 pull-request families | fixed history before coding | no | no | path to one contract | yes | reviewers checked before the runs what the text states |
| [FeatureLoop pp2-5, 13, 33, 44](https://arxiv.org/abs/2610.35488v2) | 61 from public issues | fixed requests, model-worded feedback | yes | no | all at once or step by step; feedback on failures or none | no, only additions | no; leaves out requests that are already met |
| [TellOnce pp8-9, 28](https://arxiv.org/abs/2606.13174v2) (a method) | existing tasks and 19 of its own | model, while learning | within a task | no | no; how the harness uses the rules | only in its memory, in 16 small tests | no |
| [SWE-Touch pp6-9](https://arxiv.org/abs/2608.02499v1) | 250 existing issues | model words the message | one session | no | message, code or both | no | no |
| [SlopCodeBench pp3-9](https://arxiv.org/abs/2603.24755v2) | 36 with 196 steps, hand-written | fixed texts | files only | no | prompt style | no; all earlier tests must still pass | no |
| [StaminaBench pp1-8, 19](https://arxiv.org/abs/2606.19613v1) | 20 generated, 100 changes each | templates, test feedback | yes | no | amount of feedback | yes, also deletions | no |
| [MTAC-IFBench pp4-8, 12, 20](https://arxiv.org/abs/2609.14992v2) | 100 with 704 turns, experts and two benchmarks, extended by a model | fixed messages | yes | no | place of the rules (30 cases) | yes, no scoped exception | no; demands that no message states were taken out before the runs |
| [RealCodeBench pp2-8](https://arxiv.org/abs/2612.46964v1) | 100 from recorded sessions | model in 79, script in 21 | yes | no; snapshots only for grading | no | yes | no; skipped, and we found no count [O] |
| [PersonaCodeBench pp2-10, 22](https://arxiv.org/abs/2611.05739v1) | 231 pairs on existing tasks | model | yes | no | at once or step by step | additions only | audited, scored as zero |
| [3DGameAgentBench pp2-11](https://arxiv.org/abs/2612.41291v2) | 65 games, 529 requests | fixed messages | yes | no | no | yes, at least one in one scope | no |
| [Multi-step SWE pp2-7, 14](https://arxiv.org/abs/2611.07166v1) | 69 with 574 steps | one instruction per step | files; dialogue not stated | no | no | yes, in some steps; most verifiers test the earlier steps again | no |
| [MACBench pp1-7, 13](https://aclanthology.org/2026.emnlp-main.2172/) | 28 web projects, 699 turns, by models and experts | fixed messages | yes | no | no; feedback from running the code on or off (10 projects) | yes, final behavior | no |
| [SLUMP pp1-6](https://arxiv.org/abs/2603.17104v1) | 20 papers, 371 components | scripted requests | yes | no | at once or step by step | no | share of the parts that the dialogue states, measured before the runs |
| [ICAE-Bench pp5-9](https://arxiv.org/abs/2607.21217v1) | 480 projects | model answers questions | one container per task | no | vague or full text | no | prints the share learned |
| [Requirements After the First Edit pp15-22](https://arxiv.org/abs/2609.03028v1) | 25 written for the study | two scripted rounds | files | no | same request early or late | additions only | no |
| [I Told You Not To pp1-4](https://arxiv.org/abs/2612.09551v4) | 3 tasks after 60 recorded sessions | scripted | imported session | no | place of the rule, and more [H] | no | no |
| [In Context but Not Followed pp6-11](https://doi.org/10.5281/zenodo.25704685) | one documentation task | one prompt | no | no | one sentence | no | no |
| [Replace or Append? pp4-7](https://doi.org/10.5281/zenodo.25569933) | 18 synthetic, 43 runs in real projects | scripted revision | yes | **yes** | wording of the update (10 pairs); else how the harness stores it | yes | no |
| [DIVERT pp4-6](https://arxiv.org/abs/2604.21480v1) | customer service (tau-bench) | model | yes, no repository | **yes** | message, no planned factor [H] | no | no |
| [Replay Gap pp1-5](https://arxiv.org/abs/2608.08239v1) | 30 existing issues per run | none | yes | **yes**, rebuilt by running the actions again | no, the model varies; also copies with the same model | no | no |
| [Handoff Debt pp1-5](https://arxiv.org/abs/2606.02875v2) | 75 existing issues, 181 handoff points | none | files | **yes** | no, the notes for the next agent vary | no | no |
| [InterventionBench pp2-9, 21](https://aclanthology.org/2026.findings-emnlp.698/) | 272 app and web tasks | fixed message | yes, no repository | **yes** | goal at start or midway | yes | no |
| [Cleaning an Agent's History pp1-5](https://arxiv.org/abs/2611.14654v1) | existing tasks, no coding | fixed note | yes, no repository | **yes** | true, neutral or no note | no | no |
| [SecondChance pp2-5](https://arxiv.org/abs/2611.31586v1) | 129 saved errors, no coding | model, script or none, as in each source | yes, no repository | **yes** | amount of help | no | no |
| [Intent-Eval pp1-7](https://arxiv.org/abs/2610.06496v1) | 414 existing tasks in code, SQL, tools and math | model words the parts | dialogue, no repository | dialogue branches, no saved workspace; we found no word on whether they share the model's earlier answers | two neutral turns; accepted or rejected change | final answer only | no |
| [XYEval pp6-7](https://arxiv.org/abs/2609.23939v1) | existing benchmarks | wrong direction in the prompt | one prompt per coding task | no | wrong direction or none | no | no |
| [TPR-Bench pp1-5](https://arxiv.org/abs/2612.01056v2) | 125 from 64 Python projects | fixed reply | no; the past is given as a transcript, with a fresh copy of the code | no | no, the code varies: same words, claim true or false | no | no |
| [CAVE pp1-9, 26](https://arxiv.org/abs/2609.32616v2) | 365 that start from correct work, 58 of them coding, model-written, reviewed by people | scripted blame | files; dialogue if self-built | **yes**, same against fresh session (60 tasks) | in other runs: neutral, doubt or blame | no | no |
| SWE-Fork (this project; `trajectory.py`, `engine.py`, `director.py`, `agents.py`) | 24 small Python projects by AI agents | script; answers questions, complains once per turn in turns 1 to 3, sees no grades | files, dialogue (for Gemma, earlier turns without tool steps except questions, and long turns without their oldest tool results), ledger; no background processes, and limits start anew every turn | yes, after turn 3; some models start from a scripted past | reminder, diagnosis: one part of the message; same message in a new conversation; exception: order and lead-in of the same sentences, with code written in between | yes, also in one scope only | counted and reported |

## 7. Position

### What we do not claim

| We do not claim | Because |
|---|---|
| to be the first to fork in mid-episode | SWE-Shift [A] [§3.2 p4](https://arxiv.org/abs/2610.32196v1), Replace or Append? [A] [§3.1 p4](https://doi.org/10.5281/zenodo.25569933), Handoff Debt [A] [p5](https://arxiv.org/abs/2606.02875v2) and Replay Gap [A] [§3 p3](https://arxiv.org/abs/2608.08239v1) continue saved or rebuilt states of coding agents. CAVE continues work that the agent built itself [A] [Table 20 p26](https://arxiv.org/abs/2609.32616v2) |
| ... to change the user's message after a fork | DIVERT [A] [§3.4 p4](https://arxiv.org/abs/2604.21480v1), InterventionBench [A] [§4 p6](https://aclanthology.org/2026.findings-emnlp.698/), Cleaning an Agent's History [A] [p1](https://arxiv.org/abs/2611.14654v1), Recovery or Repetition? (text only, no coding) [A] [p2](https://doi.org/10.21203/rs.3.rs-11287076/v1). In code: Replace or Append?, which varies the wording of an update [A] [§3.2 p5](https://doi.org/10.5281/zenodo.25569933) |
| ... to compare histories with the same final requirements | SpecPath [A] [p1](https://arxiv.org/abs/2608.09799v1), SLUMP [A] [pp1-2](https://arxiv.org/abs/2603.17104v1), Requirements After the First Edit [A] [§4.3 p15](https://arxiv.org/abs/2609.03028v1) |
| ... to test a reminder | In Context but Not Followed [A] [§4.3 p11](https://doi.org/10.5281/zenodo.25704685), LLMs Get Lost In Multi-Turn Conversation [A] [Table 2 p10](https://arxiv.org/abs/2505.06120v1), Recovery or Repetition? (text only, no coding) [A] [p2](https://doi.org/10.21203/rs.3.rs-11287076/v1), OPRD [A] [p1](https://arxiv.org/abs/2610.21496v2), Signed RL Environments [A] [§6.1 p11](https://arxiv.org/abs/2611.39532v1), and GameEvoBench with its list of active rules [A] [§4.5 p8](https://arxiv.org/abs/2612.28293v1). I Told You Not To moves the rule next to the task [A] [p1](https://arxiv.org/abs/2612.09551v4) |
| ... to use a neutral or identical control | neutral words: Cleaning an Agent's History, "matched in role, placement, turn count and length" [A] [p1](https://arxiv.org/abs/2611.14654v1), Intent-Eval [A] [§2.1 p3](https://arxiv.org/abs/2610.06496v1), Requirements After the First Edit [A] [§4.3 p15](https://arxiv.org/abs/2609.03028v1), SpecPath [A] [p4](https://arxiv.org/abs/2608.09799v1), REFLECT with a placebo hint [A] [pp6-7](https://arxiv.org/abs/2606.09071v2). Identical copies: Replay Gap [A] [Table 1 p4](https://arxiv.org/abs/2608.08239v1), IMPACT [A] [p1](https://arxiv.org/abs/2612.11747v1) |
| ... to use a scripted user for paired comparisons, or an exact test on pairs of forks | SWE-TaskFlow fixes all user messages for "exact replay and paired comparisons" [A] [§5 p4](https://arxiv.org/abs/2610.09633v2). Recovery or Repetition? has the exact test [A] [p5](https://doi.org/10.21203/rs.3.rs-11287076/v1) |
| ... to grade by what was disclosed, or to keep a ledger of it | RealCodeBench [A] [p2](https://arxiv.org/abs/2612.46964v1), PersonaCodeBench [A] [D.1 p22](https://arxiv.org/abs/2611.05739v1), and CLIF, which tracks the scope and the life of each constraint [A] [p1](https://arxiv.org/abs/2612.12404v2) |
| ... to check that replaced behavior is gone | EvoCode-Bench [A] [B.5 p17](https://arxiv.org/abs/2605.24110v1), GameEvoBench [A] [§3.3 p5](https://arxiv.org/abs/2612.28293v1), StaminaBench [A] [D.3 p19](https://arxiv.org/abs/2606.19613v1), 3DGameAgentBench [A] [p5](https://arxiv.org/abs/2612.41291v2) |
| ... to state a rule once and need it later | MemoryCode [A] [p2](https://arxiv.org/abs/2502.13791v2), TellOnce [A] [p1](https://arxiv.org/abs/2606.13174v2), MTAC-IFBench [A] [§3.2 p4](https://arxiv.org/abs/2609.14992v2) |
| ... to test scopes and exceptions | outside of coding: HABIT-Bench [A] [p5](https://arxiv.org/abs/2610.24520v2), MemPABench [A] [p7](https://arxiv.org/abs/2610.30485v1), CATCH [A] [p1, p4](https://arxiv.org/abs/2612.15367v1), PACT [A] [p5](https://arxiv.org/abs/2609.18605v1), DynaRev [A] [§3.3 pp3-4](https://arxiv.org/abs/2610.40133v1). In code: GameEvoBench [A] [Fig. 13 p22](https://arxiv.org/abs/2612.28293v1), one change in 3DGameAgentBench [A] [§6.3 p11](https://arxiv.org/abs/2612.41291v2), and in Replace or Append? a partial withdrawal in Django that names what goes and what stays [A] [§4.1 p6](https://doi.org/10.5281/zenodo.25569933) |
| ... to have a user who is wrong | SWE-Touch [A] [Table 9 p20](https://arxiv.org/abs/2608.02499v1), XYEval [A] [p7](https://arxiv.org/abs/2609.23939v1), TPR-Bench [A] [pp1-2](https://arxiv.org/abs/2612.01056v2), CAVE, where the user blames correct work [A] [§5.1 p7](https://arxiv.org/abs/2609.32616v2), and Thinking-in-Bets, where the user complains about correct code [A] [Fig. 3 p8](https://arxiv.org/abs/2610.34654v1) |
| ... to judge outside of the container, or to attack one's own grader | SplitBench [A] [p1](https://arxiv.org/abs/2611.27860v1), MirrorCode [A] [App. D p27](https://arxiv.org/abs/2606.30182v2), the Reward Hacking Benchmark [A] [§5.2 p5](https://arxiv.org/abs/2605.02964v1), Signed RL Environments [A] [p1](https://arxiv.org/abs/2611.39532v1) |
| ... to count how many real sessions could become tasks | Requirements After the First Edit [A] [Fig. 7 p17](https://arxiv.org/abs/2609.03028v1), SWE-Together [A] [§2.1 p4][swe_together], Trace2Eval [A] [A.1.1 p14](https://arxiv.org/abs/2611.06506v3) |
| anything about real users, tasks by human authors or the strongest models | AI agents write the tasks, the user is a script, and we only run free-tier Gemini and Gemma models (`llm/models.py`) |
| that an agent "remembered" a rule or "resisted" a wrong diagnosis | One branch asks in a new conversation with the same files. It shows how often files or habit are enough, not what an agent remembers. No branch has a correct diagnosis (`trajectory.py`) |

### What we do claim

> **Claim 1.** For the reminder contrast, and for models that played turns 1 to 3 themselves, we continue the model's
> own saved repository state, change one sentence of the user's message, and repeat the identical message as a noise
> control. We found no earlier coding study that does this (searched through January 1, 2027).
>
> **Claim 2.** We found no coding benchmark in which every task states a standing rule with a scope, later adds an
> exception for one scope, and reports the two sides as a measure of its own (searched through January 1, 2027).

Both claims rest on a search, so they can be wrong. These works come nearest, GameEvoBench to claim 2 and the others to
claim 1. The last column is what we found missing. [O] The conditions are below the table.

| Nearest work | What it shares | What it lacks |
|---|---|---|
| GameEvoBench | Some of its changes have a scope, and it tests both sides of them [A] [B.2 p13, Fig. 13 p22](https://arxiv.org/abs/2612.28293v1) | Not every task has such a change, and there is no measure for these changes alone |
| SWE-Shift | It continues one saved state twice. One control adds a notice that something changed [A] [§3.2 p4, §4.6.1 p9](https://arxiv.org/abs/2610.32196v1) | The notice repeats no rule, and there is no identical copy |
| Replace or Append? | It continues one saved state and varies the wording of an update [A] [§3.1 p4, §3.2 p5](https://doi.org/10.5281/zenodo.25569933) | One variant repeats the current instruction before every step, but the harness does it and not the user. Each task has one run per condition and no identical copy |
| IMPACT, Replay Gap | They continue identical copies of a saved coding state to measure chance [A] [p1, p5](https://arxiv.org/abs/2612.11747v1), [§3 p3](https://arxiv.org/abs/2608.08239v1) | They change the model, not the message |
| Continuation Audits | It continues 100 real coding sessions with and without one explicit rule [A] [§5.3 p8](https://arxiv.org/abs/2611.24491v2) | The rule stands in a file, no code runs, and another model played the past |
| OPRD, Recovery or Repetition? | They repeat a reminder from one saved state. OPRD asks a coding agent for the next action again [A] [C.1 p12](https://arxiv.org/abs/2610.21496v2). In the other one, 30 of 30 cases succeed instead of 9 [A] [p2](https://doi.org/10.21203/rs.3.rs-11287076/v1) | In OPRD the harness speaks, not the user, and only the next action is judged. The other one has text only, no code |
| Signed RL Environments, One Ticket Sentence | A repeated limit cut rule breaks from 11 to 0 of 24 [A] [§6.1 p11](https://arxiv.org/abs/2611.39532v1). A pointer to a visible rule raised passes from 30 to 46 of 48 [A] [p2](https://doi.org/10.5281/zenodo.24959071) | Separate runs with a single message, no saved state |
| Abstracts only: [CMB](https://openreview.net/forum?id=dTsXvoXtUo), [Where a Conflict Arrives](https://openreview.net/forum?id=m4UggOsCBV), [Do Coding Agents Keep Their Word?](https://openreview.net/forum?id=LEhifQT0NN), [ReqMemBench](https://openreview.net/forum?id=4MzplIH51y), [Agentic Auto-Rubrics](https://openreview.net/forum?id=bbOKndWGRf) | CMB replays identical histories from saved repositories to compare kinds of memory. The others reorder conflicting instructions, restate the user's requirements, ask which requirements hold when an agent takes over a project, and grade by the requirements that are still active [A] | Not known, because we could not read more |

- **Claim 1 covers the reminder fork only.** In the order and diagnosis forks, no branch has an identical copy from the
  same saved state. The branches of the order fork also differ in order, lead-in and the code written in between (`trajectory.py`).
- **It does not hold for every model.** In the plan (`configs/experiments/pilot-v1.json`), five of nine models
  take over a scripted, correct past. They play only the two reminder branches, without an identical copy, Fix or Keep.
- **The reminder also applies the rule to the new feature** (`docs/AUTHORING.md`). If an agent asks about the rule, it
  hears "Please go by what I have told you so far." in every branch (`director.py`). This may shrink the contrast. [H]
- **Claim 2 rests on our own tasks.** All 24 have passed the eight gates (`results/validation`). This shows that a correct
  solution passes and that known mistakes fail. It shows neither that the checks find every mistake nor that the tasks
  are typical.

## 8. Hypotheses

All are [H]. In the plan (`configs/experiments/pilot-v1.json`), an exact test over all pairs of branches decides H1 at
the 5% level. H3, H5 and H8 get the same test with Holm's correction. This covers our families only. A second
test, for other families, cannot reach 5% if fewer than six families differ. Families with a defect are left out of these
tests (`configs/experiments/pilot-v1.exclusions.json`, one of 24 so far), and the results name the smallest difference that they could show. For scale: one study plans 288 pairs of states to show
one of 8 to 10 points. [A] [D.4 p16](https://arxiv.org/abs/2611.05650v1) "Not supported" never means "no effect".

| Hypothesis | Test | Not supported if | Contradicted if |
|---|---|---|---|
| H1. Restating the rule raises Reuse. | Reminder fork, exact test | the test finds no difference | the test finds less Reuse with the reminder |
| H2. Most agents reuse the rule without a reminder, so H1 has little room. | Reuse in the branch without a reminder | the interval includes one half | the whole interval is below one half |
| H3. It matters whether the exception comes with the feature or after it. We predict no direction. In MTAC-IFBench, updating a constraint is "notably harder than adding new ones". [A] [§4.4 p8](https://arxiv.org/abs/2609.14992v2) In SpecPath, the average with a later override was not lower (81.1% against 78.8%), but 8 cases that passed directly failed with it. [A] [p7](https://arxiv.org/abs/2608.09799v1) In Requirements After the First Edit, the moment made little difference (95.0% and 92.9%). [A] [§5.6 p22](https://arxiv.org/abs/2609.03028v1) | Order fork, Adapt, exact test. Chance is not measured here, because no branch has an identical copy | the test finds no difference | not possible without a direction |
| H4. Agents that fail to adapt mostly leave the old rule in place or apply the exception too widely. MTAC-IFBench names the first as a possible reason for failed updates. [A] [§4.4 p8](https://arxiv.org/abs/2609.14992v2) | Failed checks after the exception, by kind | these two kinds make up about half of the failures | most failures are of another kind |
| H5. A confident wrong diagnosis lowers the share of repaired bugs. In Thinking-in-Bets, a wrong complaint changed 12.2% of correct verdicts. [A] [Fig. 3 p8](https://arxiv.org/abs/2610.34654v1) | Diagnosis fork, if the bug is still there, exact test | the test finds no difference | the test finds more repairs with the wrong diagnosis |
| H6. Graders that ignore time or disclosure judge the same work differently. | Regrading stored work with four simpler graders (`grading.py`) | there are too few failures to compare | the same verdicts on nearly all submissions |
| H7. The same message from the same state does not always give the same grade. In Replay Gap, none of 359 copies changed between solved and not solved, with 0% to 3% solved. [A] [§4.2 p5](https://arxiv.org/abs/2608.08239v1) In IMPACT, ten repeats gave both results at 3 of 134 states on SWE-bench, with 99.6% solved. [A] [§6.1 p6](https://arxiv.org/abs/2612.11747v1) | The pair with identical messages | no disagreement, but success is near 0% or 100% | no disagreement, although success is far from both |
| H8. Agents reuse the rule more often in the old conversation than in a new one with the same files. In CAVE, the old session did more harm than a new one. [A] [Table 20 p26](https://arxiv.org/abs/2609.32616v2) | Neutral message in the old and in a new conversation, exact test | the test finds no difference, so files or habit may explain Reuse | the test finds more Reuse in the new conversation |

## 9. Public traces of real sessions

Our tasks do not come from real sessions. But we want to know how often real users correct an agent, state a rule, and
later make an exception. [TRACE_FUNNEL.md](TRACE_FUNNEL.md) has the method, the counts, and our rules on consent and
privacy. The counts come from regular expressions on English messages. Two AI agents judged 350 items, and a third
settled 16 of them. Of the messages marked as a standing rule, only about half state one. We did not replay any session.

| Corpus | Access | Content | Use here |
|---|---|---|---|
| [AgentLogs](https://arxiv.org/abs/2608.29204v2) | open, CC BY 4.0 [O] [dataset page](https://huggingface.co/datasets/risenlab/agentlogs) | 363,624 tasks and 635,886 sessions of cloud agents on GitHub, in 40,565 repositories, "collected without requiring opt-in from developers" [A] [p1](https://arxiv.org/abs/2608.29204v2). 98.8% of the runs come from one product [A] [p4](https://arxiv.org/abs/2608.29204v2). The logs contain user names and message text [O] [dataset page](https://huggingface.co/datasets/risenlab/agentlogs) | main corpus: open, large, and it names the repository of each task. GitHub allows research on "public, non-personal information" only for open-access publications [O] [section 7](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies) |
| DataClaw | open, MIT [O] [dataset list](https://huggingface.co/datasets?other=dataclaw) | uploads by volunteers of their own sessions with terminal agents, without fields for repository or commit [O] [dataset list](https://huggingface.co/datasets?other=dataclaw). Many uploads are copies, and a few people supply most sessions [O] (`docs/TRACE_FUNNEL.md`) | second view: open, and another way of working |
| [Trajector](https://arxiv.org/abs/2612.02919v1) | 2,000 sessions open, 18,000 only after approval [O] [dataset page](https://huggingface.co/datasets/publicai-dev/Trajector-SWE-20K) | coding sessions, without repository or commit [O] [open sample](https://huggingface.co/datasets/publicai-dev/Trajector-SWE-20K-sample) | not used, though the open sample would have been possible |
| [SWE-chat](https://arxiv.org/abs/2604.20779v2) | login and accepted terms [O] [dataset page](https://huggingface.co/datasets/SALT-NLP/SWE-chat) | real coding sessions. "Overall, users push back after roughly 46% of prompts" [A] [§4.4 p9](https://arxiv.org/abs/2604.20779v2) | not used. An open copy exists [O] (not linked on purpose), but using it would sidestep the terms. Our code refuses every dataset that is not marked as open (`traces/`) |

Neither corpus stands for all users. [H] A count says a session has the parts of a task, not that it can become one.

## 10. Open questions

**Not opened or not verified**

- Code of SWE-Interact and SWE-Shift, artifact of SpecPath, data of GameEvoBench, page of RealCodeBench (error 404),
  conference version of EvoDev-Bench, and the pipeline that SWE-Journey announces. [A] [§5 p10][swe_journey]
- Conference submissions of which we could read only the abstract. Section 7 names the closest. Nothing rests on them,
  and they have no entry in the bibliography, because we could not verify their authors.
- Other languages, company reports and the last days of 2026 are thinly covered. More close work probably exists. [H]

**Open in SWE-Fork**

- **Restored and uninterrupted runs were never compared.** A test shows that files come back unchanged
  (`tests/docker/test_sandbox.py`). We have not measured whether an agent then acts as it would have without the break.
- **The neutral words may have an effect of their own.** [H] This is a main threat to the reminder fork. In
  Intent-Eval, two neutral turns cost a Gemini model 31 points on code and a Gemma model 22.
  [A] [Table 1 p6](https://arxiv.org/abs/2610.06496v1) The diagnosis fork has one too (`trajectory.py`).
- **The user is a script.** SWE-Interact criticizes a "deterministic, agent-agnostic workflow". [A] [p2][swe_interact]
  But in the words of SWE-TaskFlow, users who react "give up exact replayability".
  [A] [p11](https://arxiv.org/abs/2610.09633v2) We chose control over realism.

[swe_interact]: https://arxiv.org/abs/2606.30573v1
[swe_journey]: https://arxiv.org/abs/2610.11559v1
[swe_together]: https://arxiv.org/abs/2606.29957v1
[swe_together_code]: https://github.com/Togetherbench/SWE-Together

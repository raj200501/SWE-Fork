# Data sheet

What this repository holds, how it was made, and what it should not be used for. The questions follow
[Datasheets for Datasets](https://arxiv.org/abs/1803.09010).

| Data | What it is | Where |
|---|---|---|
| **Tasks** | 24 task families for experiments, and one more, `helpdesk_portal`, for trying things out | `fixtures/families/` |
| **Records** | every turn that a model has played, with the conversation, the files and the grades | `results/live/` |
| **Counts** | how often people say certain things in two public collections of conversations, without their words | `results/traces/` |

AI coding agents made all of this in January 2027, under the direction of one person. The purpose is to measure whether
a coding agent follows a rule that its user has stated earlier, and how much one change in what the user says matters.

## The tasks

- **What is one task?** A family is a small Python package with tests, a README, sample data and some unfinished work of
  its user. With it come the messages of a conversation of five turns and its branches, a reference solution for every
  turn, wrong solutions with the checks that they must fail, the checks of the simulated user, and the hidden checks.
- **Where do they come from?** They were invented for this purpose. None is taken from a real conversation or a real
  company. One agent wrote each family, a second one reviewed it, and a third one solved it without having seen the
  checks. [INSTRUCTIONS.md](INSTRUCTIONS.md) has what each of them was told.
- **Are there people in them?** All people, companies and products are invented. Mail addresses end in a domain that is
  reserved for examples, and phone numbers lie in ranges that are reserved for fiction. A test checks this.
- **What is wrong with them?** Some checks are missing. A test with small changes of the correct code found gaps, which
  are listed in `results/mutation_labels.json` under "a check is missing". And in some families, a submission broke the
  rule in a special case and still passed every check. These families have no part in the results about models
  (`configs/experiments/pilot-v1.exclusions.json` lists them and says why). The tasks stay as they were when the
  experiment began.
- **What does "hidden" mean?** That the agent under test does not get to see it. Everything is public in this
  repository. Our agents have no network. If yours has one, it can look the checks up.
- **Can submitted code fool the checks?** If it sets out to, yes. It runs in the same process as the probe that calls it,
  so it can read the probe and return whatever it likes. What it cannot find there is the list of expected values. But
  some probes compare two things themselves and report only the outcome, for example in `webhook_delivery` whether a
  signature fits, and for these the right outcome can be guessed from the probe.
- **Is there a part for training?** No. Use `helpdesk_portal` while you build something, and do not report results on
  it. Its `split` is `dev`, that of the others is `main`.

## The records

- **Who speaks in them?** A model and a program that plays the user. No person.
- **What is stored?** For every turn the message, the whole conversation in the format of the Gemini API, the state of
  the files after every submission, what every probe saw, and the grade. The Gemma models also return what they think,
  and this is stored, too. [results/README.md](../results/README.md) explains the fields.
- **Can a grade be wrong?** Yes. Grades are computed from what the probes saw, so they can be computed again without a
  model after a correction. `swefork second-look` has single checks judged by readers who do not know the model.
- **Under which terms?** Code, tasks and records have the [MIT license](../LICENSE). The Gemma 4 models have the Apache
  License 2.0. The answers of the Gemini models come from the Gemini API. By its
  [terms](https://ai.google.dev/gemini-api/terms) (as of March 23, 2026) Google does not claim to own what the models
  write, but the service may not be used to develop models that compete with it. Read them before you train a model on
  these conversations.

## The counts

They come from AgentLogs (CC BY 4.0) and from DataClaw uploads (MIT). [TRACE_FUNNEL.md](TRACE_FUNNEL.md) says how they
were made, what the people in these collections agreed to, and how far the numbers can be trusted. The repository holds
no text from these conversations and no names. It holds the public ids of the places that were judged.

## What it is good for, and what not

It is made to compare two versions of an agent, or two ways of telling it something, from the same saved state. The
stored observations can also be used to try out other ways of grading.

It is not made for the following:

- **A ranking of models.** There are few tasks, and in our experiment the models do not all see the same part of the
  conversation.
- **Statements about daily work.** In every task a rule matters again soon. How often that happens to people who use
  such agents is another question.
- **Training.** A model that has learned from these tasks cannot be tested with them any more. The message files and the
  files with the hidden probes carry a marker that begins with `SWEFORK-CANARY`. Please leave out files that carry it
  when you collect training data.
- **Testing a sandbox.** All containers share the kernel of the host.

Later models may know the tasks, because they are public. Also, the experiment uses a free service whose operator may
use the requests to improve its products. So everything that the models saw of the tasks may end up in training data, but
not the hidden checks.

## Versions and corrections

- **A version is a commit.** Every record names the code that played it (the Git hash of `src/swefork`), a digest of
  the task family, and the number of the protocol, which changes when a turn is played in another way.
- **Records are never changed or deleted.** If a grade is wrong, the grader is corrected and everything is graded again.
- **A family with other messages, files or checks is another task.** Results from before and after such a change must
  not be mixed.
- **You have found a mistake?** Please open an issue in this repository. For a check that seems unfair, name the family,
  the check and the submission.
- **Citation:** [CITATION.cff](../CITATION.cff).

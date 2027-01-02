## Results

The first experiment ran from {{collected.from}}, to {{collected.to}}, with nine models that are free of charge. Its
[plan](configs/experiments/pilot-v1.json) was frozen in a commit before the first request. The four main models finished
{{collected.main}} scored turns. The [paper](paper/report.pdf) has the details, and its limits. In short:

- **Does a reminder help?** We compare pairs of turns that start from the same saved state. In one, the user repeats the
  rule for the new feature. In the other, neutral words take its place. The new feature followed the rule in
  {{h1.second}} of the turns with the reminder and in {{h1.first}} without it, if every task counts the same:
  {{h1.lift}} points from {{h1.pairs}} pairs (95% interval {{h1.ci}}, {{h1.p}}). {{look.left_out}} of the
  {{suite.families}} tasks do not count here, because an independent look at the work found a gap in their checks.
  [[effect h1 = up: So the reminder helped in these tasks. | down: So the reminder did harm in these tasks. | none: So
  we did not find an effect.]] [[others h1 = both: We expect this, on average, in other tasks of this kind, too. | here:
  Whether other tasks would show this stays open. | family: | none:]]
- **How much is chance?** In {{placebo.disagree}} pairs, only one of two runs with the identical message followed the
  rule.
- **Is it enough that the user is satisfied?** The simulated user tries out every result, but only with a few checks. Of
  the turns that it approved, {{approvals.wrong}} were wrong by the hidden checks. A mistake that nobody notices stays in
  the files, so it can count again in the next turns.
- **Why not just run the final tests after every turn?** They reject {{controls.final_only.rejected}} of the correct
  turns of our scripted agents, because they check things that nobody has asked for yet.
- **How common are such conversations?** They seem to be rare. In a random sample of public conversations with a coding
  agent, simple patterns find all parts of such a task in {{funnel.pattern}} English ones. By the same patterns, we
  estimate that about {{funnel.estimate}} of all {{funnel.total}} conversations have all parts and also the known code
  and the permissive license that a task needs.

![Every pair of the main comparison](paper/figures/pairs.png)

Every pair of the main comparison: on the left without the reminder, on the right with it. Blue means that the new
feature follows the rule everywhere.

<!-- begin table capabilities -->
<!-- end -->

Share of turns in which each capability was shown. The last column is no capability: it counts turns in which the new
feature works but breaks the rule. A dash means that the model did not play this turn itself. This is no ranking: the
models do not all see the same part of the conversation. † marks models that continue a past that a script has played for
them.

A program copies every number of this section from the result files, and `swefork verify-claims` checks it.

AI agents wrote all tasks for this purpose. None of them is a real production conversation, and we say so wherever they
are used. A [study of public conversations](docs/TRACE_FUNNEL.md) shows how often such situations occur there.

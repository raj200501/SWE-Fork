## 9. From {{suite.families}} Families to 10,000

What would it take to grow? Table @scaling@ answers with straight lines through what we measured. It shows which steps
would take most of the work. The days in it are only rough estimates.

**Table @scaling@.** What larger suites would take. One task is one family, and one model plays six of its turns once: T1 to T3, T4 without and with the reminder, and the exception in T5. The columns follow from means measured here and from the assumptions named below. The hours of review by people are an assumption alone. All columns but the last are straight lines. The last one is the smallest difference that the primary test would find in 80% of cases, for one model with one pair for each family. It comes from a formula for independent pairs, and assumes that the same share of pairs gets worse as among our main models. Requests and days are for Gemini 3.1 Flash-Lite. The days are a lower limit, because failed requests use up the quota as well.

<!-- begin table scaling -->
<!-- end -->

![Cost and gain of more task families](figures/scaling.png)

**Figure @scaling@.** What more families cost and what they buy, if Gemini 3.1 Flash-Lite plays every family once. On the left, the days that the free tier needs, with one shared past for both paths and with separate runs. On the right, the last column of Table @scaling@. All axes are logarithmic.

*Measured* are the time that agents needed for one family, the requests of these six turns, the daily limits, the speed
of grading, and the space for everything that we store for a turn: its record, the saved state, and its share of the
logs. *Assumed* are {{scale.authors}} agents that work at the same time, half an hour for a person to review one family,
and one machine for grading.

- **Writing.** One family took its author {{scale.author_minutes}} minutes, its reviewer {{scale.reviewer_minutes}} and
  its blind solver {{scale.solver_minutes}} on average. All agents shared one machine with four processors, and the time
  includes checking wrong solutions in containers.
- **Real conversations are no shortcut.** Of {{funnel.total}} conversations, only about {{scale.candidates}} (95%
  interval {{scale.candidates_low}} to {{scale.candidates_high}}) meet the conditions on code and license and have, as
  far as the patterns of Section 5.1 can tell, a correction, a rule and later work. Many of the marks are wrong, and we
  have not tried to rebuild a repository state from any of them.
- **Collecting.** On the free tier, requests per day are the bottleneck for the Gemini models. For Gemma it is the
  tokens per minute, and a service that is often overloaded: {{t.service.3.4}} of the requests to Gemma 4 26B and
  {{t.service.4.4}} of those to Gemma 4 31B failed, mostly for this reason. For Gemini 3.1 Flash-Lite, sharing the trunk
  saves {{scale.saved}} of the requests. This counts two paths only, the one to T4 without the reminder and the one to
  the exception in T5, because both need the same first three turns.
- **Grading.** One machine grades {{scale.turns_per_hour}} turns an hour at best, if each hidden probe runs once, in a
  container of its own. In our experiment every probe runs twice, and the checks of the user come on top. This part can
  be spread over machines without limit.
- **What more families buy.** With {{h1.pairs}} pairs of the main models from {{h1.families}} families, the primary test
  can find a difference of about {{power.reminder}} points at best. The last column of the table is for one model that
  plays every family once, so it must not be compared with this number. It shows how the limit falls as families are
  added. Cost and gain do not grow at the same pace (Figure @scaling@): the days rise in step with the number of
  families, but the limit falls much more slowly.
- **Leaks.** In every family, the file with the hidden probes carries a marker string. We searched the conversation
  after each of {{leaks.conversations}} turns for it, those of the script and of all families included, and found it in
  {{leaks.found}}. (The expected values are in another file without a marker, which never enters a container.) The same
  strings can show later whether a model has learned from the repository. A larger suite should keep a part of its
  families unpublished.

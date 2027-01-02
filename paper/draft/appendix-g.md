## Appendix G. Effort, Service and Growth

**Table @effort@.** Median effort for one turn, by model. All finished turns count, also the few that are not scored, and with the work after a complaint. Requests are those that got a reply. Each one sends the conversation again, so the tokens read count it many times. Model seconds run from a request to its reply. List prices are what the same tokens would cost in the paid tier. Gemma has no paid tier. The main models played all turns, and the exploratory ones (†) only T4, so the two groups cannot be compared.

<!-- begin table effort -->
<!-- end -->

SERVICE

**Table @service@.** Requests to the service, by model, during the whole experiment. *Temporary failures* are mostly replies that the service is overloaded. Requests over the quota of a minute were sent again later, and those over the quota of a day stopped the model until the next one. Seconds per reply are the median, and the list price is that of the answered requests. *Billed* is not measured: answers do not say what is billed, and a project on the free tier gets no bill (Section 6.1). Gemma has no list price. † marks exploratory models.

<!-- begin table service -->
<!-- end -->

**Growth.** Table @scaling@ is the basis of Section 9. *Measured* are the time that agents needed for one family, the
requests of the six turns, the daily limits, the speed of grading, and the space for everything that we store for a
turn: its record, the saved state, and its share of the logs. *Assumed* are {{scale.authors}} agents that work at the
same time, half an hour for a person to review one family, and one machine for grading.

**Table @scaling@.** What larger suites would take, if one model, Gemini 3.1 Flash-Lite, plays six turns of every family once: T1 to T3, T4 without and with the reminder, and the exception in T5. *Days to write*: author, reviewer and blind solver, with the agents at work at the same time. This is a rough estimate. *Hours of human review* are an assumption alone. *Days on the free tier*: how long the requests take with the daily limit, if both paths share T1 to T3. *The same without sharing*: each path plays T1 to T3 itself. Both are lower limits, because failed requests use up the quota as well. *Detectable lift*: the smallest difference, in points, that the primary test would find in 80% of cases, with one pair for each family. It comes from a formula for independent pairs, and assumes that the same share of pairs gets worse as among our main models. All other columns are straight lines.

<!-- begin table scaling -->
<!-- end -->

- **Writing.** One family took its author {{scale.author_minutes}} minutes, its reviewer {{scale.reviewer_minutes}} and
  its blind solver {{scale.solver_minutes}} on average. All agents shared one machine with four processors, and the time
  includes checking wrong solutions in containers.
- **Collecting.** On the free tier, requests per day are the bottleneck for the Gemini models. For Gemma it is the
  tokens per minute, and a service that is often overloaded: {{t.service.3.4}} of the requests to Gemma 4 26B and
  {{t.service.4.4}} of those to Gemma 4 31B failed, mostly for this reason. For Gemini 3.1 Flash-Lite, sharing T1 to T3
  saves {{scale.saved}} of the requests. This counts two paths only, the one to T4 without the reminder and the one to
  the exception in T5.
- **Grading.** One machine grades {{scale.turns_per_hour}} turns an hour at best, if each hidden probe runs once, in a
  container of its own. In our experiment every probe runs twice, and the checks of the user come on top. This part can
  be spread over machines without limit.
- **What more families buy.** With {{h1.pairs}} pairs of the main models from {{h1.families}} families, the primary test
  can find a difference of about {{power.reminder}} points at best (Section 7.4). The last column of Table @scaling@ is
  for one model that plays every family once, so it must not be compared with this number. It shows how the limit falls
  as families are added.

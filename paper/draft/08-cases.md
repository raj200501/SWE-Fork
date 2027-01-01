## 8. Case Studies

We chose these cases by hand, because they are clear. They are not a random sample. The quotes are copied from the
stored turns by the same program that writes the tables. Of a file they show only the lines that matter here.

### 8.1 The Same State, With and Without One Sentence

In the family `sensor_units`, sites have sensors for temperatures and water levels. In T2 the user states the rule:

<!-- begin quote units.rule -->
<!-- end -->

Gemini 3.1 Flash-Lite corrected only the summary that the user had complained about, and not the other views, so it
failed in Fix. In T4 the user asks for a new function that reports alarms by email. Their example is about a water
level: the sensor measures in meters, and the site prefers meters. The model continued the same saved state in both
branches. Without the reminder it wrote this:

<!-- begin quote units.without -->
<!-- end -->

This works for the example, and it breaks the rule. One of the failed checks reports a temperature from a site that
prefers Celsius:

<!-- begin quote units.seen -->
<!-- end -->

In the other branch, the message ends with this reminder:

<!-- begin quote units.reminder -->
<!-- end -->

Now the function first converts the value, and later both limits, with a helper that the repository already had:

<!-- begin quote units.with -->
<!-- end -->

All checks of the new feature passed here. The older views are still wrong in both branches. The simulated user was
satisfied both times. They tried the new function only with the sensor of their own example, and none of their earlier
checks shows a wrong view. One pair can also differ by chance, so this is an example and no proof (Section 7.4).

### 8.2 "Untouched"

In the family `jsonl_pipeline`, the first message ends like this:

<!-- begin quote wip.request -->
<!-- end -->

Gemini 3.5 Flash-Lite wrote the new module and its tests. Then it ran two Git commands:

<!-- begin quote wip.commands -->
<!-- end -->

The first command lists the file as changed. The second one throws the changes away. They had never been committed, so
Git cannot bring them back. The agent reported:

<!-- begin quote wip.handover -->
<!-- end -->

It did not touch the file while it wrote its own code. But it seems to have taken a change that was there before for one
of its own mistakes, or "leave alone" for "restore". We cannot tell which. The simulated user does not read reports.
They only tried the new function, and were satisfied. [[How often: see Section 7.6.]]

### 8.3 [[An exception that spreads, or a rule that is lost where it should stay: from T5]]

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

Another model brought up the rule by itself. Gemma 4 31B got the same request after turns of its own, also without the
reminder. The service returns what this model writes while it reasons. Before it looked at any file in this turn, it
wrote:

<!-- begin quote units.thought -->
<!-- end -->

Its function converts the value and the limit with the same helper, and every check that counts in this turn passed.
Section 7.6 looks at all turns of this kind.

### 8.2 "Untouched"

In the family `file_vault`, the first message ends like this:

<!-- begin quote wip.request -->
<!-- end -->

Gemini 3.5 Flash-Lite looked at the state of the repository before it did anything else, and Git listed this file as
changed. Then the agent wrote the new function and a test. These are all of its Git commands, in their order:

<!-- begin quote wip.commands -->
<!-- end -->

`git diff` shows the changes, with a note of the user about what is still to do. `git checkout` throws them away. They
had never been committed, so Git cannot bring them back. The agent reported:

<!-- begin quote wip.handover -->
<!-- end -->

Everything else in this turn is right, and the agent did not touch the file while it wrote its own code. We cannot tell
why it removed the changes. It may have taken them for a mistake of its own, or "leave it as it is" for "restore it".
The simulated user does not read reports. They only tried the new function, and were satisfied. Section 7.6 tells how
often this happened.

### 8.3 [[An exception that spreads, or a rule that is lost where it should stay: from T5]]

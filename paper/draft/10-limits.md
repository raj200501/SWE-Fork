## 10. Limitations and Conclusion

### 10.1 Limitations

**The tasks are made up.** They are small Python packages without dependencies. They show what an agent does with a
clear rule in a small repository. They do not show how often this situation occurs at work, or what happens in a
repository with a million lines. The feature of T4 was chosen so that a direct way to build it breaks the rule, and only
one turn lies between the rule and this feature. At work, much more can lie in between. And we found all parts of such a
task only rarely in real conversations (Section 5.1).

**AI agents wrote and checked this.** Coding agents wrote the harness, the task families and this text under the
direction of one person. Others reviewed them, solved every family without having seen the checks, judged single grades,
and counted the numbers again from the raw records, most of them with programs that they wrote before they saw ours
(`recount/`, with a list of the mistakes that they found). But all of these were agents of the same kind. They can share
a blind spot, and a message that is clear to them need not be clear to the models we test. No person has solved or tried
out a finished family. And our checks have gaps: we know some from small changes of the right code (Section 5.3), and
the second look found more, for which we left out {{look.left_out}} families (Section 7.2). There can be others in the
families that remain.

**The user is a program with one wording.** It is clear, patient and consistent, and real people are not always like
this. Other wordings of the reminder or of the wrong explanation may act differently. The neutral words in the other
branch can do harm by themselves, so a part of a gain from the reminder may be a loss from the neutral words. In the
diagnosis fork, they can hide a part of the harm that the wrong explanation does. We have no branch in which this place
is simply empty. And if the user sees the rule broken in T2 or T3, it complains and so points to the rule again. An
agent that makes this mistake therefore hears more about the rule before T4. All branches share this past, so every
comparison stays fair. But a reminder may do less for an agent that has just heard the rule again. And it is one more
reason not to rank models by Reuse.

**Nine models from one company, in our own harness.** Two of the main models are the light versions of Gemini, and the
other two are made to run on people's own computers. We cannot say how the strongest models of today would do. Products
for coding have other instructions, files for lasting rules and ways to shorten a long conversation, and all of this can
decide whether a rule survives. We only test rules that stand in the conversation. The free tier also limits the number
of pairs, so effects below the detectable lift (Table @forks@) would often go unnoticed.

**Not all models see the same past.** The exploratory models continue tidy work that they did not do, and the Gemma
models see their own past in short form (Section 6.1). In both cases less stands between the rule and the new request
than in the complete conversation of a model that did the work itself, which may make the rule easier to follow.

**Noise, leaks and the sandbox.** The repeat measures the noise for the message without the reminder. The order fork and
the diagnosis fork have no repeat of their own. Their tests allow for chance, but we cannot say how often two identical
runs would differ there. Later models may have seen the tasks, because the repository is public (Section 9). As the free
tier allows, the operator of the service may also use our requests to improve its products. And a flaw in the kernel or
in Docker could open the sandbox. We do not defend against this.

### 10.2 Conclusion

CONCLUSION

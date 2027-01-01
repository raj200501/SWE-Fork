## 10. Limitations and Conclusion

### 10.1 Limitations

**The tasks are made up.** They are small Python packages without dependencies, made for this purpose. They show what an
agent does with a clear rule in a small repository. They do not show how often this situation occurs at work, or what
happens in a repository with a million lines. The feature of T4 was chosen so that a direct way to build it breaks the
rule, and only one turn lies between the rule and this feature. So our shares describe how agents deal with this one
kind of case. At work, much more can lie in between. Section 5.1 says how rarely we found all parts of such a task in
real conversations.

**AI agents wrote this.** Coding agents wrote the harness, the task families and this text under the direction of one
person, and other agents reviewed them. We did what we could to make that checkable: gates that run code, a solve of
every family by an agent that had seen neither the checks nor a solution, and numbers that a program compares with the
result files. Other agents also counted these numbers again from the raw records, with programs that they wrote before
they saw ours. These programs are in `recount/`, with a list of the mistakes that they found. But all of these were
agents of the same kind. They can share a blind spot, and a message that is clear to them need not be clear to the
models we test. No person has solved or tried out a finished family. And our checks have gaps: we know some from small
changes of the right code that no check noticed (Section 5.3), and the second look found one that led us to leave out a
family (Section 7.2). There can be more.

**The user is a program.** It is clear, patient and consistent. Real people are not always like this. It states the rule
once, but if it sees the rule broken in T2 or T3, it complains and so points to the rule again. An agent that makes this
mistake therefore hears more about the rule before T4. All branches share this past, so the forks are not affected, but
it is one more reason not to rank models by Reuse. The harness has an interface for rewording the messages, which we
have not used here.

**One sentence in one wording.** Other wordings of the reminder or of the wrong explanation may act differently. The
branch without the reminder has neutral words in its place, and these can do harm by themselves. So a part of a gain
from the reminder may be a loss from the neutral words. In the diagnosis fork they can hide a part of the harm. We have
no branch without both. The order fork and the diagnosis fork have no identical copy either, so for them the noise is
only known from the test.

**Nine models from one company.** Two of the main models are the light versions of Gemini. The other two, Gemma 4 26B
and Gemma 4 31B, are the largest of their generation, but Gemma models are made to run on people's own computers. We
cannot say how the strongest models of today would do. All models work in our own simple harness, with six tools and a
fixed number of replies. Products for coding have other instructions, files for lasting rules and ways to shorten a long
conversation, and all of this can decide whether a rule survives. We only test rules that stand in the conversation. The
free tier also limits the number of pairs, so effects below the smallest detectable difference would often go unnoticed.

**Not all models see the same past.** The exploratory models start from the reference past and continue work that they
did not do. Their conversation shows no detours, and no problem except the one that the user corrects in T2. The Gemma
models see their own past in short form. In both cases less stands between the rule and the new request than in the
complete conversation of a model that did the work itself, which may make the rule easier to follow.

**Randomness is not controlled.** The service has a setting for a seed, but it does not promise equal answers for equal
seeds, and we did not use it. We measure the noise with the placebo, and we cannot remove it.

**Containers share a kernel.** A flaw in the kernel or in Docker could open the sandbox. We do not defend against this,
and we do not expect it from the models we test.

**The repository is public.** Later models may have seen the tasks. The files with the hidden probes carry a marker
string, so that leaks into training data can be searched for. And as the free tier allows, the operator of the service
may use our requests to improve its products, and with them everything that the models saw of these tasks.

### 10.2 Conclusion

CONCLUSION

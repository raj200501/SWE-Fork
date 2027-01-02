**Did the agent think of the rule?** A grade does not show why a new feature breaks the rule. For the two Gemma models
we can look further, because the service returns what they write while they reason. (For the Gemini models it offers
only summaries, and we did not ask for them.) In {{reasoning.turns}} scored turns of these two models, the agent knows
the conversation, and the message asks for the new feature without mentioning the rule: T4 without the reminder, and its
repeat. Two AI agents, the *readers*, went through everything that the model had written in each of these turns. They
saw the rule and the request, but not the code, the model or the result of the checks. They agreed on
{{reasoning.agreed}} turns, and another one decided the rest. Appendix A ends with an example of what these models
write. (Before that, two such readers had each read {{known.pages}} prepared pages with a clear answer, and
{{known.right}} readings were right.)

Table @reasoning@ sets these answers against the checks. {{reasoning.broken}} of these turns failed Reuse: the new
feature broke the rule, or there was no working feature, for example because the turn had ended at a limit. In
{{reasoning.broken.wanted}} of them, the agent had wanted to follow all of the rule, and in {{reasoning.broken.silent}},
it had not brought it up. [[thoughts = silent: So in most of these turns, the agent wrote nothing about the rule. |
wanted: So most of these turns did not fail for want of the intention, but later: in the code, or because the work was
not finished. | neither: So neither of the two stands behind most of these failures.]] But what a model writes does not
always show what guides it ([Reasoning Models Don't Always Say What They Think](#ref-unsaid)), so an agent that says
nothing about the rule can still follow it. And nothing here speaks about the Gemini models. As Section 6.1 says, they
see more of the conversation than Gemma.

**Did the agent think of the rule?** A grade shows that a new feature breaks the rule, but not why. For the two Gemma
models we can look further, because the service returns what they write while they reason. (For the Gemini models it
offers only summaries, and we did not ask for them.) In {{reasoning.turns}} scored turns of these two models, the
message asks for the new feature and does not mention the rule: T4 without the reminder, and its copy. Two readers went
through everything that the agent had written in each of these turns. They saw the rule and the request, but not the
code, the model or the result of the checks. (In a trial with {{known.pages}} pages whose right answer was clear, two
such readers had been right in {{known.right}} readings.) They agreed on {{reasoning.agreed}} turns, and another one
decided the rest. Table @reasoning@ sets these answers against the checks. Of the {{reasoning.broken}} turns in which
the new feature broke the rule, the agent had wanted to follow all of it in {{reasoning.broken.wanted}}, and it had not
brought it up in {{reasoning.broken.silent}}. [[thoughts = silent: So most of these failures begin before the code: the
agent does not think of the rule. | wanted: So most of these failures happen on the way from the plan to the code. |
neither: So neither of the two is behind more than half of these failures.]]

These readings only describe the data. The readers were AI agents. What a model writes does not always show what guides
it ([Reasoning Models Don't Always Say What They Think](#ref-unsaid)), so an agent that says nothing about the rule can
still follow it. We thought of this study when we had seen the first turns. And nothing here speaks about the Gemini
models. As Section 6 says, they see more of the conversation than Gemma.

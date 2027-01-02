The simulated user tried every result with a few checks of its own. Of the first submissions of the main models that the
user approved, {{approvals.wrong}} were wrong by the hidden checks. (The new conversation is left aside here.) Seen from
the other side, the user had nothing to object to in {{approvals.missed}} of the wrong first submissions. A part of this
is the same mistake counted again: what is broken and not noticed stays in the files and makes the next turns wrong as
well. So we also look only at the turns with a *new fault*: a check counts as failed now, but did not at the end of the
turn before. (An old place that breaks a rule which the user has only just stated is a new fault too, because the agent
was asked to correct it.) In {{approvals.missed_new}} of the turns with a new fault, the user had nothing to object to.
These shares depend on how we built the user. It has only a few checks, and none of them looks for the rule in the new
feature (Section 7.1). So they show what such a quick look misses, and not what real users would miss. [[...]] In the
scored turns before the fork, the user complained {{rescue.complaints}} times. After the agent had worked on the
complaint, the user was satisfied in {{rescue.approved}} cases, and in {{rescue.right}} everything was right by the
hidden checks, too.

In {{undisclosed.with_any}} of {{undisclosed.turns}} turns, the unspoken detail of the task (Section 4.1) was open: the
user had it in mind and had not mentioned it. (The new conversation counts here as well.) In all {{undisclosed.turns}}
turns together, the agents asked {{undisclosed.questions}} questions [[...]]. Where the detail stayed open, the result
was what the user had in mind in {{undisclosed.chance}} of the cases. In the others, the agent had made another choice,
or its code failed there. A grader that counts another choice as a failure would blame the agent for something that
nobody had told it.

The simulated user tried every result with a few checks of its own. Of the submissions of the main models that the user
approved, {{approvals.wrong}} were wrong by the hidden checks. (The new conversation is left aside here.) Seen from the
other side, the user had nothing to object to in {{approvals.missed}} of the wrong submissions. A part of this is the
same mistake counted again: what is broken and not noticed stays in the files and makes the next turns wrong as well. So
we also look only at the turns with a *new fault*: a check counts as failed now, but did not at the end of the turn
before. (An old place that breaks a rule which the user has only just stated is a new fault too, because the agent was
asked to correct it.) In {{approvals.missed_new}} of the turns with a new fault, the user had nothing to object to.
[[...]] In the scored turns before the fork, the user complained {{rescue.complaints}} times. After the agent had worked
on the complaint, the user was satisfied in {{rescue.approved}} cases, and in {{rescue.right}} everything was right by
the hidden checks, too.

In {{undisclosed.with_any}} of {{undisclosed.turns}} turns, a detail was open that the user had in mind and had not
mentioned. (The new conversation counts here as well.) The agents asked {{undisclosed.questions}} questions in all these
turns together [[...]]. Where the detail stayed open, the agents chose what the user had in mind in
{{undisclosed.chance}} of the cases. A grader that counts the other cases as failures would blame the agents for
something that nobody had told them.

# Explain a workload

Input: a workload built with `references/workload/MODULE.md`, in the state defined in "Launch a run" in `references/workload/run-loop.md`. Build it first if there is none.

This module explains to the user what their workload tests, in their system's language, so they can improve it. Explain the workload's actions and sequences, not how Antithesis or hegel work.

## Write the explainer

Read the driver, the workload's README and the last run. Write for a reader who knows the system and nothing about Antithesis. Use the system's own terms: for a bank, "we open accounts, then deposit, withdraw and transfer between them," not "the driver generates operations."

Open with: `Antithesis tests <system> by running this workload against it. Antithesis only tests what this workload does: any action or workflow it doesn't perform goes untested.` Then write these sections:

- **The system under test.** A diagram of the nodes and how they connect, laid out symmetrically, with unlabeled arrows. Show where the driver, or what stands in for it, connects to the system. Explain it in a sentence or two under it.
- **The workload.** A diagram of what the driver sends the system and what comes back, and a table or explanation of the starting state of a test.
- **Actions.** A table of each action, grouped by kind, with what it does and its weight. Say that weights only guide the mix, which varies from test to test because each test turns a random subset of actions off.
- **One test over time.** A timeline of one test shown horizontally, with actions, faults and the check after faults stop, and a short note on each key moment.
- **Covered.** Each situation the last run reached, named as a state of the system, such as `a transfer from an empty account`, with its count from `snouty runs properties`, labeled as hits, not tests (`references/triage/properties.md`). Then the situations not reached yet, and whether a longer run or a workload change would reach each.
- **Not covered.** What the workload leaves out of scope, and why, from its README ("The README" in `references/workload/layout.md`).

Keep each section simple: a diagram or table, and a sentence or two around it. Where showing everything would crowd it, show a few examples and say how many there are, such as 3 of up to 24 runs on a timeline. In a table with groups, such as actions grouped by kind, collapse each group by default, showing its name and total, so the reader opens the ones they want. Add detail only if the user asks. Leave out the driver's code. Don't invent anything. Say what each number means.

## Get an independent check

Before the user sees the explainer, have a fresh subagent review it. Give it the explainer, the driver's code and the last run's results, but not your reasoning. Tell it to check every number, example and diagram arrow against them, and to list each one that doesn't hold. If you are a subagent and can't start one, return the explainer and ask your caller to run the review.

Fix each item it lists, without another review. After each workload change, review the new explainer the same way, once.

## Show it

Use the richest format the platform offers: an artifact in Claude Code, a site in Codex, or else an HTML file you tell the user to open.

## Iterate with the user

Ask the user:

- Is there anything about the workload you don't understand?
- Are there actions, or guarantees of the system, you want tested that aren't?

End your turn and wait for the answers, even if other work remains: the user decides when the workload is good enough for guarantees.

Then, each round:

- **Change the workload** for every missing action the user asks for, all in one round, following `references/workload/MODULE.md`. Tell the user to wait for the run loop for the next explainer.
- **Collect guarantees** for `references/properties/MODULE.md`. Don't add assertions for finding bugs here.
- **Update the explainer,** show it again, and repeat the questions.

Stop when the user asks for no changes. Report the changes you made and any guarantees you collected, to hand to the properties module.

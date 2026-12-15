# Explain a workload

Input: the workload the user names, of any class. Classify it as "Classify it" in `references/workload/existing.md` says. If the system has none, build one with `references/workload/MODULE.md` first.

## Write the explainer

Read the workload's code, such as its driver or test commands, and its README. Then triage at least one Antithesis run of this workload, with `references/triage/MODULE.md`, launching one with `references/launch/MODULE.md` if it has none, so you can tie each explanation to what the workload did in the run. Write for a reader who knows the system and nothing about Antithesis. Use the system's own terms: for a bank, "we open accounts, then deposit, withdraw and transfer between them," not "the driver generates operations."

Open with: `Antithesis tests <system> by running this workload against it. Antithesis only tests what this workload does: any action or workflow it doesn't perform goes untested.` Then write these sections:

- **The system under test.** A diagram of the nodes and how they connect, laid out symmetrically, with unlabeled arrows. Show where the driver, or what stands in for it, connects to the system. Explain it in a sentence or two under it.
- **The workload.** A diagram of what the workload sends the system and what comes back, and a table or explanation of the starting state of a test.
- **Actions.** A table of each action, grouped by kind, with a brief explanation of what each does. Do not explain weights.
- **One test over time.** A sampled timeline from Antithesis shown horizontally, with actions, events, faults, and a short note on each key moment.
- **Covered.** Each situation the triaged run reached, named as a state of the system, such as `a transfer from an empty account`, with its count from `snouty runs properties`, labeled as hits, not tests (`references/triage/properties.md`). Then the situations not reached yet, and whether a longer run or a workload change would reach each.
- **Not covered.** What the workload leaves out of scope, and why.

Keep each section simple: a diagram or table, and a sentence or two around it. Where showing everything would crowd it, show a few examples and say how many there are, such as 3 of the 40 actions in a timeline. In a table with groups, such as actions grouped by kind, collapse each group by default, showing its name and total, so the reader opens the ones they want. Add detail only if the user asks. Leave out the workload's code. Don't invent anything. Say what each number means.

## Get an independent check

Before the user sees the explainer, have a fresh subagent review it. Give it the explainer, the workload's code and the triaged run's results, but not your reasoning. Tell it to check every number, example and diagram arrow against them, and to list each one that doesn't hold. If you are a subagent and can't start one, return the explainer and ask your caller to run the review.

Fix each item it lists, without another review.

## Show it

Publish the report to the user as an interactive webpage either hosted locally or in an artifact service you have access to and are allowed to use.

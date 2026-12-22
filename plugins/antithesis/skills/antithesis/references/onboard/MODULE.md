# Onboard a new user

Input: a system to test, from the user or from the quickstart, which already asked for the tenant and the system.

Take a user new to Antithesis through onboarding their system to their first bug report, and teach them what Antithesis is doing along the way. Take them through each of these milestones:

- a workload built and debugged through its validation runs, and explained;
- a test run triaged;
- at least one SUT bug found and debugged;
- a bug report for all SUT bugs.

Onboarding is done once the user has seen every milestone.

## How to guide

- **Teach as you go.** When a step starts, explain the concepts it lists, following "Writing for the user" in `references/session/MODULE.md`, and put the current one on the session page. Take each definition from `references/antithesis/explainer.md`, or `snouty docs search`. If the user says they know Antithesis, stop explaining, but continue the checkpoints.
- **Stop at the checkpoints.** At each step labeled a checkpoint, ask its questions in one message, and end it with what you'll do once the user answers and about how long it will take. Show what you're waiting for on the session page, notify the user if your harness can, such as with a push notification, end your turn, and wait. When the user answers, update the session page before you start the next step. This overrides the rule in `SKILL.md` against ending your turn on a question. Between checkpoints, work unattended.
- **Keep the session page** from the start, following `references/session/MODULE.md`, showing these steps.
- **Ask for more budget** and stop at a checkpoint when what's left won't cover the next milestone. If the user declines, go to "Recap".
- **Read before you ask.** Read the project's README, deployment and contributing docs before any checkpoint, and ask only what they don't answer.

## Steps

- **Check readiness.** Run `snouty doctor`, and follow `references/antithesis/snouty-setup.md` for any problem. Explain what Antithesis is. If the project has a session page, continue from the step it shows. If the project already has a workload, classify it with "Classify it" in `references/workload/existing.md`, and start at the first step not done.
- **Checkpoint: budget.** Explain what workloads are in Antithesis and how they test the user's software. Explain compute hours against wall-clock time, and the minimum cost of a run. Propose a plan to reach every milestone, within the given budget: validation runs while building the workload, then longer bug finding tests. Ask the up-front questions from `SKILL.md` in the same message.
- **Build the workload.** Follow `references/workload/MODULE.md` in full. Explain the driver, assertions, faults, runs and branching in the context of the first run.
- **Checkpoint: guarantees.** Explain the workload with `references/workload/explain.md`. Explain guarantees and properties. Then ask:
  - anything important that the workload doesn't do;
  - which guarantees matter: suggest up to 10, from the system's docs, tests, comments and past bugs;
  - what makes a bug severe for them, or whether you should judge it. Rank findings on the session page by the answer.
- **Add what the user asked for.** Add each missing action with `references/workload/MODULE.md`, and each guarantee with `references/properties/MODULE.md`. Name each change on the session page.
- **Launch a test run** with `references/launch/MODULE.md` and follow it with the triage module in `monitor` mode. Without a tenant, run the workload locally for an hour or more instead, as `references/workload/local-loop.md` says, and triage each failing assertion.
- **Checkpoint: first result.** When the run ends or the first failing property's triage finishes, explain moments and debugging sessions. Walk the user through one SUT bug, or the most likely candidate, and what the commands its triage ran at its moment found. If no run has found a SUT bug yet, propose the next step to find one, such as a longer run, expanding coverage, or another guarantee. Keep the run's triage going while you wait.
- **Find and report bugs.** Until a SUT bug is found, repeat the step the user chose, and return to "Checkpoint: first result" with each new result. Report SUT bugs with `references/issues/report.md`.
- **Recap,** in five lines or fewer. If onboarding stopped before a bug report, say what the runs reached and what they didn't. Cover what's set up, what the runs tested, what they found, what's still open, and what to do next, such as verifying a fix with `references/issues/verify.md`, a longer run, or testing on every release. Link the session page.

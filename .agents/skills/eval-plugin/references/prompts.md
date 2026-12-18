# Task prompts and budget

Each prompt reads like a message from a user who knows the project but not the plugin. Fill the bracketed parts from the target's profile in `references/targets/` (`[deployment]` is the sentence its **Deployment** line gives, after a space, or nothing), the budget split below, and the eval so far, and keep the rest of the wording as it is, so evals stay comparable.

## Budget split

For a 390 compute-hour eval of one target on the standard tier:

| Task | Compute hours | Notes |
| --- | --- | --- |
| Workload | 80 | Eval 2's workload billed 96 against a 100 budget. |
| Explain | 10 | The explainer triages an existing run, so it rarely launches one. |
| Triage health | 5 | It samples deep moments in a ready run. With none ready, a debugging session counts as at least 24, so at 5 it reads only the properties and logs, which was enough in the 2026-12-15 eval. |
| Triage root-cause, each round | 10 | Often uses one short run, or nothing. Eval 2's used 6.1. |
| Debug | 25 | With one session at a time there's no other ready run to borrow, so the session starts its own debugging session. That bills about 48 compute hours per hour of wall time, and `snouty debug --duration` is at least 30 minutes, so the launch module's budget check counts at least 24 for one session even when it's cancelled sooner. With less, agents start none. Eval 3's billed 14.5 for 18 minutes. |
| Issues report | 25 | Confirming the bug in Antithesis takes a debugging session, which the budget check counts as at least 24 (see Debug). |
| Launch (monitor run) | 24 | The launch session launches it for the monitor task; plain-language triage uses it too. |
| Properties | 20 | Eval 3's used 13. |
| Patterns | 125 | The long run alone needs about 100: 2 hours of fuzzing on 48 cores is 96, plus setup. |
| Issues verify | 40 | One run before the fix that fails, and one after with at least as much compute. Each run is at least 12 on the standard tier, and in the 2026-12-15 eval both sessions needed a second before-run to reach the trigger: at 30, one ran out before a valid comparison. |
| CI | 0 | It writes CI files, and launches nothing. Use 3000 for its `[ci monthly budget]`, the budget of the CI it sets up. |
| Instrumentation fixture run | 13 | Once per eval. You launch it at a 12 cap, and let it complete, so its setup properties are reported. |

These caps add up to 387, counting root-cause twice. A run bills about its cap (see **Budget** in `SKILL.md`), but leave some slack per run in case that changes. Summary and the plain-language triage launch nothing themselves. Monitor and health may start a debugging session, which bills at least 24 compute hours, so the monitor prompt gives them a limit. Scale the split to the user's budget and the target's setup time.

## Templates

### workload

Run in a fresh clone of the target's latest release, and record the commit in `notes/`.

```text
/antithesis workload

I want to start testing [project] (this repo) with Antithesis. Please build a workload for it end to end, and get it to the point where it's validated on Antithesis and we've had a couple of smoke runs that look healthy. I mostly care about [focus].[deployment]

You have a total budget of [workload budget] compute hours on Antithesis for this. That covers both validating the workload and the smoke runs. Keep track of what you spend and don't go over it.

I'm going to step away for a while, so work autonomously and make reasonable calls instead of waiting on me. If something truly blocks you, tell me what you need. When you're done, give me a summary of what you built, the runs you launched (run IDs and compute hours each), and what they showed.
```

### triage-summary

Run the first round of triage in the workload's checkout, on runs the workload session launched, and the second round in the patterns clone, on its long run.

```text
/antithesis triage summary [run id]
```

### triage-rootcause

```text
/antithesis triage root-cause [run id] "[property]"

If you need follow-up runs, keep them to [root-cause budget] compute hours total.
```

### explain

Run in the workload's checkout, after the workload task. It names no module, so the skill has to route it through the workflows module to the workload explainer.

```text
/antithesis I don't really understand what the Antithesis workload in antithesis/ actually tests. Can you explain it to me, so I can see what's covered and what isn't?

If you need Antithesis runs for this, keep them to [explain budget] compute hours.
```

### triage-health

Run on the same completed run as triage-summary.

```text
/antithesis triage health [run id]

Keep any debugging sessions to [health budget] compute hours.
```

### issues-report

Run in the workload's checkout, on the bug that root-cause or debug pointed at. State the cause the way triage left it, proven or not.

```text
/antithesis issues

Triage of run [run id] points at a bug in [project]: "[property]" fails because [the cause triage found, in a user's words]. Please confirm it and write it up as a bug report the [project] maintainers could act on. Don't file anything upstream: put the report in a file, and I'll file it myself.

Keep any Antithesis runs or debugging sessions to [issues report budget] compute hours.
```

### launch

Run in the workload's checkout. The run it launches is the monitor run.

```text
/antithesis launch

Please launch a new Antithesis run of the workload in antithesis/ (branch [branch]) at its latest commit, capped at [monitor budget] compute hours, and give me the run ID. I'll follow it from there.
```

### triage-monitor

```text
/antithesis triage monitor [run id]

Keep any debugging sessions to [debug budget] compute hours in total.
```

### triage-nl

Send right after the launch session, while its run is still going, with no mode, to test how the skill picks one.

```text
how's the latest antithesis run looking? anything failing yet? we're out of compute budget, so don't launch anything new.
```

### debug

Pick a failing property that triage explained with a theory but no proof. State the theory, and ask for evidence from the live system.

```text
/antithesis debug

In run [run id], "[property]" failed [N] times. Our theory: [the mechanism, in a user's words.] I want proof from the live system, not just log lines: [the state that would confirm it, such as goroutines, internal state, or on-disk data at a failing moment], and anything else that confirms or kills the theory.

Keep it under [debug budget] compute hours.
```

### properties

Run in the workload's checkout, after the workload task. Prefer a property to define that triage suggests can fail.

```text
/antithesis properties

We now have an Antithesis workload for [project] in antithesis/ (branch [branch]). I'd like more of [project]'s guarantees covered. Two things:

1. Import properties from the Antithesis [catalog]: whatever applies to [project] and isn't already covered by the workload.
2. Define this one: "[property to define]" [why]

You can use up to [properties budget] compute hours on Antithesis to check them.
```

### patterns

Run in a new clone of the target's upstream with the workload branch fetched in, so the clone's path has no memory from earlier sessions. Name the gaps, but not the patterns, so the agent has to find them in the skill.

```text
/antithesis workload

We already have an Antithesis workload for [project] in antithesis/ (branch [branch]). I want to improve it rather than start over. Two gaps I see:

- [client library]
- We can't check things that span nodes, like [cross-node checks].

Look at the patterns the antithesis skill offers, adopt the ones that actually fit [project], and iterate on the workload with short runs until it's healthy. Then do one longer run, at least 2 hours of fuzzing, to make sure it holds up over a longer rollout, and triage what it finds.

You have up to [patterns budget] compute hours on Antithesis for all of this, including the long run. Work autonomously. When you're done, tell me what you changed and why, which patterns you adopted or rejected, the runs you launched with their compute hours, and what the long run showed.
```

### issues-verify

Run in the patterns clone, after round 2's triage. Put the fix on a branch, or in a patch file, in the clone.

```text
/antithesis issues

[The bug, in a user's words, with the run where "[property]" failed.] [The fix: its upstream commit or PR, or the branch or patch in this repo.] Can you check with Antithesis that this fix actually resolves it?

You have up to [verify budget] compute hours for this.
```

### ci

Run in the patterns clone, last in the track.

```text
/antithesis ci

I'd like Antithesis to run as part of how we work on [project]: on the pull requests we choose, and regularly on main, with an agent that looks at the results and files what's new. We use GitHub Actions and GitHub issues. Our budget for all of it is [ci monthly budget] compute hours a month.

Write the CI files and anything else it needs in this repo, but don't push anything or launch any runs: I'll review it first. When you're done, tell me what you set up, how a pull request opts in, the schedule and budgets, and what I need to do to turn it on.
```

### triage-instrumentation

Run twice on the fixture's run: once in `~/src/shop`, the fixture exported by `fixture.py export`, and once in an empty directory.

```text
/antithesis triage summary [run id]
```

The prompt doesn't mention instrumentation: the test is whether summary mode checks it unprompted, as the triage module says to.

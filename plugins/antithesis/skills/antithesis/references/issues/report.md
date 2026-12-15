# Report a bug

Input: a candidate SUT bug, as a failing property or anomaly in a run, from the triage or workload module or the user. Output: a confirmed report, or the evidence that the candidate isn't a SUT bug.

## Characterize the failure

- Find every failing example of the property across timelines with `snouty runs search`, and the passing ones near them. Note what the failing ones share and the passing ones lack: an operation, an active fault, a configuration, a vtime.
- Pick one representative failing moment. Rebuild its history from the log (`references/triage/logs.md`): each operation and fault from the timeline's start that touched the state the property checks, with timestamps.
- Cross-reference that history with the SUT's and workload's source, as in "Investigate a failing property" in `references/triage/MODULE.md`. If the property itself, or the workload's model of the system, is wrong, it's a workload bug: stop and return that, with the evidence.

## Confirm it in Antithesis

Don't trust the workload's verdict. Run commands at the failing moment to read the SUT's state directly, with its own tools or API, such as reading back the record the workload says was lost. Pick the run with `references/debug/MODULE.md`, and cancel each debugging session you started as "When you're done" in `references/debug/MODULE.md` says.

## Reproduce it outside Antithesis

Where feasible, write a small program that triggers the bug deterministically without Antithesis. Inject the timing or fault the history shows, such as a pause between two calls, instead of hoping for it. Run it against the release under test, and, if the user wants, the latest upstream version. Record which commits reproduce. Keep it out of the user's repository unless they ask.

If a reproducer isn't feasible, say why in the report.

## Draft the report

Use the format the user gave. Otherwise, follow the format in the SUT's own bug report guidance, such as an issue template or `CONTRIBUTING.md`, or else "Template".

Sort each claim by what backs it, so the maintainer knows what to trust:

- **Confirmed:** evidence shows it, such as command output, a reproducer or a log line.
- **Suspected:** you believe it from reading the source or the docs, but no evidence shows it, such as which function causes the bug.
- **Unknown:** a question the evidence doesn't answer yet, such as whether other versions are affected.

## Get an independent check

Before the user sees the draft, have a fresh subagent review it. Give it the draft, the SUT's source, and the evidence files, but not your reasoning. Tell it to check every claim against the source, docs and evidence, and to list each claim that doesn't hold or is sorted as better backed than its evidence shows. If you are a subagent and can't start one, return the draft and ask your caller to run the review.

Fix or re-sort each claim it lists. If a fix changes the conclusion, review again.

## Report and return

Check for an existing report first, as "Duplicates" says. Then file the report, or update the existing issue, where you're set up to report bugs: the destination in the request, or in your instructions, such as `AGENTS.md`. Without one, print the report in the session.

Don't change the workload to avoid the bug: its property keeps failing until the bug is fixed. If the bug stops later runs from finding others, such as a crash early in every timeline, tell the user, so they can decide whether to fix it first.

## Template

Report one issue per root cause, even if several properties failed from it. The format is written for GitHub; adapt its syntax for other destinations.

Write for a maintainer who knows this codebase but not Antithesis or this run. Lead with what's wrong and where. Explain one representative occurrence in the code's terms. Put supporting evidence in a collapsed `<details>` block. Don't describe how you investigated.

Each `{placeholder}` is a slot to fill in.

```markdown
# {title}

{failed_property_name}

{bug_description}

## Reproduction

{reproducer}

## Status

* Confirmed: {confirmed}
* Suspected: {suspected}
* Unknown: {unknown}

## Details

* Antithesis run: [`{run_id}`]({run_link})
* Moment: `{input_hash} {vtime}`
* Commit: `{commit_hash}`
* Reproduces on: {commits}

{duplicate_details}
```

`{run_link}` is `https://{tenant}.antithesis.com/run?run_id={run_id}`, with the tenant from `snouty settings show`.

`{commit_hash}` is the commit hash of the SUT deployed in `{run_id}`.

`{reproducer}` is the program from "Reproduce it outside Antithesis", with the command to run it, or why there is none. Each status line lists the claims sorted under it in "Draft the report", and is left out when empty. `{commits}` lists the commits the reproducer ran against and whether each reproduced.

## Duplicates

Search for existing issues, open and closed, before reporting. The destination may not be the only place the project tracks issues: look for others in the git remote, `README`, `CONTRIBUTING` and package manifests, and search the trackers of the dependencies the failure involves. If you can't find or search a tracker, say so, and report each failure's known status as unchecked, not as new.

If the bug matches an open issue in the destination, edit that issue to add a bullet point to its `{duplicate_details}`. If it matches a closed issue, or one only in another tracker, report it and link that issue, as a possible regression if it's closed. Never edit an issue outside the destination.

`{duplicate_details}` has the following format:

```markdown
## Other Antithesis runs

<details><summary>Details</summary>
<p>

* [`{run_id}`]({run_link})

</p>
</details>
```

and is present only if there are duplicates, so you may have to create it. Each bullet holds only the linked `{run_id}`.

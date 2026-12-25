# Triage agent

The triage agent is a coding agent, run headless with the Antithesis plugin installed, that triages a finished run with `references/triage/MODULE.md` and reports what it finds. Use the agent CLI the project already uses, such as `claude -p` or `codex exec`.

## When it runs

- **After a short run,** such as a pull request or daytime run, in the job that launched it: wait with `snouty runs wait`, then start the agent.
- **After a long run,** such as the nightly run, in a sweep job scheduled after the run should end, since a CI job's time limit can be shorter than the run. The sweep lists the scheduled runs with `snouty runs list --json --created-after`, from its last pass minus the longest run's duration, filtered by source, launcher and test name, and starts the agent for each that has ended and that it hasn't triaged. Keep the list of triaged run IDs where the next sweep can read it, such as a CI cache or artifact.

## What it decides

The agent explains and reports; it never decides a gate. The pull request gate passes or fails on the property comparison in "Pull request gate" in `references/ci/MODULE.md`, computed in the job, so a gate gives the same answer for the same run.

## The prompt

Give the agent everything it would otherwise ask the user, since nobody answers: the run, the mode, the compute budget for its runs and debugging sessions, where to report, and what not to do. Have every run it launches leave out `--source` and use a test name of its own, such as `<repo>/<workload>/triage`, so the sweep and the pull request gate never mistake it for a scheduled run. For example, for the nightly run:

```text
/antithesis triage summary <run_id>. This is the nightly run of main.
Compute budget: 100 compute hours. Root-cause each new failure you're confident
is a bug. File each new one as a GitHub issue in <owner>/<repo>, labelled
`antithesis`, and add this run to the issues of known ones. A property that
passed in the previous run of main, <previous_run_id>, most likely broke in the
commits between <previous_commit> and <commit>: start there. Launch any run
without --source and with --test-name <repo>/<workload>/triage. Don't push code
or open pull requests.
```

Adapt it per piece:

- **Pull request run:** report on the pull request instead of the tracker, and focus on the properties that failed the gate.
- **Daytime run:** triage only the properties that failed for the first time since the previous run on the same source, and notify the team; leave the rest to the nightly run.
- **Nightly run:** triage every failure, root-cause the likely bugs, and file the new ones.

## Permissions

Run the agent with the least access it needs: the Antithesis API key, read access to the repository, and write access only to the tracker or the pull request it reports to.

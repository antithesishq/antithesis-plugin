# Run Antithesis continuously

Input: a project with a workload that launches, and a request to run Antithesis as part of its development process. Without a working workload, build one first with `references/workload/MODULE.md`.

Set up three pieces, fitted to the project's CI system, branch model and tracker:

- **Pull request gate:** an Antithesis run that a pull request opts into, and that blocks its merge while it runs or fails.
- **Integration branch schedule:** runs on `main`, or each branch or merge queue that integrates changes, on a schedule.
- **Triage agent:** a headless agent that triages each finished run and files what's new, as `references/ci/agent.md` describes.

What follows sets the goals and defaults of each piece. How to build it is the project's choice: reuse the CI system, scheduler, secret store and bots it already has, and add no service it doesn't need. `snouty launch --help` and snouty's [CI guide](https://github.com/antithesishq/snouty/blob/main/CI.md) cover credentials, image builds, commit statuses and a GitHub Actions example; follow them for the launch itself.

## Survey the project

Find, from the repository and its CI configuration:

- the CI system, and whether its jobs can run Docker and hold secrets;
- the integration branches, and whether merges go through a merge queue;
- the issue tracker, and the labels or components that Antithesis findings should get;
- where the team gets notified, such as Slack or Discord (`snouty docs show setup/tooling_integrations`);
- whether CI can run a coding agent headless, with the Antithesis plugin and the secrets it needs.

Then ask the user, in one message, for what the project doesn't say: the monthly compute budget, how a pull request opts in, the cadence and the budget per run, and where findings go. Propose the defaults below in the same message.

## Pull request gate

- **Opt in per pull request,** with a label, such as `antithesis`, or a comment command. Never launch for every pull request. Skip a pull request whose head repository isn't the base repository, whatever the trigger: a comment or `pull_request_target` trigger runs with the repository's secrets even for a fork, so never build a fork's code in a job that holds them. Accept a comment command only from someone with write access to the repository: on a public one, anyone can comment, and each run is billed.
- **Gate only the pull requests that opted in.** A required check that never reports blocks every pull request, so make the required check a job that always runs: it passes at once without the opt-in, and with it, launches, waits with `snouty runs wait`, and passes or fails on the result. When the opt-in arrives after the check passed, set that check on the pull request's head commit back to pending before the launch, and report the result on it: a comment-triggered job doesn't report on the head commit by itself. For a merge queue, run the gate in the queue for the pull requests that opted in.
- **Fail on what the pull request introduced.** Fail the gate on each property that fails in the pull request's run, unless it also failed in a recent run on the base branch: the scheduled runs from `snouty runs list --json` with that branch's source and test names, over the last day and the latest nightly run. A property with no failure there fails the gate, a new one too. A property that already fails on the base branch, even rarely, is the schedule's concern, not the pull request's. For the same reason, don't make the commit status that `ANTITHESIS_GITHUB_TOKEN` posts a required check: it fails on any failing property.
- **Keep it short.** Use a budget that finishes in about 30 minutes, such as 24 compute hours on `standard`; see `--max-compute-hours` and `--performance-tier` in `snouty launch --help`.
- **Run the latest commit.** On a push to an opted-in pull request, cancel the old run with `snouty runs cancel` and launch again.
- **Leave history alone.** Never pass `--source` on a pull request run.
- **Report on the pull request:** the triage agent comments with what failed and why, so the author can act without opening Antithesis.

## Integration branch schedule

- **Run short and often during working hours,** such as every two to three hours from the start to the end of the team's day, when most changes land. Each run catches a regression within a few commits of the change that caused it. Skip a run when the branch has no new commit since the last one.
- **Run long at least once a night,** with the largest budget the monthly budget allows, so it explores far more than the daytime runs. Auto-triage it, and file its new findings.
- **Pass `--source <repo>/<workload>/<branch>`** on every scheduled run, so property history and the pull request gate's comparison have a baseline per branch. A tenant can hold several projects, so keep sources and test names unique to the project, and select runs by source, launcher and test name, never by source alone.
- **Never overlap runs on one branch.** If the last run is still going at the next slot, skip the slot.
- **Name the runs** with `--test-name`, such as `<repo>/<workload>/main-daytime` and `<repo>/<workload>/main-nightly`, so the triage agent and people can tell them apart in `snouty runs list`.

When a property starts failing, the run before it on the same source passed: the commits between their `vcs.version_id` parameters hold the likely cause. The triage agent narrows it there first.

## Compute

The task's 300 compute hour default in `SKILL.md` doesn't cover recurring runs. Don't enable a schedule until the user sets a monthly budget. Size each piece's budget so the total fits it, and tell them the expected monthly spend: runs per day times compute hours per run, plus an estimate of pull request runs and the triage agent's debugging sessions. Check it against `snouty runs usage --rollup week` after the first week.

## Verify

- Run each piece once by hand: open a pull request that opts in, trigger the schedule, and hand a finished run to the triage agent.
- Check that a pull request without the opt-in isn't blocked.
- Write down the setup in the repository, next to the workload: how to opt a pull request in, the schedule, the budgets, where findings go, and how to change each. Report the same to the user.

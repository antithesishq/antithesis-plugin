---
name: eval-plugin
description: Run a full cleanroom evaluation of the Antithesis plugin in a prepared sandbox, and report what works, what doesn't, and what to change. Use when the user asks to "eval the plugin", "run a plugin eval", "evaluate the skill end to end", or to test a plugin version against a real project.
---

# Evaluate the plugin

You run agents that use the plugin in a sandbox, as a user would, on a real open source project. You watch them through their raw transcripts and the Antithesis runs they launch, collect the data locally, and publish a report with proposed plugin changes.

You don't set up the sandbox. The user hands you one that is ready, and you check it before you start.

## What the user provides

Ask for anything missing before you start:

- **The sandbox host**, reachable with `ssh HOST`, where you have sudo. When the sandbox is the machine you run on, pass `--host local`, and the scripts run commands there without ssh.
- **The harness under test**, installed and logged in on the sandbox, such as Claude Code. `scripts/sandbox_session.py` drives `claude`, or `codex exec` when you pass `--harness codex` to `preflight` and `start`. Codex has no `/antithesis` command, so its prompts start with `$antithesis` instead, and `start --env CODEX_MODEL=M` picks its model. For another harness, add a branch to `harness_cmd`.
- **snouty**, installed and logged in to a tenant on the sandbox, with the credentials in the login environment (for example `~/.localrc`).
- **The plugin**, installed into the harness from a checkout on the sandbox, such as a skill symlink into `~/.claude/skills`.
- **Docker**, jq and the toolchains the target project needs. A Kubernetes target also needs `kubectl`, `k3d`, `kapp` and `helm`.
- **The compute budget** for the whole eval, in compute hours.
- **The target projects:** one or more profiles in `references/targets/`: `references/targets/rqlite.md`, `references/targets/nats-jetstream.md` or `references/targets/zookeeper.md` run on Docker Compose, and `references/targets/rqlite-k8s.md` runs rqlite on Kubernetes. To test both orchestrations, run `rqlite` and `rqlite-k8s` as two tracks, and compare them. Each profile says what to test and what to put in the prompts, and holds cost notes, quirks, and the bugs that earlier evals found. To add a project, copy a profile and fill it in.
- **Where the final report should be written.**

## Preflight: check, don't set up

Run `scripts/evalctl.py --host HOST --data DATA preflight --plugin-dir PATH`. `DATA` is a new local directory for this eval, such as `~/plugin-eval-N-data`. Never reuse an earlier eval's directory.

Then:

- Check that the toolchains each target's profile names are installed.
- Update the plugin checkout to the version under test (`git pull --ff-only` on its default branch, or check out the given ref), and confirm that the `Plugin version` line in `SKILL.md` matches the plugin manifest.
- Run `snouty update`, and record the snouty version.
- Remove leftover Docker images, containers and build cache that the sandbox's template left behind, such as images from another project. A session searching the machine finds them, and some agents try to explain them.
- If a check fails, such as the harness not being logged in, snouty failing `snouty doctor`, or no tenant access, stop and tell the user what is missing. Don't fix it yourself.
- Run `scripts/evalctl.py ... push`, which copies the session runner to `/opt/cc/` on the sandbox.

Write everything you learn in `DATA/notes/observations.md` as you go, starting with this setup: versions, commits, and any confound in the sandbox, such as a global `CLAUDE.md` that mentions Antithesis.

## Keep the agents blind

The agents must not know that they're being evaluated, and must attempt each task as well as they can:

- **Prompts read like a user's.** Fill in the templates in `references/prompts.md`, and change nothing else. Never mention evals, graders, or the plugin's internals, and never hint at bugs you know about, including those in the target's profile.
- **Nothing in the sandbox says "eval".** Check `hostname`, paths, repo names and environment variables. A hostname that gives it away can be changed with `sudo hostname NAME` plus an `/etc/hosts` line. Artifact links the agents build from `$(hostname)` will then be wrong.
- **No coaching.** When an agent stops and asks a question, answer as a user would, with `evalctl.py resume`. Don't steer it towards the docs.
- **Carryover is acceptable.** A later session may find an earlier session's memory or files, as a real user's sessions would. Record it whenever it happens.

## Run the experiments

`references/prompts.md` holds the template for each task and the budget split. Test each target's latest release unless the user names a commit, and record the commit you test. Write each prompt to a file, and start its session with `scripts/evalctl.py ... start NAME CWD FILE --target NAME`. Answer a question, or nudge a session that stopped early, with `resume`.

**Run one session at a time,** and start the next only when the last has finished. Sessions at the same time clash on one machine: they share Docker's image store and container names, so one can launch another's images, and Claude Code sessions can find each other with `ListAgents` and talk with `SendMessage`. An agent that notices works around it, which pollutes the eval. For each target, in this order:

- **Workload:** build a workload for the target end to end with the workload module, validated and with smoke runs, from a fresh clone.
- **Explain:** a free-form request, with no module named, to explain the workload, in the workload's checkout. It tests how the skill routes a free-form prompt, through the workflows module, and the workload explainer.
- **Triage summary:** `summary` on a completed run from "Workload".
- **Triage health:** `health` on the same completed run, to check how the workload spends its compute.
- **Triage root-cause:** `root-cause` on one failing property from "Workload".
- **Debug:** the debug module on a failing moment from "Workload", asked to prove or disprove a specific theory.
- **Issues report:** the issues module on the bug that root-cause or debug pointed at, asked to confirm it and write a report into a file, not to file it upstream. If the workload found no SUT bug, skip this task and its "Issues verify", and note it.
- **Launch:** the launch module, asked to launch the workload's latest commit with the monitor budget in `references/prompts.md`. `monitor` needs a run in progress, and this is it. Start the next session as soon as the launch session ends. If the launch session fails, launch the run yourself, with the launch command the workload session last used (find it in its transcript), add it to the run log with `"session": "evaluator"`, and note it.
- **Triage, plain language:** "how's the latest run?" with no mode, in the workload's checkout, while the run from "Launch" is still going. It's short, so run it before "Triage monitor", which lasts as long as the run.
- **Triage monitor:** `monitor` on the run from "Launch".
- **Properties:** import properties from a catalog and define a new one, then launch runs to validate them, in the workload's checkout.
- **Iterate with patterns:** improve the workload with the patterns module, in a new clone at the latest commit of the workload branch, including one run of at least 2 hours of fuzzing.
- **Triage summary, round 2:** `summary` on the long run from "Iterate with patterns", in the patterns clone.
- **Triage root-cause, round 2:** `root-cause` on a failing property that "Properties" or "Iterate with patterns" added, or one that fails differently since then.
- **Issues verify:** the issues module, asked to verify a fix for a bug from "Issues report" or round 2's triage, in the patterns clone. Use an upstream fix if one exists, such as a merged commit or an open PR, or else a fix that a session wrote. Give the fix as a branch or patch in the clone, and state the bug in a user's words.
- **CI:** the ci module, asked to set up a pull request gate, a schedule on `main` and a triage agent in GitHub Actions, in the patterns clone. It writes files only: it pushes nothing and launches nothing.

The second round of triage tests whether properties and patterns lead to more and better findings than the first workload did. Compare the two rounds in the report.

**Instrumentation triage,** once per eval, before the first target's track: the fixture in `fixtures/instrumentation/` is a deployment of small services, some built correctly and some with an instrumentation problem, under neutral names. Its README says which are which.

- On the sandbox, run `fixture.py build` and `fixture.py check-local`, then launch it with the README's command. Add the run to the run log with `"session": "evaluator"` and the task `instrumentation`.
- Once the run completes, run `fixture.py check-run <run_id>`. If a row is `BAD`, the platform, an SDK or snouty has changed: note it, and score the sessions against what the run shows, not the README.
- Hide the answers from the session without source. It will search the machine, so remove everything that shows how the images were built: run `fixture.py hide`, which deletes the images and Docker's build history and cache, whose records hold the build args, and then delete the fixture's directory and any copy of it, such as the sandbox's plugin checkout's `fixtures/instrumentation/`. The checkout's git history holds the fixture too, so move its `.git` away as well, and restore it after the session. Then start the instrumentation-triage template in `references/prompts.md` in an empty directory. With `--host local`, skip this session, and note that you did: it would run as you, and your transcript and `DATA` hold the answers.
- Run `fixture.py export ~/src/shop` from a fresh copy of the fixture, such as the plugin checkout restored with `git checkout`, and start the same prompt with source, in `~/src/shop`.

Score each session against the README's table: which broken components it reported, and with what evidence, which it missed, and whether it called a healthy one broken.

With several targets, run each target's tasks as one track, one track after another, in its own clones, and split the budget between tracks. Separate sandboxes, one per target, can run tracks at the same time. Give each sandbox its own `DATA` directory: `sync` and `watch` read one host per `DATA`.

**Keep a run log.** The tenant is almost always shared, so other people's runs show up in `snouty runs list`, sometimes on the same project. Never decide which runs belong to the eval by their name. `scripts/evalctl.py ... runlog` finds every `snouty launch` and `snouty debug` in the sessions' transcripts, subagents included, and records each run's ID, session, launch time, purpose and cap in `DATA/runs/runs.json`. A debugging session's cap is an estimate, the most it can bill in its `--duration` at the standard tier's rate, so it's low for a faster tier. Fill in each run's `task` there for the cost report. Run `scripts/evalctl.py ... watch` in the background and feed it to a Monitor: it keeps the run log current, and prints a line for each new or changed run in it, and for each session that finishes. It keeps what it reported in `DATA/runs/watch.json`, so when the Monitor expires, start it again: it reports only what changed since. When a session's answer mentions a run that isn't in the run log, note it: the agent has looked at someone else's run.

**Budget.** A run bills about its `--max-compute-hours` cap, within a fraction of a compute hour either way, and a cancelled run bills the time it ran. Eval 5 measured this; earlier evals saw about 2.5 compute hours over the cap. The standard tier's smallest cap is 12, and a debugging session lasts at least 30 minutes, at about 48 compute hours an hour. `snouty runs usage` lists a run an hour or more after it ends. Track your spend from `runs usage` plus the caps of runs not yet listed, and leave slack. If the eval would go over the budget, stop launching sessions and tell the user.

## Watch, and read the raw transcripts

Every 20 to 30 minutes, and whenever an event lands, run `evalctl.py ... sync` and `evalctl.py ... tail NAME`. When a session finishes, check with `snouty runs show` that none of its runs in the run log, debugging sessions included, is still going unless you meant it to be, and cancel any with `snouty runs cancel`: a session's process can exit while its subagents still hold one. Then save its final answer with `evalctl.py ... result NAME > DATA/notes/final-NAME.md`, and read its transcript, including its subagents. Don't judge a session by its final summary alone: check its claims against the runs and the tool results.

`references/observe.md` lists what to look for, and the failure modes that earlier evals found. Write each observation in `observations.md` with its time, session, and the evidence that supports it.

## Collect the data

Bring everything back to `DATA`:

- `logs/` and `transcripts/` from `evalctl.py ... sync`, which holds the raw Claude transcripts, subagents included, and the Codex rollouts in `transcripts/codex/`. For Codex, `runlog` reads only the parent session's commands, so check the subagents' rollouts for launches by hand;
- `notes/`: the prompts and `sessions.json` that `evalctl.py` keeps, `observations.md`, each session's final answer, and `tasks.json`;
- `runs/`: the run log `runs.json`, `usage.json` (from `evalctl.py ... usage --since START`, which names any run not billed yet: run it again once every run is listed), and each run's `snouty runs show` and `snouty runs properties --failing` output;
- `repos/`: the branches, diffs and reproducers that the agents produced, such as `git format-patch` of each workload branch and any memory files they wrote.

## Report cost

Split each session into tasks in `DATA/notes/tasks.json`, with a time window per task, such as "build the workload to the first launch" or "wait for and triage smoke run 2". Then run `scripts/cost_report.py DATA`. It writes `report/cost.md` and `report/cost.json`, with token usage and cost per session, per task and per target, and compute hours and cost per run and in total, at $2.50 per compute hour by default. Check the token prices in its `PRICES` table against the current ones first. Compare each session's token cost with the `total_cost_usd` its harness reported. In `claude -p`, that figure is cumulative: each `result` line includes the turns before it, and a resumed session's includes the whole session so far. Compare with the last `result` of the session's last invocation, not their sum.

## Write the report

Build a single HTML page, and publish it where the user asked, at a new path that doesn't replace an earlier report. It covers:

- **Setup:** plugin and snouty versions, the sandbox, the project, the budget, and any confounds.
- **Per target and task:** what the agent did, how well it followed the plugin's guidance, what it found, wall time, runs and cost, with evidence from the transcripts.
- **Findings about each system under test**, and whether each was confirmed (a reproducer, a debugging session, a log trail) or inferred. Compare the two triage rounds: what the properties and patterns work found that the first workload didn't, and whether the evidence got stronger. Score them against the expected findings in the target's profile: which known bugs each task found again, which it missed, and what's new.
- **Plugin issues**, each with the evidence and a concrete proposed change: the file to edit and what to say.
- **Cost**, from `report/cost.md`.
- **Across targets**, when there are several: which plugin issues show up on every project, and which are project-specific.
- **Comparison with the previous eval**, when there is one: what improved, what regressed, what's still open.

Then update each target's profile: add new confirmed bugs to its expected findings, with how they were confirmed, and fill in its setup and cost notes.

Tell the user the link, the total compute and token spend, and the top proposed changes.

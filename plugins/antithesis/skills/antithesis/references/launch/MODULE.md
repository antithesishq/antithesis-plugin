# Launch an Antithesis run

Input: a workload to run in Antithesis, and optionally the launcher, compute budget or other parameters to use.

## Steps

- **Pick the workload.** Work out from context which workload to launch and where its config directory is. If it's unclear, ask.
- **Check the config directory.** `snouty launch` copies all of it into the config image, so it should only contain a `docker-compose.yaml` or a `manifests/` directory, any files they mount, and any environment files (like .env). Consider using a `.dockerignore` if you can't restructure the config directory. `docker-compose.yaml` means Docker Compose, and `manifests/` Kubernetes: read only that orchestration's page, `references/workload/orchestration/compose.md` or `references/workload/orchestration/kubernetes.md`.
- **Build and validate it,** following "Build and validate" in `references/workload/orchestration/<orchestration>.md`. Continue only once it passes.
- **Pick the launcher** from "Launch" in `references/workload/orchestration/<orchestration>.md`, unless the user names another, and do what it says before a launch.
- **Pick the flags.** Use the flags from context, such as the workload's harness. Pick the faults with `--fault-tolerance`, and keep containers out of them with `--fault-exclusions` ("Excluding containers" in `references/antithesis/faults.md`), rather than with `--param`. Always pass `--max-compute-hours`, rather than relying on the server's default, sized as "Run length" says. For the faults, compute budget and tier, see `--fault-tolerance`, `--fault-exclusions`, `--max-compute-hours` and `--performance-tier` in `snouty launch --help`. Add `--param attrs.plugin_version=<version>` with the plugin version from `SKILL.md`.
- **Launch it** with `snouty launch` and report the run ID from its output to the user.

## Run length

Size `--max-compute-hours` by what the run is for, at the tier's cores per wall-clock hour ("Performance tiers" in `references/antithesis/explainer.md`):

- **Building a workload:** short runs, as `references/workload/run-loop.md` says.
- **A spot check,** such as a quick look at a change: about 1 hour, 48 compute hours on `standard`.
- **Testing a system:** 2 to 8 hours, 96 to 384 compute hours on `standard`, up to what's left of the budget. Short runs miss the rare states Antithesis exists to find, so don't cut a testing run short to save hours.

## Compute budget

The task's compute budget, from the user or the default in `SKILL.md`, covers every test run and debugging session that you or your subagents start for the task. In the sum below, your runs and sessions include those your subagents started. A debugging session bills its tier's cores for each hour until it ends or you cancel it. Before you launch a run or start a debugging session, add up:

- the compute hours of your runs and sessions that have ended, from `snouty runs usage --after <when the task started>`. It lists every run on the tenant, so count only the run IDs of yours ("Finding your runs");
- the `--max-compute-hours` of your runs still going, and, for each open session, the larger of its tier's minimum and its cores times the hours so far, which `runs usage` doesn't list until they end;
- the new run's `--max-compute-hours`, or the new session's cores times the time you expect to use it, including the boot and rewarm, and at least its tier's minimum ("Performance tiers" in `references/antithesis/explainer.md`). Count the time you need, not its `--duration`, since you cancel it once you're done.

Start it only if the total stays within the budget. Otherwise, stop and tell the user what you've spent and what you'd run next. Give each subagent that may start runs or sessions its share of what's left, as its budget.

## Finding your runs

Keep a list of the run IDs you launch; the compute budget counts from it. `snouty launch` and `snouty debug` also record the agent session that ran them as run attrs, when they can detect one: after your first run, read `attrs.agent_session_id` from its `parameters` in `snouty runs show <run_id> --json`. To recover your session's runs and debugging sessions, such as after compaction:

```sh
snouty runs list --json -n 200 | jq -c 'select(.parameters["attrs.agent_session_id"] == "<session_id>")'
```

It searches only the tenant's last 200 runs, and misses other sessions' runs.

## Setup timeout

Fuzzing starts only once the workload reports setup complete, so keep setup fast. Raise `--setup-timeout` only if setup genuinely can't finish within the default.

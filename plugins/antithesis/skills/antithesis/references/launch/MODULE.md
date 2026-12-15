# Launch an Antithesis run

Input: a workload to run in Antithesis, and optionally the launcher, compute budget or other parameters to use.

## Steps

- **Pick the workload.** Work out from context which workload to launch and where its config directory is. If it's unclear, ask.
- **Check the config directory.** `snouty launch` copies all of it into the config image, so it should only contain a docker-compose.yaml (or Kubernetes manifest), any files referenced in mounts, and any environment files (like .env). Consider using a `.dockerignore` if you can't restructure the config directory.
- **Keep `internal: true` out of `docker-compose.yaml`.** It breaks the run in Antithesis. If a network there sets it, move the setting into `docker-compose.coverage.yaml` (`references/workload/local-loop.md`), so local runs still check that the workload needs no internet.
- **Build it.** Antithesis runs only `linux/amd64` images, and snouty pushes the local images as they are. For a Docker Compose workload, in the config directory, run:

  ```bash
  export DOCKER_DEFAULT_PLATFORM=linux/amd64
  docker compose build && docker compose pull --ignore-buildable
  ```

  Rebuild before every launch: a local run rebuilds the images for the host.
- **Validate it.** Run `snouty validate <config_dir>` and continue only once it passes.
- **Pick the launcher.** Use `basic_test` for Docker Compose and `basic_k8s_test` for Kubernetes, unless the user names another.
- **Pick the flags.** Use the flags from context, such as the workload's harness. Pick the faults with `--fault-tolerance`, and keep containers out of them with `--fault-exclusions` ("Excluding containers" in `references/antithesis/faults.md`), rather than with `--param`. Always pass `--max-compute-hours`, rather than relying on the server's default. For the faults, compute budget and tier, see `--fault-tolerance`, `--fault-exclusions`, `--max-compute-hours` and `--performance-tier` in `snouty launch --help`. Add `--param attrs.plugin_version=<version>` with the plugin version from `SKILL.md`.
- **Launch it** with `snouty launch` and report the run ID from its output to the user.

## Compute budget

The task's compute budget, from the user or the default in `SKILL.md`, covers every test run and debugging session that you or your subagents start for the task. In the sum below, your runs and sessions include those your subagents started. A debugging session bills about 48 compute hours for each hour it stays available. Before you launch a run or start a debugging session, add up:

- the compute hours of your runs and sessions that have ended, from `snouty runs usage --after <when the task started>`. It lists every run on the tenant, so count only the run IDs of yours ("Finding your runs");
- the `--max-compute-hours` of your runs still going, and 48 per hour of the `--duration` of your open sessions, which `runs usage` doesn't list until they end;
- the new run's `--max-compute-hours`, or 48 per hour of the new session's `--duration`.

Start it only if the total stays within the budget. Otherwise, stop and tell the user what you've spent and what you'd run next. Give each subagent that may start runs or sessions its share of what's left, as its budget.

## Finding your runs

Keep a list of the run IDs you launch; the compute budget counts from it. `snouty launch` and `snouty debug` also record the agent session that ran them as run attrs, when they can detect one: after your first run, read `attrs.agent_session_id` from its `parameters` in `snouty runs show <run_id> --json`. To recover your session's runs and debugging sessions, such as after compaction:

```sh
snouty runs list --json -n 200 | jq -c 'select(.parameters["attrs.agent_session_id"] == "<session_id>")'
```

It searches only the tenant's last 200 runs, and misses other sessions' runs.

## Setup timeout

Fuzzing starts only once the workload reports setup complete, so keep setup fast. Raise `--setup-timeout` only if setup genuinely can't finish within the default.

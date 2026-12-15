# Check a run's health

This mode checks how the workload spends a run's compute: CPU, log volume, memory, timeline depth and progress. A workload with one of these issues can pass every property and still find few bugs. Failing properties belong to the other modes, and setup problems, such as instrumentation or a slow setup, to `references/workload/run-loop.md`.

## Gather the evidence

- **Read the efficiency properties** with `snouty runs properties <run_id> --detail --name <name>`, for each of `Virtual time per wall time`, `Test ran with full parallelism`, `Peak memory usage`, `Customer output volume` and `Logging output was limited`. They report values, not moments (`references/triage/properties.md`).
- **Classify the workload** as "Classify it" in `references/workload/existing.md` says, and list its containers, or pods on Kubernetes, from its deployment. The driver is the hegel driver, or a test composer workload's driver commands.
- **Sample a moment deep in a timeline.** Pick a moment of the run at a vtime well past the workload's start, such as a sampled example of an action's exploration assertion. Execute in the run itself while it's ready, or in another ready run. If none is ready, skip the sample, and judge from the properties and counts alone: a debugging session costs more than a short run. In the guest, without `--container`, run `top` over 30 s of vtime, with `--events` to also capture what every container logs meanwhile:

  ```bash
  mkdir -p /tmp/triage
  snouty runs exec "$RUN_ID" --events --timeout 5m "$INPUT_HASH" "$VTIME" \
    'top -b -c -w 200 -d 30 -n 2' > /tmp/triage/sample.log
  ```

  The second `top` snapshot shows each process's share of CPU over the 30 s.

## Known issues

Check each. Report an issue only with evidence from the run.

- **Busy containers.** `Virtual time per wall time` times the number of containers is below 1, the rule of thumb in `snouty docs show /docs/best_practices/optimizing/`: one simulated machine runs every container, so the ratio falls as containers are added, or a process in the sample uses CPU out of proportion to the work it does. Antithesis fast-forwards only through time when every process is idle, so CPU spent on nothing slows every timeline. Common causes:
  - A Compose `healthcheck:`. It's a timer that lasts the whole run, and each probe adds log lines. Remove every one, and keep the startup order it gave another way: the driver waits for the service ("Starting up" in `references/workload/driver.md`); a system service that needs another first runs a command that waits in a loop until the dependency serves it, then `exec`s its program; one that needs a oneshot setup service's files uses `depends_on` with `condition: service_completed_successfully`.
  - A loop that polls or spins while idle: a sidecar's `while true; do ...; sleep 0.1; done`, a SUT worker that busy-waits, a rule that polls. Make it block, or sleep for seconds.
  - Background work configured to run constantly, or a client that retries with no backoff.
  - Code that reads the clock in a tight loop: `RDTSC` and `RDRAND` are expensive in Antithesis.
- **Excessive logs.** `Logging output was limited` fails, or `total_output_rate` in `Customer output volume` approaches its limit of 200 MB per test hour. Count each container's log lines with `snouty runs search <run_id> --count 'matches({container: "<name>"}).filter(ev => ev.output_text)'`, then compare their lengths in the sample: the limit counts bytes, not lines. Lower that logger's level in the system's configuration, or adopt the retroactive-logging pattern (`references/patterns/MODULE.md`).
- **Memory pressure.** `Peak memory usage` fails or nears its 95% limit, or `Test ran with full parallelism` fails. The machine has 10 GB, shared by every container. Cap each runtime's heap and caches, such as the JVM's `-Xmx`, and shrink the data the workload writes.
- **Shallow timelines.** The run's deepest moment is little past the workload's start. Find it with `snouty runs search <run_id> -n 5 'filter(ev => ev.moment.vtime > <T>)'`, raising `T` until nothing matches. Antithesis stops a timeline soon after its test commands finish, so the usual cause is a test template with no driver command still running. Add a `serial_driver_` that only sleeps, such as `serial_driver_wait` in "The test template" in `references/workload/harness.md`.
- **A hung driver.** The sample shows the driver making no progress at all: no requests, log lines or assertions, though the system is up. Slow actions that wait for vtime to pass are fine. Execute commands in the driver container at the moment to see where it's stuck, such as a deadlock or a request with no timeout, and fix that.
- **A system that's mostly down.** Most of the sample's requests fail, or the system's success assertions have far more counterexamples than examples. Production-scale timeouts, such as heartbeats, elections, sessions or reconnect backoff measured in minutes, keep the system recovering from one fault until the next. Scale them down to the faults' timescale, as `snouty docs show /docs/best_practices/optimizing/` says under `Configure for testing`.

## Report

List each issue found, the evidence for it, and the fix, most wasteful first, then the checks that passed. If the task includes fixing them, change the workload, and check the next run the same way (`references/workload/run-loop.md`).

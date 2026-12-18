# Check a run's health

This mode checks how the workload spends a run's compute: CPU, log volume, memory, timeline depth, faults and progress. A workload with one of these issues can pass every property and still find few bugs. Failing properties belong to the other modes, and setup problems, such as instrumentation or a slow setup, to `references/workload/run-loop.md`.

## Gather the evidence

- **Read the efficiency properties** with `snouty runs properties <run_id> --detail --name <name>`, for each of `Virtual time per wall time`, `Test ran with full parallelism`, `Peak memory usage`, `Customer output volume` and `Logging output was limited`. They report values, not moments (`references/triage/properties.md`).
- **Classify the workload** as "Classify it" in `references/workload/existing.md` says, and list its containers, or pods on Kubernetes, from its deployment. The driver is the hegel driver, or a test composer workload's driver commands.
- **Sample a few deep moments,** such as 3 to 5 moments from different timelines, at vtimes well past the workload's start, taken from sampled examples of the workload's assertions. Execute in the run itself while it's ready, or in another ready run. If none is ready, start and use a debugging session. At each moment, in the guest, without `--container`, read every process's CPU time and every thread's wait state:

  ```bash
  mkdir -p /tmp/triage
  snouty runs exec "$RUN_ID" --timeout 5m "$INPUT_HASH" "$VTIME" \
    'ps -eo pid,etimes,time,args --sort=-time | head -30; ps -eLo pid,tid,stat,wchan:32,comm' \
    > "/tmp/triage/sample_$VTIME.txt"
  ```

  `time` is the CPU a process used since it started, and `etimes` its age, so their ratio is its average CPU share over the timeline, which an idle stretch at the moment can't hide. `wchan` shows where each thread sleeps. To see a process's stacks, attach `gdb` where its image has it, as `gdb -p <pid> -batch -ex 'thread apply all bt'`, or use the dump its runtime prints on a signal, such as `kill -QUIT` for Go or `kill -3` for the JVM. The command runs on a branch of its own, so breaking or ending the process is fine.

## Known issues

Check each. Report an issue only with evidence from the run.

- **Busy containers.** `Virtual time per wall time` times the number of containers is below 1, the rule of thumb in `snouty docs show /docs/best_practices/optimizing/`: one simulated machine runs every container, so the ratio falls as containers are added, or a process in the samples uses CPU out of proportion to the work it does. Antithesis fast-forwards only through time when every process is idle, so CPU spent on nothing slows every timeline. Common causes:
  - A Compose `healthcheck:`. Remove it, and keep the startup order it gave as "Every service" in `references/workload/orchestration/compose.md` says.
  - A Kubernetes probe that runs every few seconds. Report its cost, but keep it as production defines it, since the system may depend on it ("The config directory" in `references/workload/orchestration/kubernetes.md`).
  - A loop that polls or spins while idle: a sidecar's `while true; do ...; sleep 0.1; done`, a SUT worker that busy-waits, a rule that polls. Make it block, or sleep for seconds.
  - Background work configured to run constantly, or a client that retries with no backoff.
  - Code that reads the clock in a tight loop: `RDTSC` and `RDRAND` are expensive in Antithesis.
- **Excessive logs.** `Logging output was limited` fails, or `total_output_rate` in `Customer output volume` approaches its limit of 200 MB per test hour. Count each container's log lines with `snouty runs search <run_id> --count 'matches({container: "<name>"}).filter(ev => ev.output_text)'`, then compare their lengths in a sample of each from `snouty runs search`: the limit counts bytes, not lines. Lower that logger's level in the system's configuration, or adopt the retroactive-logging pattern (`references/patterns/MODULE.md`).
- **Memory pressure.** `Peak memory usage` fails or nears its 95% limit, or `Test ran with full parallelism` fails. The machine has 10 GB, shared by every container. Cap each runtime's heap and caches, such as the JVM's `-Xmx`, and shrink the data the workload writes.
- **Shallow timelines.** The run's deepest moment is little past the workload's start. Binary search for the largest `T` at which `snouty runs search <run_id> --count 'filter(ev => ev.moment.vtime > <T>)'` is non-zero. Antithesis stops a timeline soon after its test commands finish, so a common cause is a test template with no driver commands. Add a `serial_driver_` that only sleeps, such as `serial_driver_wait` in "The test template" in `references/workload/harness.md`.
- **Faults stop.** Faults end partway through the timelines, so their deep parts test a system with no faults. Take the deepest vtime `T` from "Shallow timelines", and compare the fault events in each half: `snouty runs search <run_id> --count 'filter(ev => ev.fault && ev.moment.vtime > <T/2>)'`, and the same with `<=`. Fewer timelines reach the second half, so expect it to count somewhat fewer, but not a small fraction of the first. Confirm in a deep timeline's log (`snouty runs logs`) that its last fault comes long before its end. The usual cause is fault pauses that overlap, such as quiescent checks sampled so often, or pausing for so long, that each starts before the last one's pause ends, and overlapping pauses merge ("Pausing faults" in `references/antithesis/faults.md`). Sample them less often, or shorten the pause, so faults run between pauses.
- **A hung driver.** The driver makes no progress, though the system is up: the end of a deep timeline's log (`snouty runs logs`) has no driver requests, log lines or assertions for a long stretch, and the samples show its threads all waiting. Dump its stacks at the moment to see where it's stuck, such as a deadlock or a request with no timeout, and fix that.
- **A system that's mostly down.** Most of the driver's requests fail in the logs, or the system's success assertions have far more counterexamples than examples. Production-scale timeouts, such as heartbeats, elections, sessions or reconnect backoff measured in minutes, keep the system recovering from one fault until the next. Scale them down to the faults' timescale, as `snouty docs show /docs/best_practices/optimizing/` says under `Configure for testing`.

## Report

List each issue found, the evidence for it, and the fix, most wasteful first, then the checks that passed. If the task includes fixing them, change the workload, and check the next run the same way (`references/workload/run-loop.md`).

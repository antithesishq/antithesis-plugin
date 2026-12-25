# Build a workload

Input: a system to test in Antithesis, and optionally the behaviors to focus on.

If the system already has a workload, follow `references/workload/existing.md` instead of "Steps". To explain a workload to the user, follow `references/workload/explain.md`.

## Compute budget

Runs launched while working on the workload spend the task's compute budget, from the user or the default in `SKILL.md`.

## What a workload is

- **The driver.** One program written with [hegel](https://hegel.dev), run from hegel's main entry point for its language. It picks actions at random, sends them to the system, and records each outcome in a model of what the system should contain. Every random choice comes from hegel, so Antithesis controls it.
- **Exploration assertions,** in the driver and in the system's own code, which show Antithesis the states worth reaching. Put an assertion on a node's internal state in that node's code, where you can change it, so it fires at the moment the state occurs.
- **Patterns,** only for systems that need them: running the system's stateful client library in faulted client containers, forwarding the system's logs to the driver, or filtering verbose logs out of the run until they are needed. `references/patterns/MODULE.md` says when each applies.

The driver program is the main process of its own fault-excluded container. It waits for the system, reports setup complete, then waits for `/workload-active`, which the container's `first_` test command creates when timeline setup starts. The `first_` command waits in turn for the driver's timeline setup, if any, so faults start only after it. A `serial_driver_` command that only sleeps keeps each timeline going. Every decision is made in the driver.

The SUT and the driver are built with Antithesis coverage instrumentation, wherever their language allows.

## Steps

- **Pick the orchestration.** Use Docker Compose, even when the project deploys on Kubernetes: it's Antithesis's main path, and it makes the workload simpler and faster. Most workloads explore the system's own state space, which Compose runs as well. Use Kubernetes only when the user asks for it, or when the behavior to test depends on Kubernetes: the system's own operator, a client of the Kubernetes API, or how the system handles a Kubernetes action, such as an online upgrade or an A/B deployment. A dependency that only runs under an operator, such as PostgreSQL under CloudNativePG, becomes a plain container in Compose. If in doubt, ask the user before you start. Read only the chosen page: `references/workload/orchestration/compose.md` or `references/workload/orchestration/kubernetes.md`, which other pages call `references/workload/orchestration/<orchestration>.md`.
- **Map what the workload must reach.** Follow `references/workload/surface.md`.
- **Design for the search:** Follow `references/workload/exploration.md`.
- **Pick the patterns.** Read `references/patterns/MODULE.md`, and adopt only the patterns whose conditions hold for this system. By default, adopt none.
- **Pick the driver's language.** Follow "Pick the driver's language" in `references/workload/languages.md`.
- **Pick the model.** For every in-scope item, decide what the driver must record so an assertion can judge each response.
- **Lay out the workload,** its README and its scripts. Follow `references/workload/layout.md`.
- **Instrument the software.** Follow "Instrument the software" in `references/workload/languages.md`. Add exploration assertions to its code, following "Exploration assertions" in `references/properties/assertions.md`. They are the default way to see a node's internal state.
- **Write the driver,** including its startup: run setup, with the waits for the system, admin setup and setup complete, then timeline setup. Follow `references/workload/driver.md`.
- **Wire up the harness:** the orchestration's practices for every service, the `driver` container with its `first_` and `serial_driver_` test commands, any shared volumes, the fault flags, a container for each external dependency, and debug tools in every image. Follow `references/workload/harness.md`.
- **Build and validate.** Build the images, run the instrumentation checks, then follow "Build and validate" in `references/workload/orchestration/<orchestration>.md`. Commit every file the images build from, and check `git status --ignored`, since ignore rules can drop harness files.
- **Iterate locally** on coverage and the exploration assertions (`references/properties/assertions.md`). Follow `references/workload/local-loop.md`.
- **Iterate on Antithesis runs** until a 24-compute-hour run passes its checks. Follow `references/workload/run-loop.md`.
- **Update the README and scripts, and report to the user,** including the orchestration, the driver's language, which patterns you adopted and why, what each external dependency became (real service, emulator or mock) and why, the dimensions the driver draws and the ones the deployment fixes, and any step you skipped or changed, and why. If the project doesn't run Antithesis in CI yet, suggest it as the next step, with `references/ci/MODULE.md`.

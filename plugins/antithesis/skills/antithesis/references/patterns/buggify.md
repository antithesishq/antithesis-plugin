# Buggify

Antithesis faults the network, the nodes and the clock (`references/antithesis/faults.md`). It never makes a dependency answer 500, a read come back torn, or a node crash between two steps of a commit at the step you care about. Buggify points do. A buggify point is a line in the SUT's code, or in a mock of a dependency, that makes a rare failure happen on purpose, as FoundationDB's `BUGGIFY` and the [precept](https://github.com/orbitinghail/precept) crate's fault points do.

## The fault point library

Use one the SUT's language already has, such as precept for Rust, or write a small module. Every point must have these properties:

- **Compiled in only for testing.** Put the points behind a build option: a Cargo feature, a Go build tag, a C preprocessor macro. The production build has no points at all. At runtime, also require `ANTITHESIS_OUTPUT_DIR` or an explicit variable such as `BUGGIFY=1`, so a test build that escapes still never faults.
- **A globally unique name,** such as `wal.before-fsync`, used to configure it, and in its log line and assertion.
- **Enabled and disabled at runtime,** per point, from an environment variable or a config file the harness sets, such as `BUGGIFY_DISABLE=wal.before-fsync`.
- **Fires on a schedule or by chance:** on the Nth evaluation, or on each evaluation with probability p. Draw the chance from the Antithesis SDK's random functions at the point (`snouty docs show /docs/reference/sdk/generate_randomness/`), never from a PRNG seeded once, so Antithesis learns which firings matter. Outside Antithesis the SDK falls back to ordinary randomness.
- **Marks each firing** with `assert_reachable("buggify: <name> fires", ...)` from the SDK ("Assertions in the SUT's code" in `references/properties/assertions.md`), so the run shows which points fired, and Antithesis explores from them. A point that never fires fails it.

Keep each point to one line at the call site, such as `if buggify!("wal.before-fsync") { crash() }`. The points change the user's code, so tell the user, and keep them in a change of their own.

## Where to put points

Only fault what the system claims to survive. A point that fakes a failure the system doesn't promise to handle, such as corrupt data with no checksum to catch it, reports a bug that isn't one.

- **Errors from a dependency or the OS,** at the call that receives them, or in a mock (`references/workload/harness.md`): a 500 or throttling response, a timeout, `EIO`, `ENOSPC`, a short write.
- **Corrupt or partial reads** from disk or the network, where the system checks for them: truncate the data, or flip a bit.
- **Crashes,** between any two filesystem operations, and at every step of a protocol that should be crash-safe, such as a transaction commit or a log compaction.

## Crashing

A crash point SIGKILLs its own process: `kill(getpid(), SIGKILL)`. Never panic, abort or exit nonzero: `No unexpected crashes` and `No unexpected container exits` count those as bugs, but allow exit code 137 (SIGKILL). Give the container `init: true`. The kernel ignores a SIGKILL that a process sends to PID 1 of its own container, and the init passes the server's 137 on as the container's exit code. A process crash keeps writes the kernel buffered but hadn't synced. Antithesis's node termination fault covers losing them.

## The driver and the harness

- **Build the SUT with the buggify option** in the harness (`references/workload/harness.md`), and set the variables that enable it.
- **Set rates so the system still makes progress.** A crash point that fires on 1 evaluation in 1,000 on a hot path crashes the node in a loop. The driver's checks need no change: a buggified error reaches clients as a failed or unknown outcome, which the model already allows.
- **Quiescent checks** (`references/workload/driver.md`) pause Antithesis's faults, not buggify points. If they fail because points keep firing, lower the rates.

## Checking it

- **Locally,** the production build contains no point names (`strings <binary> | grep wal.before-fsync` finds nothing). With buggify on, every point fires, and the system recovers from each.
- **In a short run,** every `buggify: <name> fires` assertion passes, `No unexpected container exits` passes, and the workload's properties hold.

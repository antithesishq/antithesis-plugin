# Write the driver

The driver is a hegel concurrent state machine, run as one test case from hegel's main entry point. Each rule is one action: it draws its inputs, sends a request, and records the outcome in the model. Hegel runs the rules on several workers, in rounds. The next round starts only when every worker is done, so one slow rule stalls them all.

This page describes the driver in hegel's terms, which every language shares. The page for the driver's language, `references/workload/languages/<language>.md`, gives the dependencies, the Antithesis SDK's calls, how that language spells each term here, and where hegel documents it.

## Starting up

`main` does this, in order:

- **Initialize the Antithesis SDK,** if the language's SDK has an init call.
- **Wait until every node is up:** it answers requests, even if only to say the cluster isn't formed yet. An open port isn't enough.
- **Run admin setup, if any:** creating the cluster, a schema, users, buckets or topics, when that's easier here than in the system's containers. Retry each until it succeeds, and treat "already exists" as success, since a retried request may have taken effect.
- **Wait until the system serves the workload's requests:** a read answers, the cluster has a leader, all members joined.
- **Report setup complete** with the SDK's lifecycle call. Antithesis takes the first setup complete from any process, so remove any other reporter, such as one in the system's containers.
- **Wait for `/workload-active`,** polling every 100 ms; this wait is outside the state machine, so a sleep loop is fine. The driver container's `first_` command creates it when timeline setup starts (`references/workload/harness.md`).
- **Run timeline setup, if any:** draw the choices that hold for the timeline from hegel, such as each client's zone (`references/workload/exploration.md`), apply them, and log each.
- **Create `/timeline-ready`.** The `first_` command sees it within 100 ms and exits, and faults start.
- **Mark the start** with a `assert_reachable` assertion, "the workload starts".
- **Run the state machine** forever.

A pattern you adopted (`references/patterns/MODULE.md`) may add to these steps.

The two waits and the admin setup between them retry rather than sleep a fixed time, and print what they're waiting for, or why a request failed, whenever that changes, so a setup timeout shows where it stopped without flooding the log. They have no deadline of their own: `--setup-timeout` bounds them in Antithesis, and `snouty validate --timeout` locally. They count toward setup time.

The steps up to setup complete are run setup, and the rest are timeline setup (`references/antithesis/explainer.md`). Nothing before the wait for `/workload-active` draws from hegel: every timeline branches from a snapshot taken during that wait, so a draw before it would be the same in every timeline.

Timeline setup runs without faults, once per timeline, so keep it short, and keep what faults should hit, such as a client's first requests, for the state machine. Drawing a choice there holds it from the start of the timeline. A rule can redraw it later, under faults.

### Shared volumes for out-of-band facts

When the driver can't tell over the network that a node is ready, or needs something a node generates (credentials, certificates, a node ID, a "migration done" marker), share a named volume between that node's container and the driver, and have the node write a file there (wiring in `references/workload/harness.md`). Never use it to observe what the workload tests: a volume isn't subject to network faults. A marker survives container restarts, so it can be stale after one; check a node's recovery over the network, never by its marker.

A shared volume can also help set up the system: a oneshot service that every other service depends on can write configuration files and credentials to it, instead of baking them into each Dockerfile.

## Example: a replicated key-value store

Take a replicated key-value store with no client library. It serves `PUT /k/<key>` and `GET /k/<key>` on any node, and promises linearizable reads. Its driver has two rules, a put and a get, each aimed at a drawn node and one of a few keys, so requests to the same key overlap often.

The model is a `KeyHistory` per key: every write sent to it, with when it was sent and, if the system acknowledged it, when.

- **Every put writes a unique value**, drawn from a counter, `next_value`, so every read is attributable to exactly one write.
- **A put records its write as sent before sending it,** then records the acknowledgement. A put that fails or times out stays unacknowledged: it may still land.
- **A get records when it started and ended,** and judges what it read against the writes that overlapped it ("Responses, against the model" in `references/properties/checks.md`). A failed get tells you nothing.
- **Locks are held only to update or read a key's history,** never during a request, so requests to the same key overlap.
- **The history is pruned** after each put, so checks stay cheap in a long run:

  ```text
  overwritten_before(w, t) = w was acknowledged, and some write sent after w's acknowledgement was itself acknowledged before t
  prune:
    drop each acknowledged write overwritten before now - 2 * TIMEOUT
      (no read still in flight started earlier)
    drop each unacknowledged write sent more than AMBIGUITY_WINDOW ago
  ```

  `TIMEOUT` is short, about 1 s, so a request to an unreachable node costs a moment, not a stalled round. `AMBIGUITY_WINDOW`, about 60 s, is how long a write with an unknown outcome stays possible: systems apply such writes soon or never, and keeping them forever would let the check accept almost anything.

Exploration assertions on the rules mark what's worth reaching, such as a read that finds a written key, and a read that overlaps a write to the same key.

## Rules

- **Run forever.** Set the state machine's step count to the largest value the language takes. The default stops after 50 rounds, and the driver exits. Don't use hegel's repeat.
- **Use Antithesis SDK assertions, never panics.** Put the values you'd need to debug in the details.
- **Generate only.** Set hegel's `phases` setting to the generate phase alone.
- **Let requests contend.** Don't serialize requests per key to keep the model simple. Record when each request was sent and when its outcome arrived, so an assertion can allow every outcome consistent with what overlapped it. If the system orders operations itself (log positions, sequence numbers), record that order too.
- **Record unknown outcomes as unknown.** A request that timed out or lost its connection may or may not have taken effect, now or later.
- **Keep memory bounded.** Keep only what the checks need, and prune it as `KeyHistory` does, so long runs don't grow without limit.

## Keep rules fast

- Use short timeouts. Give operations that are slow by design their own.
- Don't sleep or poll in a rule. Record what you expect, and check it in a later rule. The one exception is a quiescent check, which waits for recovery on purpose.
- Keep long-lived interactions (streams, sessions, transactions) in the driver's state, across rules.
- Run blocking operations (watches, long-polls, blocking pops) on a background thread. Record the result in the driver's state, and check it in a later rule. Bounded retries that mirror a real client's are fine inside a rule.

**Weight actions toward what's hard to reach,** so options and rare interactions happen many times across timelines.

**Use sampled invariants for expensive invariants and quiescent checks ("Quiescent checks").** An invariant runs between rounds, while no rules run, and the next round waits for it. An always-run invariant runs after every round, a sampled one after about 1% of rounds.

## Guiding exploration

Add exploration assertions to the driver, following "Exploration assertions" in `references/properties/assertions.md`. Draw the dimensions of the environment that `references/workload/exploration.md` picked in timeline setup or in rules.

## Choosing how often things happen

- **Groups control overlap, not frequency.** Each round hegel picks one group, and every worker runs only its rules. Use separate groups only for rules that must never overlap. Groups can't be weighted.
- **Each stretch of a timeline runs a random subset of the rules.** hegel's swarm testing disables a random subset of each worker's rules, keeping at least one rule per group, and occasionally redraws that subset, the concurrency level and the value distribution between rounds. A rule can go unused for many rounds, then be one of a few enabled rules and run far more often than its weight suggests. This is how swarm testing finds bugs that need an action to be absent.
- **Weights are a hint** for the mix among a worker's enabled rules, not a guarantee.
- **Explicit draws set exact probabilities per call.** Draw a weighted boolean when a rate matters.
- **The driver's state sets timing.** When an action must wait for something, or must not repeat too soon, record what it needs in the driver's state, such as a counter or the time it last ran, and check that before it acts.
- **Pace disruptive actions by time, not weight.** An action that disrupts the system, such as a leader stepdown, a membership change or a forced snapshot, can run every round in a timeline where it's the only enabled rule. Give it a cooldown in the driver's state, and skip it until enough time has passed since it last ran.

Put a rare action in the main group behind a rare draw. A group of its own would get as many rounds as any other.

## Quiescent checks

A quiescent check is a sampled invariant with hegel's pause-faults flag. Hegel pauses faults just before each run of the invariant and resumes them just after, even when it fails, so the workload goes on and one timeline can run many quiescent checks. The invariant:

- Waits, up to a deadline, until every node serves requests again. The "Wait until every node is up" step can share this per-node check.
- Logs that its assertions start, then makes the assertions in "After faults stop" in `references/properties/checks.md`.

Background threads keep running during it, such as blocking operations a rule started. Decide from what it asserts whether they may keep acting, or whether the check must wait for them first.

Leave the system as the check found it, so the workload can go on. If a check must change or damage the system, such as shutting nodes down to compare their data files, make its other assertions on every run, and do that part only when a rare weighted boolean draw passes, so timelines still reach deep states. After it, log that it's ending the timeline, then exit the driver with status 0. Once the driver exits, the timeline goes idle, and Antithesis stops spending fuzzing effort on it, which ends it in effect. For the local loop, give the driver two environment variables: one that skips that part, and one that makes its draw always pass.

For the rest of hegel's API, follow the links on the language page. <https://hegel.dev/> explains how hegel works.

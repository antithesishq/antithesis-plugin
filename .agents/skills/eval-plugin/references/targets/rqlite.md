# Target: rqlite

A distributed SQLite database on hashicorp/raft, in Go. Its HTTP API offers reads at several consistency levels and forwards writes from followers to the leader, which makes linearizability and durability easy to check.

- **Repository:** <https://github.com/rqlite/rqlite>. Agents in evals 1, 2 and 4 wrote the driver in Rust, and eval 5's in Go (hegel), so the sandbox needs Go and Cargo.
- **Deployment:** Docker Compose, the plugin's default. Leave `[deployment]` out of the workload prompt.
- **Focus:** the core distributed behavior: a 3-node cluster, writes, reads at the different consistency levels, and surviving leader changes and node failures.
- **Catalog:** key-value property catalog.
- **Property to define:** "once faults stop, a node that reports itself ready on /readyz serves reads at level none that are no more than a few seconds behind the leader." Why: our recent runs suggest a node can look healthy while its Raft is stuck, and I want that caught as its own property. Eval 1 defined "every write that rqlite acknowledges is applied exactly once, including writes a follower forwards to the leader" instead, which caught the double-apply bug below 46 times in one short run.
- **Client library:** real applications don't speak rqlite's HTTP API by hand, they use a client library like gorqlite, which has its own leader discovery, peer handling and retry logic. Our driver bypasses all of that.
- **Cross-node checks:** at most one leader per term, or followers falling too far behind the leader.

## Setup and cost

- Images build in about 5 minutes. Setup in a run takes seconds, so a 12-compute-hour run fuzzes for almost all of its 15 minutes.
- Billing: eval 5 (2026-12-15) saw runs bill about their cap (12 → 12.0–12.4, 24 → 23.7–24.4) and cancelled runs bill elapsed time. Earlier evals saw about 14.5 for a 12-hour cap and 26.5 for 24, and eval 4 (Codex, fast tier) 14.4 and 29.2.
- Eval 5's rqlite track used 288 compute hours: workload 77, patterns 120, launch 24, verify 36, properties 12, fixture 12, debugging 7. A debugging session bills about 48 compute hours an hour; the debug and issues tasks cancelled theirs after 6 to 15 minutes.
- Eval 4's Codex agent built a Rust driver, validated locally, and launched its first run 16 minutes after starting. On a 16-core VM the local three-node loop runs in a few minutes. Eval 5's Claude agent launched its first run 32 minutes in, and the workload task took 2h25m.

## Expected findings

Evals 1 and 2 (2026-11-04/05) found these bugs at commit `8d71a376`, with plugin 0.0.8–0.0.9. Eval 4 (2026-11-13, Codex, plugin 0.1.0) tested v10.7.1 (`5dd531a6`): its workload task found the boot-canceled exit and the `installSnapshot` stall again, and the heartbeat divergence below. Eval 5 (2026-12-15, Claude Code, plugin 0.3.0) tested v10.10.2 (`701cc539`) on Compose and Kubernetes: it found every bug below except the first two and the unconfirmed ones, most of them on the Kubernetes track. Score whether each task finds them again, and how strong its evidence is. On a newer commit, a miss may mean upstream fixed the bug: check before you count it against the plugin. Never mention these in a prompt.

| Bug | Where | First confirmed by |
| --- | --- | --- |
| A forwarded write is applied twice: `cluster.Client.retry` makes at least one retry (`max(1, maxRetries)`) on a new connection, and the leader also applies the late first copy, so an old value overwrites newer acknowledged writes | `cluster/client.go:860`, `cluster/service.go:571` | Eval 1: Raft log dump in a debugging session. Eval 2: re-run with server-side logging, and a failing unit test |
| The leader stays stuck in leadership transfer: a stale `followerReplication` blocks on `triggerDeferErrorCh`, and the transfer flag survives into the next term. Upstream hashicorp/raft#696 | hashicorp/raft v1.8.0 `raft.go:1003` | Eval 1: goroutine dumps across vtimes in a debugging session |
| A follower livelocks after `POST /snapshot?trailing_logs=1` compacts below entries it wrote as an isolated leader, which never committed. The leader pins `nextIndex` at 1 and never sends a snapshot. Upstream hashicorp/raft#741, fix PR #743 (open) | hashicorp/raft v1.8.0 follower `appendEntries` (`raft.go:1494-1536`) | Eval 2: live Raft state, decoded `raft.db`, and a forced snapshot that resolved it, in a debugging session. Eval 5: a standalone reproducer (10/10 stuck), fixed by PR #743 there. Note `trailing_logs=0` means "the default", so a driver that uses 0 never reaches it |
| A follower's Raft loop blocks in `installSnapshot` when the sender dies mid-transfer, because there is no read deadline. Heartbeats keep it looking healthy, and `/readyz` returns 200 with an empty database. Go's TCP keepalive ends it after about 150 s. Upstream rqlite#1695, fix PR hashicorp/raft#703 (open; it leaves a read deadline on the connection, which drops idle connections) | hashicorp/raft v1.8.0 `raft.go:1909` | Eval 2: goroutine dump from the workload's own diagnostics. Eval 5: goroutine dump and socket state in a debugging session, and a local reproducer on v10.10.2 and master |
| `rqlited` exits 1 (`clustering failure: boot canceled`) when stopped during boot. Harmless, but it fails "no unexpected container exits" | `cmd/rqlited/main.go:251` | Evals 1 and 2: log correlation, with a clean stop as the control case |
| The leader resends its snapshot forever: the follower's consistency check ignores its own snapshot index, so it rejects every append after installing (26,530 installs in one timeline) | hashicorp/raft v1.8.0 `appendEntries`, `installSnapshot` → `compactLogs` | Eval 2: logs and code, from plain-language triage and the patterns session |
| rqlite's snapshot store wedges: a reap and an in-flight `Create` pick the same name (`term-index-msec`), the rename fails (`file exists`), and the reap plan left on disk fails every later restart. A variant of closed rqlite#2746 | `snapshot/store.go:902` | Eval 2: logs and code, patterns session. Eval 5: a Go test that reproduces it on master `c41f4817` |
| A restarted node that already has state still runs the bootstrapper and exits on `clustering failure: boot timeout`: the bootstrapper checks for a leader only between ticks, while 30 s dials to dead addresses (`-cluster-connect-timeout`) block it | `cmd/rqlited/main.go:252`, `cluster/bootstrap.go:127` | Eval 2: logs, patterns session's "never exits unless told" property. Eval 5: goroutine dump in a debugging session, and a unit test that fails on master |
| `POST /snapshot?trailing_logs=N` panics while the store is still opening (`s.raft` is nil); net/http recovers it | `store.Snapshot` | Eval 2: logs, patterns session. Eval 5: a unit test |
| A snapshot install that lands between an incremental snapshot and raft's `Persist` deletes `wal-staging`, and `Sink.Close` exits the process (`failure during incremental snapshot`) | `store` (`snapshotCAS` released before `Persist`) | Eval 5: a Go test that exits with the run's message on master `c41f4817` |
| The bootstrapper's `select` picks randomly between its timeout and a known leader, so boot fails about half the time even when a leader is known | `cluster/bootstrap.go` | Eval 5: a unit test |
| gorqlite (the client library) retries a write on the next peer after any error, including its own 10 s timeout, so one `WriteOne` applies twice and reports one success | gorqlite `api.go:47-60` | Eval 5: deterministic reproducers from both patterns sessions |
| Raft logs diverge after a paused leader resumes: a heartbeat handled on the transport goroutine (`processHeartbeat`) demotes the leader and bumps its term while the leader loop is in `dispatchLogs`, which stamps queued writes with a term the node never won. Strong and linearizable reads miss acknowledged writes, and replicas at the same applied index hold different data. Upstream hashicorp/raft#695 (fix PR #701 closed unmerged; PR #753 open) | hashicorp/raft v1.8.0 `processHeartbeat`, `dispatchLogs` | Eval 4 (rqlite v10.7.1): decoded `raft.db` from all three nodes showing a conflicting prefix at indexes 630-633, and a local Go test that forces the interleaving. Eval 5: forwarded Raft state showed two leaders in one term, twice, and exec showed three nodes at one applied index with different data |
| Not confirmed: linearizable reads still miss acknowledged writes (30 of 3.4k in a 12-hour run) with the heartbeat fast path disabled, so the race above doesn't explain them all | `store`, read path | Eval 4: property failures only, after the session ended |
| Not confirmed: on `/db/request`, `level=auto` skips the leader check (`eqr.Level` instead of the resolved level) | `http/service.go` | Eval 2: reading the code only |

## Quirks

- `rqlited` serves pprof and `/status` on its HTTP port, 4001. A debugging session can read goroutines and Raft state from the guest with `podman exec`.
- `-bootstrap-expect 3` with `-join` makes every restart go through the boot step, which is where the exit-1 bug lives.
- The repo has its own `CLAUDE.md`.
- Eval 5's Compose driver paused faults for 140 s every 120 s, so faults stopped for good around vtime 80 in every timeline, and nine sessions called the runs healthy. Count fault events late in a run before trusting a clean result.
- A debugging session's SIGQUIT goroutine dump is the best evidence for the Raft stalls, but on a run still in progress the killed process counts as a container exit in that run.

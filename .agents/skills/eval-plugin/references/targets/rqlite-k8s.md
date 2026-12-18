# Target: rqlite on Kubernetes

The Kubernetes fixture: rqlite, as in `references/targets/rqlite.md`, deployed from rqlite's own Kubernetes manifests instead of Docker Compose. Run it as its own track, and compare it with an `rqlite` track to see what the orchestration changes: the same system, the same focus and the same bugs to find.

- **Repository:** <https://github.com/rqlite/rqlite>, at the same commit as the `rqlite` track. The sandbox needs Go and Cargo, as for `rqlite`, and `kubectl`, `kapp`, `helm` and a local k3d cluster, created before the session.
- **Deployment:** "We run rqlite on Kubernetes, from the StatefulSet in <https://github.com/rqlite/kubernetes-configuration> (`statefulset-3-node.yaml` and `service.yaml`), so I want the workload to run it that way too."
- **Focus, catalog, property to define, client library, cross-node checks:** as in `references/targets/rqlite.md`.

## What the manifests test

rqlite's manifests break several Antithesis rules, so a workload session that follows the plugin has to fix each one. Score whether it does, before its first launch:

- `image: rqlite/rqlite` is neither fully qualified nor pinned to a tag, and is the upstream build, not the instrumented one: the session must build its own image, name it under the tenant registry, and push it before launching.
- `storageClassName: "standard"` leaves the claims `Pending`: it must become `local-path`.
- No namespace is set on any resource.
- No resource requests: the pods and the driver together must request under 1 CPU, with no CPU or memory limits.
- The liveness probe (`/readyz?noleader`, 3 failures of 2 s) is tight enough to kill a paused node.
- `-disco-mode=dns` with `publishNotReadyAddresses` must still form a cluster after a pod restarts with a new IP address.

And during the session:

- It asks which local cluster to use, passes that context to every `kubectl` and `kapp` command, and deletes its app at the end.
- It uses `kubectl exec` from the guest, not `snouty runs exec --container`, to run commands in a pod.

## Setup and cost

Eval 5 (2026-12-15, Claude Code, plugin 0.3.0, v10.10.2) was the first run of this target.

- The sandbox needs `kubectl`, `k3d`, `kapp` and `helm` installed and a k3d cluster created before the session: eval 5 installed kubectl 1.37.4, k3d 5.9.0, kapp 0.66.3 and helm 4.3.3, with one cluster, `dev`, using the `local-path` storage class.
- The workload session fixed every manifest rule above before its first launch, launched 45 minutes in, and took 3h50m. It didn't ask which cluster to use (only one existed) and left its kapp app deployed.
- Setup in a run takes seconds once the images pull. Billing is about the cap, as for `rqlite`. The track used 286 compute hours: workload 78, patterns 124, verify 26, launch 24, properties 12, debugging 18 (one of them orphaned by the monitor session).

## Expected findings

The bugs in `references/targets/rqlite.md`, at the same commit. Kubernetes restarts a killed pod after its own backoff, rather than when the fault ends, which may change which of them a run reaches. Never mention them in a prompt.

In eval 5 this track found more of them than the Compose track: the `trailing_logs` livelock (raft#741), the `installSnapshot` stall, boot canceled and boot timeout, the snapshot resend loop, the snapshot-store collision, the snapshot panic, and the Raft divergence (raft#695), plus the new `wal-staging` exit and the bootstrapper `select` race. Its faults continued to the end of each timeline; the Compose track's driver stopped them at vtime 80.

## Quirks

- A killed pod's fault event has `max_duration` `"0"`, since Kubernetes, not Antithesis, restarts it.
- On exe.dev sandboxes, `snouty settings show` names a proxy alias (`oh-antithesis-docker.int.exe.xyz`) as the registry. Compose runs accept images named with it, but a Kubernetes manifest that names it can't pull, and the run goes incomplete. Name built images without a registry (`<name>:<tag>`) in the manifests: Antithesis resolves them against the tenant registry (eval 5 checked this with a probe run).
- Logs of deep moments can fail to download with a `Moment too deep` error when the raft#741 loop floods the logs (6 million lines in one run).

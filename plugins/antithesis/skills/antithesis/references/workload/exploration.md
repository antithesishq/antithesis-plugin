# Design for the search

Antithesis searches as a tree ("Test runs" in `references/antithesis/explainer.md`). A bug that needs two independent 1-in-1,000 events costs about a thousand timelines to find the first event, and another thousand to find the second, but only if Antithesis sees the first before the second is decided. If both are decided before either shows, it can still take a million. So mark each step toward a rare state as it happens, not only the final state.

A timeline inherits every choice made before the moment it branched from. Choices split the multiverse into subtrees, one per outcome, and Antithesis automatically spends effort on whichever subtree looks most promising based on behaviors, instrumentation, and coverage.

Design the workload for this search: make each state that matters reachable, and visible when reached. It doesn't need to be likely in every timeline.

## Expressiveness before size

Growing the deployment, with more clients, nodes, or keys, so that more timelines reach a state by chance is brute force: each container adds to the cost of every timeline, and the search would find the state anyway if it were reachable and marked. Before you grow it, look for a choice the driver can make instead.

For example, take a queue whose servers prefer consumers in their own zone. With 3 clients in 3 fixed zones, no two consumers ever compete for a zone-local queue, and adding clients until two share a zone is the brute-force fix. Instead, keep 3 clients and have the driver draw each client's zone: all in one zone, 2 and 1, or all apart are then all reachable in one run, and an exploration assertion on each grouping lets Antithesis branch from it.

## Questions to ask

Ask these after you map the surface (`references/workload/surface.md`), and again when a run leaves a state unreached.

- **Which dimensions of the environment change what the system does?** Zone or region placement, which node each client talks to, roles such as leader or consumer, which keys or channels clients share, configuration. For each, is it fixed by the deployment, or can the driver choose it?
- **Can the driver draw it?** Anything decided in run setup is the same in every timeline. A draw in timeline setup or a rule differs between timelines, and Antithesis can branch from just after it (`references/antithesis/explainer.md`). A dimension becomes drawable through a client-side setting at connect time, or an admin call that changes it in place, which a later rule can make again to redraw it. Don't stop a node to change its flags: with no restart policy ("Design the deployment to reach it" in `references/workload/surface.md`), it stays down. When only the deployment can set it, vary it between runs, and say so.
- **How long does a choice hold?** A choice drawn per request puts the system in that state for one request. A choice held for a stretch, then redrawn by a rule, gives the branches below it time to explore faults and interleavings in that state. Per-request draws give breadth and held ones give depth. hegel's swarm testing holds rule subsets this way ("Choosing how often things happen" in `references/workload/driver.md`).
- **Are the states that matter reachable at non-negligible odds?** Such as two clients consuming the same channel on the same node, a message redelivered through a different client, or concurrent writes to one node where one has an unknown outcome. When one needs several independent draws to coincide, raise its odds, such as with fewer shared keys, or a rule that acts on what another client is using.
- **Is each one marked?** Such states often run no code that other states don't, so coverage can't tell them apart. An `assert_sometimes` on each, in the driver or the SUT, lets Antithesis branch from it, and shows whether a run reached it. Mark each value of a drawn dimension that matters, too.
- **Does the deployment have enough containers?** Ask this last. Add one when a state needs more actors than exist, such as a quorum that survives two failed nodes, or more fault domains: a node sees as many distinct network fault patterns as there are faultable nodes talking to it. A node is a container in Docker Compose or a pod in Kubernetes, and a fault-excluded one, such as the driver, adds none ("Scope" in `references/antithesis/faults.md`, and "Excluding containers" in `references/antithesis/faults.md`). State the reason.

## Record the design

In the README and the report, list the dimensions the driver draws, the ones fixed by the deployment, and why. Log each choice that holds for a stretch when it's made, so triage can see the layout a timeline had. Put a per-request choice in the details of the assertions it affects instead, so logs stay small.

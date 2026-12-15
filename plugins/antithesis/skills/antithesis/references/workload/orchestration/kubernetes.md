# Kubernetes

Antithesis runs the manifests on a single-node K3s cluster with CoreDNS and the `local-path` storage class, and no Ingress controller, ServiceLB, metrics-server or IPv6 (`snouty docs show /docs/setup/kubernetes/`). Read `snouty docs show /docs/best_practices/k8s_best_practices/` before you write the manifests.

A Kubernetes workload also needs `kubectl`, [k3d](https://k3d.io) and [kapp](https://carvel.dev/kapp/), and `helm` to render a Helm chart. The local loop runs `docker` directly, since k3d needs Docker, not Podman. If one is missing, ask the user to install it.

## The config directory

`config/manifests/` holds raw manifests, and nothing else goes in `config/` but the files they need. Render a Helm chart with `helm template <release> <chart> -n <namespace> --include-crds -f <values> --output-dir config/manifests`, and Kustomize with `kubectl kustomize`. Ask the user for the values file their deployment uses; a chart's own `values.yaml` holds defaults, not their setup.

Put every resource in one namespace, set explicitly, with a `Namespace` manifest. Then cut the manifests down to the SUT and what it needs to run, since every pod costs CPU in the run:

- **Drop:** service meshes and their sidecars (Istio, Linkerd), cert-manager (generate a self-signed certificate if the SUT needs TLS), `NetworkPolicy`, autoscalers, `PodDisruptionBudget`, `ResourceQuota`, `LimitRange`, observability sidecars and Prometheus operator resources, `Ingress`, cloud IAM annotations, and anti-affinity or topology spread rules that need more than one node.
- **Replace:** `ExternalSecret` and `SealedSecret` with a plain `Secret` holding test values, a `LoadBalancer` or `NodePort` Service with `ClusterIP`, and any storage class with `local-path`, `ReadWriteOnce`.
- **Ask the user** about an operator or custom resource you don't recognize: what it does, and whether the SUT needs it at runtime. Keep an operator that runs the SUT, rather than rewriting it as plain manifests.

Tell the user what you dropped or changed.

**Resources.** The requests of every pod together must stay under 1 CPU and 10 GiB of memory, or pods stay `Pending`. Divide them between the pods, such as `cpu: 250m` for each of three SUT replicas, and the driver. Set memory limits, and no CPU limits.

**Probes.** Give every SUT pod a readiness probe, with the default period of 10 seconds or longer: each probe costs CPU for the whole run. Keep liveness probes lenient, or drop them: a paused or throttled node fails a tight one, and Kubernetes kills it, a fault Antithesis didn't choose.

**Restarts.** Antithesis can't restart a killed pod: Kubernetes does, with its usual restart policy, so a pod comes back after a crash backoff that grows to 5 minutes. Give the driver's quiescent checks a wait for the nodes that allows for it ("Quiescent checks" in `references/workload/driver.md`).

**Images.** Name every image fully qualified, with its registry and a tag other than `latest`, or a digest: `docker.io/library/postgres:17`. Never set `imagePullPolicy: Always`: the cluster has no internet. Name each image you build as `<registry>/<name>:<tag>`, with the `registry` from `snouty settings show`, and give each build a new tag, such as the commit, which the build script writes into the manifests. `snouty launch` doesn't push them for Kubernetes ("Launch"). An operator's images that no manifest names need `--param antithesis.images=...` (`snouty launch --help`).

## Every service

Follow the best practices page, and the rules on resources, probes, restarts and images in "The config directory". When the system needs services started in order, such as a node that joins a seed node, have the dependent pod's command wait in a loop until its dependency serves, then `exec` the program, and wait only on first boot, such as while the data directory is empty, so a node a fault restarted rejoins as it would in production.

## The driver

Run the driver as a bare `Pod` named `driver`, with `restartPolicy: Never`, so its exit with status 0 ends the timeline, and `--fault-exclusions '^driver$'` matches the pod's name. Reach the SUT through Service DNS names, such as `kv-0.kv` for a StatefulSet's pod behind a headless Service.

Antithesis starts testing at the first of setup complete and `kapp deploy` finishing, and kapp counts a pod as done once it's ready (`snouty docs show /docs/setup/kubernetes/`). So have the driver write a file, such as `/tmp/setup-complete`, right after it reports setup complete, and gate the driver's readiness on it. Otherwise kapp can finish while run setup is still going, and every timeline repeats the rest of it.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: driver
  namespace: kv
spec:
  restartPolicy: Never
  containers:
    - name: driver
      image: <registry>/driver:v1
      env:
        - name: KV_URLS
          value: http://kv-0.kv:8000,http://kv-1.kv:8000
      readinessProbe:
        exec: {command: [test, -e, /tmp/setup-complete]}
      resources:
        requests: {cpu: 100m, memory: 256Mi}
        limits: {memory: 256Mi}
```

A pod's hostname is its name, such as `kv-0`, and faults and logs name pods the same way. Run a pattern's client containers as a StatefulSet behind a headless Service, so each has a stable name, and the driver reaches it as `<pod>.<service>`.

## Shared volumes

Share a volume between pods with one `PersistentVolumeClaim` on `local-path`, `ReadWriteOnce`, mounted by every pod that shares it. `local-path` creates the directory writable by every user.

## Build and validate

Build each image with `docker build --platform linux/amd64` under its full name, since Antithesis runs only x86-64. On another host, such as an ARM Mac, the local cluster needs x86-64 emulation to run them: if their pods fail to start with an exec format error or a platform mismatch, ask the user for an x86-64 machine to run the loop on. Then run `snouty validate <config_dir>`. For Kubernetes it only checks the manifests, without running them: fix every finding it denies. It warns that the driver is a bare Pod: that's by design ("The driver"). Then deploy locally ("Run locally") until setup complete arrives, which is the check `snouty validate` gives a Compose workload. A workload without the coverage overlay, such as one you only launch, has no `sdk.jsonl` to read: in the loop, deploy `config/manifests/` in place of the overlay, and stop once `kapp deploy` reports every resource ready, the signal Antithesis itself falls back to.

## Run locally

Use a k3d cluster of your own, with its own kubeconfig, so the user's current `kubectl` context never changes. Never deploy to a cluster you didn't create without asking the user. Delete the cluster when you're done with it. An export lasts only for the shell it runs in, so start every command that runs `kubectl` or `kapp` with `export KUBECONFIG=$HOME/.config/k3d/kubeconfig-antithesis-<workload>.yaml`, as its own first line, or kapp and kubectl act on the user's own cluster. Use that path, not `$(k3d kubeconfig write ...)`: if the file is missing, they fail instead of falling back to the user's kubeconfig. Pass `-n <namespace>` to every `kubectl`, since the context's namespace doesn't survive a rewrite of the file.

Write the coverage build as a Kustomize overlay outside `config/`, such as `coverage/kustomization.yaml`, that lists each file in `config/manifests/` as a resource, swaps in each system service's coverage image, mounts a `coverage` claim at `/coverage` in every pod, with one directory per pod, such as `/coverage/$(POD_NAME)` from the downward API, created before the process starts, and sets the local-loop variables on the driver ("Run the workload" in `references/workload/local-loop.md`). Write the driver's SDK output to the claim, `ANTITHESIS_SDK_LOCAL_OUTPUT=/coverage/driver/sdk.jsonl`, so it survives the driver's exit.

Name the cluster `antithesis-<workload>`. Before the first run, check `k3d cluster list`: if a cluster of that name already exists, ask the user before you reuse or delete it. Rebuild each image you changed, under a new tag, before every run. Each run starts on a new cluster, so nothing carries over from the last one, such as its coverage or an operator's finalizers. kapp keeps its app record in `-n default`, since the workload's namespace exists only once kapp creates it. If setup complete never arrives, the chain stops and leaves the cluster up to debug. Run this as one command:

```bash
export KUBECONFIG=$HOME/.config/k3d/kubeconfig-antithesis-<workload>.yaml
k3d cluster delete antithesis-<workload>; k3d cluster create antithesis-<workload> --no-lb --kubeconfig-update-default=false \
  --k3s-arg '--disable=traefik,servicelb,metrics-server@server:0' &&
k3d kubeconfig write antithesis-<workload> --output "$KUBECONFIG" &&
k3d image import -c antithesis-<workload> <every image the overlay names, and every image an operator starts> &&
kubectl kustomize --load-restrictor LoadRestrictionsNone coverage | kapp deploy -n default -a <workload> -f - --yes &&
timeout 600 kubectl -n <namespace> exec driver -- /opt/antithesis/test/v1/main/first_start_workload &&
timeout 600 sh -c 'until kubectl -n <namespace> exec <a pod that mounts the claim> -- grep -qs antithesis_setup /coverage/driver/sdk.jsonl; do sleep 5; done' &&
sleep 300 &&
kubectl -n <namespace> logs driver > <run directory>/driver.log &&
kubectl -n <namespace> delete pod driver &&
kubectl -n <namespace> logs --all-containers --prefix --tail -1 --max-log-requests 50 -l <SUT pod label> > <run directory>/system.log &&
# Stop the system gracefully. Only with an operator: stop it first, so it can't scale the SUT back up.
kubectl -n <namespace> scale deployment <operator> --replicas 0 && kubectl -n <namespace> wait --for=delete pod -l <operator pod label> --timeout 1m &&
kubectl -n <namespace> scale statefulset,deployment --all --replicas 0 &&
kubectl -n <namespace> delete pod -l <SUT pod label> --timeout 2m &&
docker exec k3d-antithesis-<workload>-server-0 sh -c 'cd /var/lib/rancher/k3s/storage/*_<namespace>_coverage && tar -c .' | tar -x -C <run directory>
```

The chain stops the driver first, so its output holds nothing from the system's shutdown, and saves the logs before it deletes the pods. The last line copies the whole claim from the node. Rename each `<service>/sdk.jsonl` in it to `sdk-<service>.jsonl`, as "Check the behavior" in `references/workload/local-loop.md` expects. kapp waits until every resource is ready, and fails on one that never is: `kubectl -n <namespace> get events` and `kubectl -n <namespace> describe pod <pod>` say why.

- **Logs:** `kubectl -n <namespace> logs <pod>`, and `--previous` for the container before its last restart.
- **A command in a pod:** `kubectl -n <namespace> exec <pod> -- <command>`.
- **Exit status:** `kubectl -n <namespace> get pod driver`, which shows `Completed` after an exit with status 0.
- **A clean stop:** `kubectl -n <namespace> delete pod <pod>` returns well before the 30-second grace period ends, and `kubectl -n <namespace> logs` beforehand, with `-f`, shows a clean shutdown.
- **Restart and pause:** `kubectl -n <namespace> delete pod <pod>` restarts it. To pause one, `docker exec k3d-antithesis-<workload>-server-0 kill -STOP <pid>`, then `-CONT`, with the PID from `ps` there.

## Launch

Use the `basic_k8s_test` launcher. `snouty launch` builds and pushes only the config image, so push each image you built first, with `docker push <registry>/<name>:<tag>`. If Docker isn't logged in to that registry yet, and it's `registry.<tenant>.antithesis.com`, set up the credential helper (`snouty docker-credential --help`); for another registry, ask the user for its credentials.

Before launching, check that `--fault-exclusions` matches exactly the pods you mean to exclude. On the local cluster, `kubectl -n <namespace> get pods -o name | sed 's#^pod/##' | grep -E '^driver$'` lists the pod names the regex matches.

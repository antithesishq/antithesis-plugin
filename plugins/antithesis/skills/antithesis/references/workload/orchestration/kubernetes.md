# Kubernetes

Antithesis runs the manifests on a single-node K3s cluster with CoreDNS and the `local-path` storage class, and no Ingress controller, ServiceLB, metrics-server or IPv6 (`snouty docs show /docs/setup/kubernetes/`). Read `snouty docs show /docs/best_practices/k8s_best_practices/` before you write the manifests.

A Kubernetes workload also needs `kubectl`, [kapp](https://carvel.dev/kapp/), a local cluster ("Run locally"), and `helm` to render a Helm chart. If one is missing, ask the user to install it.

## The config directory

`config/manifests/` holds raw manifests, and nothing else goes in `config/` but the files they need. Render a Helm chart with `helm template <release> <chart> -n <namespace> --include-crds -f <values> --output-dir config/manifests`, and Kustomize with `kubectl kustomize`. Ask the user for the values file their deployment uses; a chart's own `values.yaml` holds defaults, not their setup.

Put every resource in one namespace, set explicitly, with a `Namespace` manifest. Then cut the manifests down to the SUT and what it needs to run, since every pod costs CPU in the run:

- **Drop:** service meshes and their sidecars (Istio, Linkerd), cert-manager (generate a self-signed certificate if the SUT needs TLS), `NetworkPolicy`, autoscalers, `PodDisruptionBudget`, `ResourceQuota`, `LimitRange`, observability sidecars and Prometheus operator resources, `Ingress`, cloud IAM annotations, and anti-affinity or topology spread rules that need more than one node.
- **Replace:** `ExternalSecret` and `SealedSecret` with a plain `Secret` holding test values, a `LoadBalancer` or `NodePort` Service with `ClusterIP`, and any storage class with `local-path`, `ReadWriteOnce`.
- **Ask the user** about an operator or custom resource you don't recognize: what it does, and whether the SUT needs it at runtime. Keep an operator that runs the SUT, rather than rewriting it as plain manifests.

Tell the user what you dropped or changed.

**Resources.** The requests of every pod together must stay under 1 CPU and 10 GiB of memory, or pods stay `Pending`. Divide them between the pods, such as `cpu: 250m` for each of three SUT replicas, and the driver. Drop limits: a pod that hits its memory limit is killed, a fault Antithesis didn't choose. Keep a memory limit only where the system sizes itself from it, such as a JVM's heap.

**Probes.** Keep the SUT's probes as production defines them, since the system may depend on them, and give a SUT pod without a readiness probe one. Keep liveness probes lenient, or drop them: a paused or throttled node fails a tight one, and Kubernetes kills it, a fault Antithesis didn't choose.

**Images.** Name every image fully qualified, with its registry and a tag other than `latest`, or a digest: `docker.io/library/postgres:17`. Never set `imagePullPolicy: Always`: the cluster has no internet. Name each image you build as `<registry>/<name>:<tag>`, with the `registry` from `snouty settings show`, and give each build a new tag, such as the commit, which the build script writes into the manifests. `snouty launch` doesn't push them for Kubernetes ("Launch"). An operator's images that no manifest names need `--param antithesis.images=...` (`snouty launch --help`).

## Every service

Follow the best practices page, and the rules on resources, probes and images in "The config directory". When the system needs services started in order, such as a node that joins a seed node, have the dependent pod's command wait in a loop until its dependency serves, then `exec` the program, and wait only on first boot, such as while the data directory is empty, so a node a fault restarted rejoins as it would in production.

## Restarts

Antithesis can't restart a killed pod: Kubernetes does, with its usual restart policy, so a pod comes back after a crash backoff that grows to 5 minutes. Give the driver's quiescent checks a wait for the nodes that allows for it ("Quiescent checks" in `references/workload/driver.md`).

## The driver

Run the driver as a bare `Pod` named `driver`, with `restartPolicy: Never`, so its exit with status 0 ends the timeline, and `--fault-exclusions '^driver$'` matches the pod's name. Reach the SUT through Service DNS names, such as `kv-0.kv` for a StatefulSet's pod behind a headless Service.

Antithesis starts testing at the first of setup complete and `kapp deploy` finishing, and kapp counts a pod as done once it's ready (`snouty docs show /docs/setup/kubernetes/`). So have the driver write a file, such as `/tmp/setup-complete`, right after it reports setup complete, and gate the driver's readiness on it with a `startupProbe`. Otherwise kapp can finish while run setup is still going, and every timeline repeats the rest of it. Once the startup probe passes, the pod is ready, and nothing probes it again.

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
      startupProbe:
        exec: {command: [test, -e, /tmp/setup-complete]}
        periodSeconds: 2
        failureThreshold: 300
      resources:
        requests: {cpu: 100m, memory: 256Mi}
```

A pod's hostname is its name, such as `kv-0`, and faults and logs name pods the same way. Run a pattern's client containers as a StatefulSet behind a headless Service, so each has a stable name, and the driver reaches it as `<pod>.<service>`.

## Shared volumes

Share a volume between pods with one `PersistentVolumeClaim` on `local-path`, `ReadWriteOnce`, mounted by every pod that shares it. `local-path` creates the directory writable by every user.

## Build and validate

- **Write the build file.** Build your images with Docker Compose, from a build-only file outside `config/`, such as `images/docker-compose.yaml`: one service per image, with its `build:` and `image: <registry>/<name>:${TAG}${LOCAL:-}`. Build an image `FROM` another of yours through `additional_contexts: {base: "service:<other>"}` under its `build:`, and `FROM base`, so both come from the same build, for the same platform.
- **Build for the host.** `TAG=<tag> LOCAL=-local docker compose -f images/docker-compose.yaml build`, so a local build never replaces an image a launch pushes ("Launch").
- **Map the local tags.** In every overlay you deploy locally, map each image to `<tag>-local`, with `newTag` in its `images:`, and have the step that writes each build's tag into the manifests write it there too. `images:` rewrites only containers' `image` fields, so patch every other field that names one of your images in the overlay too: a custom resource's, or an operator's env var, such as `RELATED_IMAGE_*`, argument or ConfigMap.
- **Validate.** Run `snouty validate <config_dir>`. For Kubernetes it only checks the manifests, without running them: fix every finding it denies. It warns that the driver is a bare Pod: that's by design ("The driver").
- **Deploy locally** ("Run locally") until setup complete arrives, which is the check `snouty validate` gives a Compose workload. A workload without the coverage overlay, such as one you only launch, has no `sdk.jsonl` to read: in the loop, deploy `config/manifests/` in place of the overlay, through an overlay that only maps the local tags, and remaps the storage class on a cluster other than k3d, and stop once `kapp deploy` reports every resource ready, the signal Antithesis itself falls back to.

## Run locally

Use the local cluster the user already has, such as k3d, kind, minikube or Docker Desktop's. Ask which `kubectl` context it is, and never deploy to another. If they have none, ask them to install one: k3d runs K3s, as Antithesis does. Pass `--context <context>` to every `kubectl`, and `--kubeconfig-context <context>` to every `kapp`, so a change to the user's current context never sends a command elsewhere.

Write the coverage build as a Kustomize overlay outside `config/`, such as `coverage/kustomization.yaml`, that lists each file in `config/manifests/` as a resource, swaps in each system service's coverage image, mounts a `coverage` claim at `/coverage` in every pod, with one directory per pod, such as `/coverage/$(POD_NAME)` from the downward API, created before the process starts, and sets the local-loop variables on the driver ("Run the workload" in `references/workload/local-loop.md`). Write the driver's SDK output to the claim, `ANTITHESIS_SDK_LOCAL_OUTPUT=/coverage/driver/sdk.jsonl`, so it survives the driver's exit. Add a pod named `coverage` that only mounts the claim and sleeps, such as `busybox` running `sleep infinity`, to read the claim through. On a cluster other than k3d, which has no `local-path`, the overlay also sets every claim's `storageClassName` to the cluster's default class, from `kubectl get storageclass`.

Rebuild each image you changed, under a new tag, before every run, and load it into the cluster: `k3d image import`, `kind load docker-image` or `minikube image load`; Docker Desktop's cluster uses Docker's images. Load every image the overlay names, and every image an operator starts. Name the app `antithesis-<workload>`. Before the first run, check `kapp list -n default`: if an app of that name exists and you didn't create it, ask the user before you touch it. Each run deletes the last one's app first, so nothing carries over, such as its coverage. kapp keeps its app record in `-n default`, since the workload's namespace exists only once kapp creates it. If setup complete never arrives, the chain stops and leaves the app up to debug. Run this as one command:

```bash
K() { kubectl --context <context> -n <namespace> "$@"; }
# Only with an operator: start it again, and delete its custom resources while it runs, so it clears their finalizers.
K scale deployment <operator> --replicas 1; K delete <custom resource kind> --all --timeout 2m
kapp delete --kubeconfig-context <context> -n default -a antithesis-<workload> --yes
kubectl kustomize --load-restrictor LoadRestrictionsNone coverage |
  kapp deploy --kubeconfig-context <context> -n default -a antithesis-<workload> -f - --yes &&
timeout 600 kubectl --context <context> -n <namespace> exec driver -- /opt/antithesis/test/v1/main/first_start_workload &&
timeout 600 sh -c 'until kubectl --context <context> -n <namespace> exec coverage -- grep -qs antithesis_setup /coverage/driver/sdk.jsonl; do sleep 5; done' &&
sleep 300 &&
K logs driver > <run directory>/driver.log &&
K delete pod driver &&
K logs --all-containers --prefix --tail -1 --max-log-requests 50 -l <SUT pod label> > <run directory>/system.log &&
# Stop the system gracefully. Only with an operator: stop it first, so it can't scale the SUT back up.
K scale deployment <operator> --replicas 0 && K wait --for=delete pod -l <operator pod label> --timeout 1m &&
K scale statefulset,deployment --all --replicas 0 &&
K delete pod -l <SUT pod label> --timeout 2m &&
K exec coverage -- tar -c -C /coverage . | tar -x -C <run directory>
```

The chain stops the driver first, so its output holds nothing from the system's shutdown, and saves the logs before it deletes the pods. The last line copies the whole claim. Rename each `<service>/sdk.jsonl` in it to `sdk-<service>.jsonl`, as "Check the behavior" in `references/workload/local-loop.md` expects. kapp waits until every resource is ready, and fails on one that never is: `kubectl get events` and `kubectl describe pod <pod>` say why. When you're done, `kapp delete` the app, after the same two operator steps.

With the same `--context` and `-n`:

- **Logs:** `kubectl logs <pod>`, and `--previous` for the container before its last restart.
- **A command in a pod:** `kubectl exec <pod> -- <command>`.
- **Exit status:** `kubectl get pod driver`, which shows `Completed` after an exit with status 0.
- **A clean stop:** `kubectl delete pod <pod>` returns well before the 30-second grace period ends, and `kubectl logs -f` beforehand shows a clean shutdown.
- **Restart and pause:** `kubectl delete pod <pod>` restarts it. To pause one, `kill -STOP` its process on the node, then `-CONT`, such as `docker exec k3d-<cluster>-server-0 kill -STOP <pid>` on k3d, with the PID from `ps` there.

## Launch

Use the `basic_k8s_test` launcher. `snouty launch` builds and pushes only the config image, so first build your images for `linux/amd64`, the only platform Antithesis runs, under the manifests' tags, and push them:

```bash
TAG=<tag> LOCAL= DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose -f images/docker-compose.yaml build &&
  TAG=<tag> LOCAL= docker compose -f images/docker-compose.yaml push
```

`LOCAL=` keeps a `LOCAL` left in the shell or a `.env` file from tagging the launch's images `-local`.

 If Docker isn't logged in to that registry yet, and it's `registry.<tenant>.antithesis.com`, set up the credential helper (`snouty docker-credential --help`); for another registry, ask the user for its credentials.

Before launching, check that `--fault-exclusions` matches exactly the pods you mean to exclude. On the local cluster, `kubectl --context <context> -n <namespace> get pods -o name | sed 's#^pod/##' | grep -E '^driver$'` lists the pod names the regex matches.

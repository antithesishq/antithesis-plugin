# Wire up the harness

`docker-compose.yaml` lives in `config/` (`references/workload/layout.md`).

## Every service

Read `snouty docs show /docs/best_practices/docker_best_practices/`, and follow it for every service in `docker-compose.yaml`, the system's and the driver. Also give every service an explicit `image:`: snouty rejects a service without one.

**Bring up the system in order with healthchecks.** When a system service needs another to be up before it starts, such as a node that joins a seed node, give the one it needs a `healthcheck` that passes only once it can serve its dependents, and the dependent service `depends_on` it with `condition: service_healthy`. A dependency on a oneshot setup service, which exits once its work is done ("Shared volumes for out-of-band facts" in `references/workload/driver.md`), uses `condition: service_completed_successfully`. A healthcheck runs inside its container for the whole run, so make it cheap once it has passed: have it write a marker file the first time it passes, and only test that file after that. Don't use `start_interval`: Docker Compose refuses it on podman, and podman-compose drops it.

A system service that `kv2` needs up first, with a healthcheck that calls the service every 2 seconds until it is ready, then only tests its marker:

```yaml
kv1:
  container_name: kv1
  hostname: kv1
  init: true
  image: kv:latest
  healthcheck:
    test:
      - CMD-SHELL
      - test -f /tmp/healthy || (curl -fsS -o /dev/null http://localhost:8000/ready && touch /tmp/healthy)
    interval: 2s
    start_period: 5m
kv2:
  depends_on:
    kv1: { condition: service_healthy }
```

The driver has no healthcheck, and depends on no system service, only on a oneshot setup service whose files it reads: its own waits ("Starting up" in `references/workload/driver.md`) see when the system is ready. Other services can depend on the driver with `condition: service_started`, so it starts first. That waits only for the container to start, not for the driver to listen, so the driver can still miss a node's first output.

## The driver container

Build the driver into its own image, and add it to `docker-compose.yaml` as a service named `driver`. The driver program is the container's main process (`references/workload/driver.md`). Give it no `restart:` policy: the driver can end its timeline by exiting ("Quiescent checks" in `references/workload/driver.md`).

```yaml
driver:
  container_name: driver
  hostname: driver
  init: true
  platform: linux/amd64
  build:
    context: ..
    dockerfile: driver/Dockerfile
  image: driver:latest
  environment:
    KV_URLS: http://kv1:8000,http://kv2:8000
```

`driver/Dockerfile`, for a driver that compiles to one binary. Its build stage, from `references/workload/languages/<language>.md`, leaves the binary at `/out/driver`. If Antithesis instruments the driver's language, instrument it like any other component ("Instrument the software" in `references/workload/languages.md`), and copy its symbol files from `/symbols` too. When you choose a base image, take it from `references/workload/images.md`. An interpreted driver keeps its runtime in the final image and runs its script as `CMD`; the test template lines stay the same:

```dockerfile
# The driver's build stage, from references/workload/languages/<language>.md

FROM <Runtime image>
COPY --from=build /out/driver /usr/local/bin/
# Only for an instrumented driver:
COPY --from=build /symbols /symbols
COPY driver/first_start_workload driver/serial_driver_wait /opt/antithesis/test/v1/main/
RUN chmod 755 /opt/antithesis/test/v1/main/*
CMD ["/usr/local/bin/driver"]
```

## The test template

The driver image's test template, `/opt/antithesis/test/v1/main/`, holds exactly two test commands, `first_start_workload` and `serial_driver_wait`. No other container has a test template. The directory name `main` is the test name; any name works.

`driver/first_start_workload`:

```sh
#!/bin/sh
touch /workload-active
until [ -e /timeline-ready ]; do sleep 0.1; done
```

Antithesis runs the first command once at the start of every timeline, after setup complete and the root snapshot, in the container that holds it, and starts faults and other test commands only once it exits. So `/workload-active` appears exactly when timeline setup starts, every timeline starts from a snapshot without it, and waiting for the driver's `/timeline-ready` keeps faults off until the driver's timeline setup ends ("Starting up" in `references/workload/driver.md`).

`driver/serial_driver_wait`:

```sh
#!/bin/sh
sleep 30
exit 0
```

This driver keeps the timeline running as long as Antithesis finds it interesting. Without it, most timelines stop after about 20 seconds of fuzzing.

Test commands must be executable, which the Dockerfile's `chmod` ensures. `snouty validate` reports any that aren't.

## Shared volumes

Use a shared volume only when containers need to share files, such as for out-of-band facts ("Shared volumes for out-of-band facts" in `references/workload/driver.md`). Mount one named volume in the node that writes and in the driver:

```yaml
kv1:
  volumes: [shared:/shared]
driver:
  volumes: [shared:/shared]
volumes:
  shared:
```

A new volume takes the ownership of its mount point in the image. If the node runs as a non-root user, create the mount point owned by that user in its Dockerfile, for example `RUN mkdir /shared && chown 999:999 /shared`; otherwise Docker creates it owned by root, and the node can't write there.

## Pick the faults, and exclude the driver

Launch every run of the workload with the `basic_test` launcher, unless the user names another, following `references/launch/MODULE.md`, and these flags:

```bash
--fault-tolerance high_availability
--fault-exclusions '^driver$'
```

`--fault-tolerance` picks the fault profile (`references/antithesis/faults.md`). `high_availability` kills, stops and partitions containers. Use `resilient` only for a system that isn't meant to survive losing a node or a partition, such as a single-node system; it pauses containers and degrades the network, but never kills or partitions them.

`--fault-exclusions` keeps the driver out of faults ("Excluding containers" in `references/antithesis/faults.md`). `^driver$` relies on the driver's `container_name: driver` ("The driver container"); without it, Compose names the container `<project>-driver-1`. On Kubernetes, match the driver's pod name, such as `^driver-0$` for a StatefulSet.

Antithesis reports no list of excluded containers, so check the regex yourself. Before launching, it must print exactly the containers you mean to exclude:

```bash
docker compose -f config/docker-compose.yaml config --format json |
  jq -r '.name as $p | .services | to_entries[] | .value.container_name // "\($p)-\(.key)-1"' |
  grep -E '^driver$'
```

After a run, `snouty runs properties <run_id> --name "Containers joined" --detail` lists its containers. Count the fault events that name each one; an excluded container must count 0:

```bash
snouty runs search <run_id> --count 'filter(ev => ev.fault
  && [ev.fault.affected_nodes, ev.fault.details?.partitions].flat(2).includes("driver"))'
```

## Debug tools

To debug a failure, you run commands at a moment in a container with `snouty runs exec` (`references/debug/MODULE.md`). In the Antithesis environment, exec can only access tools included in the image. So ensure that workload images contain useful debugging tools such as `curl`, `jq`, and the SUT's admin or inspection CLI, such as `fdbcli`, `etcdctl`, or `psql`.

A pattern you adopted (`references/patterns/MODULE.md`) may add services, volumes and environment variables.

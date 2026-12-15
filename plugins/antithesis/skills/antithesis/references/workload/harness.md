# Wire up the harness

`docker-compose.yaml` lives in `config/` (`references/workload/layout.md`).

## Every service

Read `snouty docs show /docs/best_practices/docker_best_practices/`, and follow it for every service in `docker-compose.yaml`, the system's and the driver. Also give every service an explicit `image:`: snouty rejects a service without one. Don't set `platform:`, so local runs build and pull images for the host; the "Build it" step in `references/launch/MODULE.md` builds them for Antithesis.

**Don't add healthchecks,** even though the best practices page suggests them. A healthcheck is a timer that runs for the whole run: it keeps Antithesis from skipping ahead through idle time, and every probe adds log lines.

**Order startup in the dependent service's command,** only when the system needs it, such as a node that joins a seed node. Wrap the command in a loop that waits until the dependency can serve it, then `exec` the program, so the wait ends once startup is done. Wait only on first boot, such as while the data directory is empty, so a node a fault restarted rejoins as it would in production:

```yaml
kv2:
  command:
    - sh
    - -c
    - |
      [ -n "$(ls -A /data)" ] || until curl -fsS -o /dev/null http://kv1:8000/ready; do sleep 1; done
      exec kv-server
```

A service that needs a oneshot setup service's files ("Shared volumes for out-of-band facts" in `references/workload/driver.md`) uses `depends_on` with `condition: service_completed_successfully`, which needs no healthcheck.

## The driver container

Build the driver into its own image, and add it to `docker-compose.yaml` as a service named `driver`. The driver program is the container's main process (`references/workload/driver.md`). Give it no `restart:` policy: the driver can end its timeline by exiting ("Quiescent checks" in `references/workload/driver.md`).

```yaml
driver:
  container_name: driver
  hostname: driver
  init: true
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

## External dependencies

The Antithesis environment has no internet access, so put every external service the system calls ("List the system's whole surface" in `references/workload/surface.md`) in `docker-compose.yaml`. Prefer the real service's container image, then a maintained emulator, then a mock you write. For the catalog and ready-made Compose blocks, run `snouty docs show /docs/reference/dependencies/`.

Give each dependency its own container, and don't fault-exclude it, so Antithesis faults it independently (`references/antithesis/faults.md`): bugs often live in how the system handles a dependency that is slow, failing or restarting. Keep each dependency's state on disk, so a kill doesn't empty it: use a volume or the emulator's persistence flag, and back a mock you write with SQLite or an embedded key-value store. If a dependency can't persist its state, either launch with `--fault-tolerance resilient`, which never kills a container, or exclude the dependency from faults.

A mock you write is part of the test. Have it return the real service's errors, throttling and weaker guarantees, so the system's error paths run. Don't write properties that assume more than the real service promises ("Make it checkable" in `references/properties/MODULE.md`).

## Debug tools

To debug a failure, you run commands at a moment in a container with `snouty runs exec` (`references/debug/MODULE.md`). In the Antithesis environment, exec can only access tools included in the image. So ensure that workload images contain useful debugging tools such as `curl`, `jq`, and the SUT's admin or inspection CLI, such as `fdbcli`, `etcdctl`, or `psql`.

A pattern you adopted (`references/patterns/MODULE.md`) may add services, volumes and environment variables.

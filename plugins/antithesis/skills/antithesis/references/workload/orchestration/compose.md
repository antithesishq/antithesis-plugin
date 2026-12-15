# Docker Compose

## The config directory

`config/` holds `docker-compose.yaml` and the files it mounts. Every service needs an explicit `image:`. snouty rejects services without one.

## Every service

Read `snouty docs show /docs/best_practices/docker_best_practices/`, and follow it for every service in `docker-compose.yaml`, the system's and the driver. Don't set `platform:`, so local runs build and pull images for the host ("Launch"), except `platform: linux/amd64` on a service whose image, or its Dockerfile's base image, has no build for the host.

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

## Restarts

Antithesis restarts a killed or stopped container after the time the fault chose. Give no service a `restart:` policy: Compose would bring it back early, cancelling the fault.

## The driver

Add the driver as a service named `driver`. `container_name: driver` makes the `--fault-exclusions '^driver$'` regex match: without it, Compose names the container `<project>-driver-1`, and the regex matches nothing.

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

Give every other container, such as a pattern's, a `container_name` and a `hostname` equal to it, so the container, its logs and its faults share one name.

## Shared volumes

Mount one named volume in each container that shares it:

```yaml
kv1:
  volumes: [shared:/shared]
driver:
  volumes: [shared:/shared]
volumes:
  shared:
```

A new volume takes the ownership of its mount point in the image. If a container runs as a non-root user, create the mount point owned by that user in its Dockerfile, for example `RUN mkdir /shared && chown 999:999 /shared`; otherwise Docker creates it owned by root, and the container can't write there.

## Build and validate

Run `docker compose build` in the config directory, then `snouty validate <config_dir>`, which also waits for setup complete.

## Run locally

Add `docker-compose.coverage.yaml` beside `docker-compose.yaml`. It overrides each system service with its coverage Dockerfile, mounts a shared `coverage` volume, and sets the local-loop variables on the driver ("Run the workload" in `references/workload/local-loop.md`):

```yaml
  driver:
    environment:
      ANTITHESIS_SDK_LOCAL_OUTPUT: /tmp/sdk.jsonl
```

Run the loop as one command, since `COMPOSE_FILE` applies only within it:

```bash
export COMPOSE_FILE=docker-compose.yaml:docker-compose.coverage.yaml
docker compose down -v && docker compose up -d --build &&
timeout 600 docker compose exec -T driver /opt/antithesis/test/v1/main/first_start_workload &&
timeout 600 sh -c 'until docker compose exec -T driver grep -qs antithesis_setup /tmp/sdk.jsonl; do sleep 5; done' &&
sleep 300
docker compose cp driver:/tmp/sdk.jsonl .
# For each SUT service with assertions:
docker compose cp <service>:/coverage/<service>/sdk.jsonl sdk-<service>.jsonl
docker compose stop
```

With the same `COMPOSE_FILE`:

- **Logs:** `docker compose logs <service>`.
- **A command in a container:** `docker compose exec -T <service> <command>`.
- **Exit status:** `docker compose ps -a`. `docker compose cp` still copies from a stopped container.
- **A clean stop:** `docker compose stop <service>` returns without waiting out its 10-second timeout, and the log shows a clean shutdown.
- **Restart and pause:** `docker compose restart <service>`, and `docker compose pause <service>` then `unpause`.

## Launch

Use the `basic_test` launcher. `snouty launch` pushes every image the compose file names from the local image store, as it is, and Antithesis runs only `linux/amd64` images. So before every launch, since a local run rebuilds them for the host, in the config directory:

- Build each image the workload builds outside Compose with `--platform linux/amd64`, first, since a Compose build may start `FROM` one.
- Run `DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose build`.
- Pull each image it doesn't build with `docker pull --platform linux/amd64 <image>`. If `docker info` shows Docker's classic image store, `overlay2`, which keeps one platform per tag, `docker pull <image>` again after the launch, so local runs get the host's.

Keep `internal: true` out of `docker-compose.yaml`: it breaks the run in Antithesis. If a network there sets it, move the setting into `docker-compose.coverage.yaml` ("Run locally"), so local runs still check that the workload needs no internet.

Before launching, check that `--fault-exclusions` matches exactly the containers you mean to exclude. This lists the container names the regex matches:

```bash
docker compose -f config/docker-compose.yaml config --format json |
  jq -r '.name as $p | .services | to_entries[] | .value.container_name // "\($p)-\(.key)-1"' |
  grep -E '^driver$'
```

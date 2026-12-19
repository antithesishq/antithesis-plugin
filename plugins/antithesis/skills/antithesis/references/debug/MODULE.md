# Debugging with Antithesis

Antithesis can run commands at any Moment in the Multiverse. Start by choosing the moment(s) and run(s) to investigate. Running commands shows the system's real state, so always do it when investigating any kind of failure.

## Finding moments

For a property failure, find its passing and failing moments with `snouty runs search`. On a live run, `snouty runs stream` reports counterexample moments as they happen. `snouty runs logs` shows the moments along a timeline.

## Choosing a run to execute commands in

Any ready run on the same performance tier as the moment's run can execute commands with `--source-run-id`. Read a run's tier with `snouty runs show <run_id> --json | jq -r '.parameters["antithesis.performance_tier"]'`, and skip ready runs on another tier. A debugging session (launcher `debugging`) runs on the tier of the run it debugs, which its `antithesis.debugging.run_id` parameter names; its own `antithesis.performance_tier` can be wrong, so read the tier from that run. A run that already has the moment warm saves rewarming time:

- Prefer a ready run that has already rewarmed the moment. Check with `snouty runs search <run_id> --count 'filter(ev => ev.moment.input_hash == "<hash>")'`; non-zero means every moment of that branch is warm.
- Prefer reusing a ready run over starting a new one.
- If no existing run is available, start a debugging session with `snouty debug`. Start one whenever you need to run a command and have no ready run for it; don't skip debugging to save compute hours. A session bills only until you cancel it, so plan on the few minutes of commands you need, not on its `--duration`. Always pass a `--duration`, as a cap on a session you forget to cancel. A session boots in about 5 minutes, and rewarming a moment takes a few more up to vtime 500 and about 25 past vtime 1000, so pass `1h` for a deep moment.

When an example or counterexample appears in a run still in progress, the moment is warm there, so run commands in that run. Once the run ends, pick a run with the policy above. A new debugging session takes minutes to get ready, so don't block on it: wait with `snouty runs wait --until ready` in the background, and meanwhile read the timeline's logs with `snouty runs logs` and start on a reproducer.

Executing commands doesn't keep a run alive. If the run exits while you debug, pick a new one with this policy and continue.

## Compute budget

A debugging session started with `snouty debug` spends the task's compute budget until you cancel it, up to its `--duration`. Before you start one, check that its minimum fits, as "Compute budget" in `references/launch/MODULE.md` says. A session takes minutes to start, so keep using one while you have commands to run, and cancel it as "When you're done" says.

## Executing commands

Run a bash command at a moment with `snouty runs exec`. Pass a negative input hash as it is. Never use `--`: everything after it is positional, so a later `--container client1` fails with `unexpected argument 'client1'`.

```bash
snouty runs exec "$RUN_ID" --container client1 --timeout 5m -1469731053185852001 38.52 'ps aux'
```

- **With `--container <name>`,** the command runs in that container and can use the tools available in its image. You cannot install additional tools, as access to the internet is blocked in the Antithesis environment.
- **Without `--container`,** it runs in the guest: the virtual machine in Antithesis's deterministic hypervisor that runs every container or Kubernetes manifest. You can't change its tools, but it has the basics, such as bash and the usual shell commands, `podman` and `kubectl`. Use kubectl to exec into Kubernetes pods, which `--container` doesn't support: `kubectl exec -n <namespace> <pod> -- <command>`.
- If a tool is missing in either place, process the output on your machine.
- Rewarming a deep moment takes longer: a moment at vtime 10 rewarms faster than one at vtime 100.
- If the moment comes from a run that filtered logs, which shows in that run's `parameters` in `snouty runs show --json`, add `--events --include-filtered-logs` to get the dropped lines logged while the command runs, the command's own included. The filter goes with the moment, not with the run that executes the command, so check the run each moment comes from.
- To see how the system reacts to an action, such as killing a container, run `sleep 30` with `--events` from the action's end moment.

## Extracting files

To copy out a file, such as a database, work in the guest, without `--container`: it has `gzip` and `split`, which an image may lack. Pause the container, then compress and split the file in place, through `/proc/<pid>/root`, in one exec, and download the parts in parallel from its end moment:

```bash
snouty runs exec "$RUN_ID" --json -1469731053185852001 38.52 \
  'podman pause db1 && R=/proc/$(podman inspect -f "{{.State.Pid}}" db1)/root &&
   mkdir -p /tmp/x && cd /tmp/x && gzip -c $R/var/lib/db/data.db | split -b 10000000 -a 3 - part. && sha256sum part.*' \
  > prep.json
jq -r 'select(.source.stream == "info") | .output_text' prep.json > parts.sha256
export RUN_ID; read -r HASH VTIME < <(jq -r '.end_moment // empty | "\(.input_hash) \(.vtime)"' prep.json); export HASH VTIME
get() { xargs -P 20 -I{} sh -c 'snouty runs exec "$RUN_ID" "$HASH" "$VTIME" "base64 -w 1000000 /tmp/x/{}" | base64 -d > {}'; }
awk '{print $2}' parts.sha256 | get
sha256sum -c --quiet parts.sha256 | cut -d: -f1 | get   # downloads any damaged part again
sha256sum -c --quiet parts.sha256 && cat part.* | gunzip > data.db
```

- **Encode with base64 in 1 MB lines.** Raw binary arrives corrupted, a line over about 9 MB is dropped, and short lines are slow.
- **Check every part.** An exec can drop output lines and still exit 0.
- **Download parts of about 10 MB, 20 at a time.** That was fastest: 200 MB in under a minute, where one exec streams only a few hundred KB/s. The parts exist only on the first exec's branch.
- **Freeze writers first** with `podman pause`, as above, so the file doesn't change under you. Kubernetes pods don't show in `podman`: `kill -STOP` every process in the pod's container instead, `kill -STOP $(pgrep --ns $P --nslist pid)`, with `P` from `crictl inspect -o go-template --template '{{.info.pid}}' $(crictl ps -q --label io.kubernetes.pod.name=<pod>)`. Execs run on throwaway branches, so this changes nothing else.
- The file must exist at the moment you run at. Run any command that writes it in the first exec.

## When you're done

As soon as you have what you need, cancel each debugging session you started with `snouty runs cancel <run_id>`. A subagent reports the debugging sessions it started and leaves them running, because another subagent may be using them. The agent that launched the subagents cancels those sessions once they have all finished. Never cancel a run that you or your subagents didn't start.

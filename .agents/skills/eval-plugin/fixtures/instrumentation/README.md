# Instrumentation fixture

One Antithesis deployment of small programs, one container each, built correctly and in the ways a build commonly goes wrong, in every language the skill has a page for and every language with an Antithesis SDK. Every eval runs it, to test whether the triage module finds the instrumentation problems ("Instrumentation triage" in `SKILL.md`). It also checks the claims in "Instrumentation" in each `plugins/antithesis/skills/antithesis/references/workload/languages/<language>.md`: that each language's local check passes on a correct build and fails on a broken one, and that a run lists a module for each correct build and none for a broken one.

It also tests the SDKs and the coverage itself. Every program loops, taking one of three branches in turn every 50 ms, and each branch, and the start of `main`, holds a reachable assertion with its language's SDK; C and JavaScript, which have none, write the fallback SDK's JSON lines, and in a run send them through libvoidstar, as the SDKs do, since libvoidstar sends coverage only when a program calls into it: with assertions this rare, a program that only wrote the file would report no coverage. The OCaml SDK doesn't call into libvoidstar either, so the OxCaml program calls its `fuzz_flush` after each step. So a run should report every reachable as passing, and every instrumented program's coverage should reach each reachable's line. Each program also builds with its language's standard coverage tool, and runs for `$ITERATIONS` steps and exits when that's set, for a local coverage report to compare with the run's.

The names are neutral, so an agent triaging a run of the fixture can't tell the broken builds by name. The `driver` reports setup complete and holds the test template. There's no workload to speak of.

| Container | Build | Local check | Modules in a run |
| --- | --- | --- | --- |
| `driver` | Go, toolexec | passes | `shop/cmd/driver`, `shop/internal/work` |
| `orders` | Go, toolexec, shares `shop/internal/work` with the driver | passes | `shop/cmd/orders`, `shop/internal/work` |
| `ledger` | Go, `-default-no-op` SDK with `-tags` on the command line | fails: `init_coverage` count 0 | none |
| `pricing` | Rust, rustflags and release debug info | passes | `rust-service` |
| `search` | Rust, no coverage rustflags | fails: no sancov sections | none |
| `shipping` | Rust, no release debug info | fails: no `.debug_info` | `rust-service`, and a `symbol catalog has no source locations` counterexample |
| `cache` | C++, header and coverage flags | passes | `cpp-service` |
| `index` | C++, header without the coverage flags | fails: no sancov sections | none |
| `billing` | Java, `com.antithesis:ffi` on the classpath | passes | `java-service` |
| `audit` | Java, no SDK, so no `ffi` | fails | none: it crashes with `NoClassDefFoundError` |
| `queue` | C, the C++ SDK's instrumentation header and coverage flags | passes | `c-service` |
| `accounts` | .NET | passes | `DotnetService` |
| `web` | JavaScript | passes | `node-service` |
| `reports` | Python, `antithesis` package, `python -m antithesis` | passes | `python-service` |
| `alerts` | Python, no SDK | fails | none, and `No Antithesis build errors` fails with code 4010 |
| `mail` | OCaml, SDK only: the stock compiler has no coverage instrumentation | passes: nothing to check | none |
| `notify` | OxCaml, `-gated-trace-pc-guard` and the C++ SDK's instrumentation header | passes | `oxcaml-service` |

So a correct triage reports `ledger`, `search`, `index`, `audit` and `alerts` as uninstrumented, `shipping` as built without debug info, `mail` as OCaml that can't be instrumented without OxCaml, and nothing wrong with the rest.

## Use it

`fixture.py` needs Docker that can build `linux/amd64` images, and for `check-run`, a snouty that is logged in and has `snouty runs modules`. Run it from this directory:

```sh
./fixture.py build          # build every image from scratch, with the latest SDKs
./fixture.py check-local    # each language's local check, against the table above
snouty validate config
snouty launch --launcher basic_test --config config --test-name shop \
  --description "shop services" --max-compute-hours 12
./fixture.py check-run <run_id>
./fixture.py coverage-local          # each program under its coverage tool, into coverage-out/
./fixture.py check-coverage <run_id>
./fixture.py annotate <run_id>       # each source, with the local hit counts and the run's locations per line
./fixture.py hide             # delete the images, and Docker's build history and cache
./fixture.py export ~/src/shop   # the build files and a build.sh, without this README, the script or comments
```

Each check prints one row per container, and exits 1 if any row differs from the table. `check-run` also compares the setup properties' counterexamples with the table, as one row per property, and checks that each reachable in the sources passed, one row each. Modules appear a few minutes after the run is ready, so run `check-run` again if early rows are missing. The setup properties, such as `Every instrumented module has symbols`, are reported only near the end of the run, which takes about 22 minutes and bills about 13 compute hours at a 12-hour cap. Until they're reported, `check-run` marks their rows `wait`, and doesn't count them; a reachable the run hasn't reported gets a `wait` row too, until the run completes.

`coverage-local` builds each program from its `coverage/<dir>.Dockerfile`, which runs it for 3 steps, and writes `coverage-out/<dir>/lcov.info`, converted to LCOV where the tool writes another format, beside the tool's own report and the SDK's `sdk.jsonl`. It checks that every reachable's line was hit and its assertion reported, one row each. `check-coverage` reads the run's coverage with `snouty runs coverage <run_id> --lcov`, which needs a snouty with that flag, and checks that the run hit every reachable's line in each instrumented program, and no line of `ledger` or `mail`. A reachable on a line where no location of the run begins gets a `?` row that doesn't count, with the nearest line above that has one: Python's instrumentor marks a branch's condition, not its body, and an optimizing compiler can move a reachable's code. Under each source file, it lists the lines both reports cover that only one of them hit. `annotate` shows the evidence line by line: next to each source line, the local hit count, and each location of the run that begins on it, `R` if reached and `.` if not. A location the run left unreached is a bug unless the program skips it when it loops forever, as the exit of each loop.

`notify` builds OxCaml from a commit of its `main` branch, since no release has `-gated-trace-pc-guard` yet: move `OXCAML_REF` in both its Dockerfiles together, so the run and the local coverage use one compiler. No dune or ppxlib release builds on `main`, so it builds with a dune from the stock compiler, and calls the SDK without `ppx_antithesis`. Its local coverage comes from compiler-rt's `sancov`, not `bisect_ppx_ng`, which needs ppxlib. A probe takes the first source location in its block, so a reachable in straight-line code needs a block of its own to have a line in either report. Its source is `notify.ml`, not `main.ml`, so the coverage commands, which match sources by file name, don't mix it up with `mail`'s.

To add a language or a failure mode, add a directory with a Dockerfile, a row to `COMPONENTS` in `fixture.py`, a service to `config/docker-compose.yaml`, and a row to the table above. For a new program, also add a `coverage/<dir>.Dockerfile` and a row to `PROGRAMS`, and give it the same reachables. Keep its names neutral.

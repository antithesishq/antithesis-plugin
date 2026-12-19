# OCaml

## Antithesis SDK

- **Packages:** `antithesis`, the library, and `ppx_antithesis`, its syntax, on opam. They need OCaml 5.1 or later. Add `antithesis` to the dune stanza's `libraries`, and `ppx_antithesis` to its `pps` list, as `(preprocess (pps ppx_hegel_test ppx_antithesis))`: a stanza takes one `preprocess` field.
- **Latest version:** `opam update && opam show antithesis -f version`. If opam doesn't list it, pin both packages to the newest tag from `git ls-remote --tags https://github.com/antithesishq/antithesis-sdk-ocaml`: `opam pin add -y antithesis https://github.com/antithesishq/antithesis-sdk-ocaml.git#<tag>`, and the same for `ppx_antithesis`.
- **Reference:** the README and the `.mli` files under `src/` at that tag, from `github.com/antithesishq/antithesis-sdk-ocaml`.
- **Init:** none.
- **Setup complete:** `[%antithesis.setup_complete]`.
- **Assertions:** ppx extensions, such as `[%antithesis.always cond "message"]`, `[%antithesis.sometimes ...]`, `[%antithesis.reachable "message"]` and `[%antithesis.guidance.sometimes ((x : int) > 10) "message"]`. Details are a typed record at the end, as `{ n : int }`.
- **Cataloging:** the ppx catalogs each assertion when its module is initialized, so one that's never reached still fails. Write assertions with the ppx, not by hand with `Antithesis.Assertion`, which needs its own `declare` call to be cataloged.

## Instrumentation

Antithesis doesn't instrument OCaml, but OxCaml's `ocamlopt` can emit the coverage callbacks that clang's `-fsanitize-coverage=trace-pc-guard` emits, with `-gated-trace-pc-guard`, and libvoidstar collects them as it does a C program's. If the code builds with OxCaml, run `ocamlopt -help | grep gated-trace-pc-guard` in its switch. No release has it yet, 5.4.0-ox9 included. If the compiler lacks it, tell the user the OCaml code can't be instrumented, and instrument the rest. A compiler built from OxCaml's `main` has it, but no ppxlib or dune release builds there: build with a dune compiled by a stock OCaml, and call `Antithesis.Assertion.declare` and `run` in place of `ppx_antithesis`. With the flag:

- Add `-gated-trace-pc-guard` to the `ocamlopt_flags` of each dune stanza to instrument, as `(ocamlopt_flags (:standard -g -gated-trace-pc-guard))`.
- Add a C stub to the executable, under `foreign_stubs`, that includes `antithesis_instrumentation.h` from the C++ SDK, at its latest tag (`references/workload/languages/cpp.md`), and opens the gate the probes test: `int64_t __sancov_should_track = 1;`. Nothing else sets the gate, and while it's 0 the probes report nothing.
- Have the stub call libvoidstar's `fuzz_flush`, looked up with `dlopen("/usr/lib/libvoidstar.so")` and `dlsym`, and call it from OCaml through an `external` once per workload step. libvoidstar sends coverage only on a flush or when its buffer fills, and the OCaml SDK never flushes it.
- Copy each binary to `/out`, and an unstripped copy to `/symbols` of its runtime image.

**Check instrumentation:** the checks under "Instrumentation" in `references/workload/languages/cpp.md`, except that OxCaml emits `__sancov_guards` and `__sancov_gate`, and no `__sancov_pcs`. In a run, each binary is one module, named after its executable.

## Local coverage

Use `bisect_ppx_ng`, the maintained fork of `bisect_ppx`: unlike `bisect_ppx`, it builds against the ppxlib 0.36 or later that `ppx_antithesis` needs, and the coverage build runs both ppxes against one ppxlib. It needs OCaml 5.3 or later. Name it in the dune stanza as `(instrumentation (backend bisect_ppx_ng))`, build with `dune build --instrument-with bisect_ppx_ng`, and write the report with `bisect-ppx-report`.

With OxCaml's `-gated-trace-pc-guard`, you can take coverage from the instrumented build instead, as OxCaml's own tests do: compile the C stub without `antithesis_instrumentation.h`, link with `-cc "clang -fsanitize=undefined"`, which brings compiler-rt's coverage runtime, run with `UBSAN_OPTIONS=coverage=1:coverage_dir=<dir>`, and read the result with `sancov -symbolize <binary> <dir>/*.sancov`. The runtime writes `<binary>.<pid>.sancov` only at a normal exit, so exit through `exit` on SIGTERM, and give each container start its own directory: a restarted container's process gets the same PID, and overwrites the file.

## Hegel driver

- **Package:** `hegel` on opam, with the `ppx_hegel_test` preprocessor.
- **Latest version:** `opam update && opam install hegel` takes the latest release on opam, which ships with its engine. opam can lag the repository; the README says how to pin a newer release, and how the package finds the engine: <https://github.com/hegeldev/hegel/tree/main/frontends/ocaml>.
- **Docs:** <https://hegel.dev/ocaml>. Read `Hegel.main`, `Stateful` and `Concurrency`.
- **Example workload:** <https://github.com/hegeldev/hegel/tree/main/frontends/ocaml/examples/sqlite_bank>, a concurrent bank workload run from `let%hegel_main`, with its `dune` file.

| In `driver.md`              | In OCaml                                                              |
| --------------------------- | --------------------------------------------------------------------- |
| Main entry point            | `let%hegel_main workload tc = ...`, then `let () = workload ()`       |
| Concurrent state machine    | `module%hegel_concurrent_state_machine`, or `Stateful.run_concurrent` |
| Rule, its groups and weight | `[@@rule { groups = [ "g" ]; weight = 6 }]`                           |
| Always-run invariant        | `[@@invariant { always_check = true }]`                               |
| Pause-faults flag           | `[@@invariant { pause_faults = true }]`                               |
| Unbounded step count        | `~step_count:max_int`                                                 |
| Generate only               | the setting `phases = [ Generate ]`, in `[@@settings { ... }]`        |
| Weighted boolean draw       | `draw tc (booleans ~p ())`                                            |

- Workers run on OCaml threads by default (`Concurrency.threads`). State the rules share must be safe to use from several threads.

Build stage: base it on the "OCaml build image" row in `references/workload/images.md`, install the dependencies with `opam`, build with `dune build --release`, and copy the driver binary to `/out/driver`.

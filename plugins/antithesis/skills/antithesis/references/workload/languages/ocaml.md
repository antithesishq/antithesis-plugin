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

OCaml isn't among the languages Antithesis instruments.

## Local coverage

Use `bisect_ppx`. The coverage build is the same build with `bisect_ppx` added, so its preprocessing still runs `ppx_antithesis` to expand the SDK's assertions, and both ppxes must build against one ppxlib. `ppx_antithesis` needs ppxlib 0.36 or later, which changed the AST that ppxes rewrite, and no bisect_ppx release builds with it yet, so pin the commit of aantron/bisect_ppx#448 that does: `opam pin add -yn bisect_ppx https://github.com/patricoferris/bisect_ppx.git#7061d643ff492b0045796357ee6917ded21fb1f0`. Once a bisect_ppx release on opam supports ppxlib 0.36, install that instead.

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

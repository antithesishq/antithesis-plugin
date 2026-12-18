# Any other language

For a language without a page of its own.

## Antithesis SDK

None. Write assertions and setup complete as JSON lines:

- **Schema:** `snouty docs show /docs/reference/sdk/fallback/schema/`.
- **Assertions:** `snouty docs show /docs/reference/sdk/fallback/assert/`. Each assertion needs lines in `$ANTITHESIS_OUTPUT_DIR/sdk.jsonl`: its catalog entry at startup, so one that's never reached still fails, and, in each process, one line for its first true evaluation and one for its first false evaluation, as the page recommends.
- **Setup complete:** `snouty docs show /docs/reference/sdk/fallback/lifecycle/`.
- **Instrumented code:** libvoidstar sends the coverage it has collected only when the program calls into it, and the SDKs call it after each assertion. A program that only writes `sdk.jsonl` never does, so its coverage stays buffered: a native module may not register at all, and a JavaScript module reports nothing reached. So when `/usr/lib/libvoidstar.so` loads, send each JSON line through it instead of the file: call `fuzz_json_data(line, length)`, then `fuzz_flush()`. Write the file only when it doesn't load, as locally. In C, use `dlopen` and `dlsym`; in Node, `koffi`.

Put this in one small module, with a function for each assertion type the code uses, and honor `ANTITHESIS_SDK_LOCAL_OUTPUT` as the SDKs do, so the local loop can read the assertions (`references/workload/local-loop.md`).

## Instrumentation

- **Languages compiled through LLVM:** `snouty docs show /docs/reference/sdk/fallback/`. Check each binary with the checks under "Instrumentation" in `references/workload/languages/cpp.md`.
- **Any other:** check the list of supported languages in `snouty docs show /docs/product/writing_tests/instrumentation/coverage_instrumentation/`. If the language isn't there, the component can't be instrumented: tell the user, and instrument the rest.

## Local coverage

Use the language's standard coverage tool.

## Hegel driver

Not supported yet: hegel has no frontend for the language. Don't write the driver in it; pick another language with `references/workload/languages.md`.

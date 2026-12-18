# JavaScript and TypeScript

## Antithesis SDK

None released: `snouty docs show /docs/reference/sdk/javascript_sdk/` says to contact Antithesis about it. Until then, write assertions as JSON lines, following `references/workload/languages/fallback.md`. In a run, send them through libvoidstar, as "Instrumented code" in `references/workload/languages/fallback.md` says: without that, the run reports none of the code's coverage.

## Instrumentation

Antithesis instruments JavaScript itself: `snouty docs show /docs/reference/sdk/javascript_sdk/`.

**Check instrumentation:** in each runtime image that runs the code, the directory that holds its `node_modules` is under `/opt/antithesis/catalog/`, at most one symlink deep. In a run, the code is a module named after the `name` in its `package.json`. Antithesis assigns its module ID, so look for it by name and container.

## Local coverage

Use `c8` for Node.

## Hegel driver

Not supported yet: hegel's TypeScript frontend has no concurrent state machines and no main entry point. Don't write the driver in JavaScript or TypeScript; pick another language with `references/workload/languages.md`.

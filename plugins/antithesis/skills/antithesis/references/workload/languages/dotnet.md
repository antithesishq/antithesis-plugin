# .NET

## Antithesis SDK

- **Package:** `Antithesis.SDK` on NuGet.
- **Latest version:** `curl -s https://api.nuget.org/v3-flatcontainer/antithesis.sdk/index.json | jq -r '.versions[-1]'`. It can support only the newest .NET: if `dotnet build` fails with `NU1202` while it restores the packages, set `TargetFramework` to the framework the error names.
- **Reference:** the XML documentation in the package, `lib/<framework>/Antithesis.SDK.xml` inside `https://api.nuget.org/v3-flatcontainer/antithesis.sdk/<version>/antithesis.sdk.<version>.nupkg` (a zip).
- **Init:** none.
- **Setup complete:** `Lifecycle.SetupComplete(details)`, in the `Antithesis.SDK` namespace.
- **Assertions:** static methods of `Antithesis.SDK.Assert`, such as `Always`, `Sometimes`, `Reachable` and `SometimesGreaterThan`.
- **Cataloging:** follow `snouty docs show /docs/reference/sdk/dotnet/`.

## Instrumentation

`snouty docs show /docs/reference/sdk/dotnet/instrumentation/`.

**Check instrumentation:** in each runtime image that runs the code, its assemblies are under `/opt/antithesis/catalog/`, at most one symlink deep. In a run, each assembly is a module named after it. Antithesis assigns its module ID, so look for it by name and container.

## Local coverage

Use the standard coverage tool for .NET.

## Hegel driver

Not supported yet: hegel's .NET frontend has no main entry point. Don't write the driver in .NET; pick another language with `references/workload/languages.md`.

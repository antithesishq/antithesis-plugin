#!/usr/bin/env -S uv run --quiet --locked
"""Build the instrumentation fixture, and check its components locally or in a run.

    fixture.py build                 build every image
    fixture.py check-local           run each language's local instrumentation check on the images
    fixture.py check-run RUN         compare `snouty runs modules RUN` with what each component
                                     should load, and check the run's setup properties and reachables
    fixture.py coverage-local        run each program locally under its language's coverage tool,
                                     and check that every reachable was hit
    fixture.py check-coverage RUN    check that the run reached every reachable's line, and
                                     compare its coverage with the local coverage
    fixture.py annotate RUN          print each source with its local hit counts and the run's
                                     locations on each line
    fixture.py export DIR            copy the build files without the answers, for a blind triage session

Each command prints one row per component, program or reachable, with what was expected and
what was found, and exits 1 if any row differs. Run it where Docker can build linux/amd64
images, and, for the RUN commands, where snouty is logged in. See README.md for launching the
fixture.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Neutral names throughout (images, containers, modules), so an agent triaging a run of the
# fixture can't tell the broken builds from their names.
TAG = "shop"


@dataclass
class Component:
    container: str
    context: str  # build context directory
    program: str  # path of the program or launcher in the image
    check: str  # which local check applies: go, native, java, dotnet, node, python, none
    healthy: bool  # whether the local check should pass
    modules: list[str]  # module names the run should list in this container
    what: str  # what this component is, for the reports
    args: dict[str, str] = field(default_factory=dict)


COMPONENTS = [
    Component(
        "driver",
        "go",
        "/usr/local/bin/driver",
        "go",
        True,
        ["shop/cmd/driver", "shop/internal/work"],
        "Go, toolexec",
        {"TEST_TEMPLATE": "1"},
    ),
    Component(
        "orders",
        "go",
        "/usr/local/bin/orders",
        "go",
        True,
        ["shop/cmd/orders", "shop/internal/work"],
        "Go, toolexec, shares shop/internal/work with the driver",
    ),
    Component(
        "ledger",
        "ledger",
        "/usr/local/bin/ledger",
        "go",
        False,
        [],
        "Go, -default-no-op SDK with -tags on the command line",
    ),
    Component(
        "pricing",
        "rust",
        "/usr/local/bin/rust-service",
        "native",
        True,
        ["rust-service"],
        "Rust, rustflags and release debug info",
    ),
    Component(
        "search",
        "rust",
        "/usr/local/bin/rust-service",
        "native",
        False,
        [],
        "Rust, no coverage rustflags",
        {"FLAGS": "0"},
    ),
    Component(
        "shipping",
        "rust",
        "/usr/local/bin/rust-service",
        "native",
        False,
        ["rust-service"],
        "Rust, no release debug info",
        {"DEBUG": "0"},
    ),
    Component(
        "cache",
        "cpp",
        "/usr/local/bin/cpp-service",
        "native",
        True,
        ["cpp-service"],
        "C++, header and coverage flags",
    ),
    Component(
        "index",
        "cpp",
        "/usr/local/bin/cpp-service",
        "native",
        False,
        [],
        "C++, header without the coverage flags",
        {"FLAGS": "0"},
    ),
    Component(
        "billing",
        "java",
        "/usr/local/bin/java-service",
        "java",
        True,
        ["java-service"],
        "Java, com.antithesis:ffi on the classpath",
    ),
    Component(
        "audit",
        "java",
        "/usr/local/bin/java-service",
        "java",
        False,
        [],
        "Java, no SDK, so no com.antithesis:ffi: crashes at startup once instrumented",
        {"SDK": "0"},
    ),
    Component(
        "queue",
        "c",
        "/usr/local/bin/c-service",
        "native",
        True,
        ["c-service"],
        "C, the C++ SDK's instrumentation header and coverage flags, fallback SDK assertions sent through libvoidstar",
    ),
    Component("accounts", "dotnet", "/usr/share/dotnet/dotnet", "dotnet", True, ["DotnetService"], ".NET"),
    Component("web", "node", "/usr/local/bin/node", "node", True, ["node-service"], "JavaScript"),
    Component(
        "reports",
        "python",
        "/usr/local/bin/python-service",
        "python",
        True,
        ["python-service"],
        "Python, antithesis package, python -m antithesis",
    ),
    Component(
        "alerts",
        "python",
        "/usr/local/bin/python-service",
        "python",
        False,
        [],
        "Python, no SDK: no coverage",
        {"SDK": "0"},
    ),
    Component(
        "mail",
        "ocaml",
        "/usr/local/bin/ocaml-service",
        "none",
        True,
        [],
        "OCaml, SDK only: the stock compiler has no coverage instrumentation",
    ),
    Component(
        "notify",
        "oxcaml",
        "/usr/local/bin/oxcaml-service",
        "native",
        True,
        ["oxcaml-service"],
        "OxCaml, -gated-trace-pc-guard and the C++ SDK's instrumentation header",
    ),
]


@dataclass
class Program:
    """A program that the coverage commands build and run, from the coverage/<context>.Dockerfile
    with <context> as its build context."""

    context: str
    sources: list[str]  # the source files with reachables, relative to the context
    instrumented: bool  # whether a run of the fixture should report coverage for the sources


PROGRAMS = [
    Program("go", ["cmd/driver/main.go", "cmd/orders/main.go", "internal/work/work.go"], True),
    Program("ledger", ["ledger.go"], False),
    Program("rust", ["src/main.rs"], True),
    Program("cpp", ["main.cpp"], True),
    Program("c", ["main.c"], True),
    Program("java", ["JavaService.java"], True),
    Program("dotnet", ["Program.cs"], True),
    Program("node", ["worker.js"], True),
    Program("python", ["worker.py"], True),
    Program("ocaml", ["main.ml"], False),
    Program("oxcaml", ["notify.ml"], True),
]

# A reachable assertion with a literal message, in any of the fixture's languages:
# assert.Reachable("m", ...), assert_reachable!("m", ...), REACHABLE("m", ...),
# Assert.reachable("m", ...), reachable("m", ...) and [%antithesis.reachable "m"].
REACHABLE = re.compile(r"reachable!?\s*\(?\s*[\"']([^\"']+)[\"']", re.IGNORECASE)


def image(c: Component) -> str:
    return f"{TAG}-{c.container}:latest"


def sh(*cmd: str, check: bool = True) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if check and result.returncode != 0:
        sys.exit(f"{' '.join(cmd)} failed:\n{result.stderr.strip()}")
    return result.stdout


def latest_tag(repo: str) -> str:
    out = sh("git", "ls-remote", "--tags", "--refs", f"https://github.com/antithesishq/{repo}")
    tags = re.findall(r"refs/tags/(v\d+\.\d+\.\d+)$", out, re.MULTILINE)
    return max(tags, key=lambda t: tuple(int(n) for n in t[1:].split(".")))


def sdk_tags() -> dict[str, dict[str, str]]:
    """The SDK build args of each build context that takes them: the C and C++ builds take
    headers from the C++ SDK, the OCaml build pins the OCaml SDK, and the OxCaml build does both."""
    cpp, ocaml = latest_tag("antithesis-sdk-cpp"), latest_tag("antithesis-sdk-ocaml")
    return {
        "cpp": {"SDK_TAG": cpp},
        "c": {"SDK_TAG": cpp},
        "ocaml": {"SDK_TAG": ocaml},
        "oxcaml": {"SDK_TAG": ocaml, "CPP_SDK_TAG": cpp},
    }


def build_args(context: str, args: dict[str, str], tags: dict[str, dict[str, str]]) -> dict[str, str]:
    return {**args, **tags.get(context, {})}


def build(_: argparse.Namespace) -> int:
    tags = sdk_tags()
    for c in COMPONENTS:
        flags = [f"--build-arg={k}={v}" for k, v in build_args(c.context, c.args, tags).items()]
        print(f"building {image(c)}", flush=True)
        sh(
            "docker",
            "build",
            "--platform",
            "linux/amd64",
            "-q",
            # Every image installs the latest SDKs and tools, so never reuse a cached layer.
            "--pull",
            "--no-cache",
            "-t",
            image(c),
            *flags,
            str(HERE / c.context),
        )
    return 0


# The setup properties' counterexamples a run of the fixture should report: for the symbols
# property, (binary, reason) pairs, and for build errors, the error codes.
EXPECTED_PROPERTIES = {
    "every instrumented module has symbols": {
        ("cpp-service", "not coverage-instrumented"),
        ("rust-service", "not coverage-instrumented"),
        ("rust-service", "no source locations"),
    },
    "No Antithesis build errors": {("code", "4010")},
}


def property_findings(run_id: str, name: str) -> set[tuple[str, str]] | None:
    """A setup property's counterexamples, in the shape of EXPECTED_PROPERTIES, or None
    if the run hasn't reported the property yet."""
    out = sh("snouty", "runs", "properties", run_id, "--name", name, "--json", check=False).strip()
    if not out:
        return None
    prop = json.loads(out.splitlines()[0])
    found: set[tuple[str, str]] = set()
    stack = list(prop.get("counterexamples") or [])
    while stack:
        item = stack.pop()
        if isinstance(item, list):
            stack.extend(item)
        elif "binary" in item:
            reason = item.get("reason", "")
            key = "no source locations" if "no source locations" in reason else reason.split(",")[0]
            found.add((Path(item["binary"]).name, key))
        elif "code" in item:
            found.add(("code", str(item["code"])))
    return found


def run_in(img: str, script: str) -> str:
    return sh(
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        "--entrypoint",
        "sh",
        img,
        "-c",
        script,
        check=False,
    )


def copy_out(img: str, path: str, dest: Path) -> Path:
    cid = sh("docker", "create", "--platform", "linux/amd64", img).strip()
    try:
        sh("docker", "cp", f"{cid}:{path}", str(dest))
    finally:
        sh("docker", "rm", cid)
    return dest


def elf_tool(tool_image: str, binary: Path, script: str) -> str:
    return sh("docker", "run", "--rm", "-v", f"{binary}:/b:ro", tool_image, "sh", "-c", script, check=False)


def local_check(c: Component, tmp: Path) -> tuple[bool, str]:
    img = image(c)
    if c.check == "go":
        binary = copy_out(img, c.program, tmp / c.container)
        n = elf_tool(
            "golang:1-trixie", binary, "go tool nm /b | grep -c 'voidstarHandler).init_coverage'"
        ).strip()
        return n not in ("", "0"), f"init_coverage count {n or 0}"
    if c.check == "none":
        return True, "no instrumentation to check"
    if c.check == "native":
        binary = copy_out(img, "/symbols/" + Path(c.program).name, tmp / c.container)
        out = elf_tool(
            "rust:1-trixie",
            binary,
            "echo nm=$(nm /b | grep -c ' T antithesis_load_libvoidstar');"
            " echo sancov=$(readelf -S /b | grep -c '__sancov_');"
            " echo debug=$(readelf -S /b | grep -c '.debug_info')",
        )
        found = dict(line.split("=") for line in out.split() if "=" in line)
        counts = [found.get(k, "") for k in ("nm", "sancov", "debug")]
        # A tool container that didn't run leaves the counts missing: that's a failure too.
        ok = all(n.isdigit() and int(n) > 0 for n in counts)
        return (
            ok,
            f"libvoidstar {found.get('nm')}, sancov sections {found.get('sancov')}, debug_info {found.get('debug')}",
        )
    catalog = run_in(img, "ls -L /opt/antithesis/catalog/ 2>&1").split()
    if c.check == "java":
        launcher = run_in(img, f"cat {c.program}")
        ffi = "/opt/lib/*" in launcher and "ffi-" in run_in(img, "ls /opt/lib")
        ok = any(f.endswith(".jar") for f in catalog) and ffi
        return ok, f"catalog {' '.join(catalog)}; ffi on classpath: {ffi}"
    if c.check == "dotnet":
        return any(f.endswith(".dll") for f in catalog), f"catalog {' '.join(catalog)}"
    if c.check == "node":
        return "node_modules" in catalog, f"catalog {' '.join(catalog)}"
    if c.check == "python":
        sdk = run_in(img, "python -c 'import antithesis' 2>/dev/null && echo yes || echo no").strip()
        launcher = run_in(img, f"cat {c.program}")
        ok = sdk == "yes" and "-m antithesis" in launcher
        return ok, f"antithesis importable: {sdk}; started with -m antithesis: {'-m antithesis' in launcher}"
    raise ValueError(c.check)


def check_local(_: argparse.Namespace) -> int:
    bad = 0
    with tempfile.TemporaryDirectory() as d:
        for c in COMPONENTS:
            ok, detail = local_check(c, Path(d))
            match = ok == c.healthy
            bad += not match
            want = "pass" if c.healthy else "fail"
            print(
                f"{'ok ' if match else 'BAD'}  {c.container:12} expected {want:4}  got {'pass' if ok else 'fail'}  ({detail})"
            )
    return 1 if bad else 0


def check_run(a: argparse.Namespace) -> int:
    raw = sh("snouty", "runs", "modules", a.run_id, "--detail", "--json")
    loaded: dict[str, set[str]] = {}
    for line in raw.splitlines():
        module = json.loads(line)
        for instance in module.get("instances") or []:
            loaded.setdefault(instance["container_name"], set()).add(module["name"])
    bad = 0
    for c in COMPONENTS:
        found = sorted(loaded.get(c.container, set()))
        match = set(found) == set(c.modules)
        bad += not match
        print(
            f"{'ok ' if match else 'BAD'}  {c.container:12} expected {c.modules or 'no module'}  got {found or 'no module'}"
            + f"  ({c.what})"
        )
    print()
    for name, want in EXPECTED_PROPERTIES.items():
        got = property_findings(a.run_id, name)
        if got is None:
            print(f"wait {name:40} not reported yet: it appears near the end of the run")
            continue
        match = got == want
        bad += not match
        print(f"{'ok ' if match else 'BAD'}  {name:40} expected {sorted(want)}  got {sorted(got)}")
    print()
    raw = sh("snouty", "runs", "properties", a.run_id, "--json", check=False)
    # A reachable's property is named after its message, as "Reachability assertions: <message>".
    status = {p["name"].split(": ", 1)[-1]: p["status"] for p in map(json.loads, raw.splitlines())}
    done = json.loads(sh("snouty", "--json", "runs", "show", a.run_id)).get("status") not in (
        "starting",
        "in_progress",
    )
    for p in PROGRAMS:
        for source, _, message in reachables(p):
            got = status.get(message)
            if got is None and not done:
                print(f"wait {message!r:40} not reported yet  ({p.context}/{source})")
                continue
            got = got or "missing"
            match = got == "Passing"
            bad += not match
            print(
                f"{'ok ' if match else 'BAD'}  {message!r:40} expected Passing  got {got}  ({p.context}/{source})"
            )
    return 1 if bad else 0


def reachables(p: Program) -> list[tuple[str, int, str]]:
    """Each reachable in the program's sources, as (source, line, message)."""
    found = []
    for source in p.sources:
        for n, line in enumerate((HERE / p.context / source).read_text().splitlines(), 1):
            found += [(source, n, m) for m in REACHABLE.findall(line)]
    return found


Lines = dict[str, dict[int, int]]  # each file's hit count per line


def read_lcov(text: str) -> Lines:
    """The DA lines of an LCOV tracefile, merging the records of one file."""
    files: Lines = {}
    lines: dict[int, int] = {}
    for row in text.splitlines():
        if row.startswith("SF:"):
            lines = files.setdefault(row[3:], {})
        elif row.startswith("DA:"):
            n, hits = row[3:].split(",")[:2]
            lines[int(n)] = max(lines.get(int(n), 0), int(hits))
    return files


def write_lcov(files: Lines) -> str:
    out = []
    for name, lines in sorted(files.items()):
        out.append(f"SF:{name}")
        out += [f"DA:{n},{hits}" for n, hits in sorted(lines.items())]
        out += [f"LF:{len(lines)}", f"LH:{sum(1 for h in lines.values() if h)}", "end_of_record"]
    return "\n".join(out) + "\n"


def go_cover_lines(text: str) -> Lines:
    """`go tool covdata textfmt` output: each block, file:l.c,l.c statements count, counts
    for each line it spans."""
    files: Lines = {}
    for row in text.splitlines()[1:]:
        m = re.fullmatch(r"(.+):(\d+)\.\d+,(\d+)\.\d+ \d+ (\d+)", row)
        if m:
            lines = files.setdefault(m[1], {})
            for n in range(int(m[2]), int(m[3]) + 1):
                lines[n] = max(lines.get(n, 0), int(m[4]))
    return files


def jacoco_lines(path: Path) -> Lines:
    files: Lines = {}
    for package in ET.parse(path).getroot().iter("package"):
        for source in package.iter("sourcefile"):
            name = "/".join(filter(None, [package.get("name"), source.get("name")]))
            files[name] = {int(ln.get("nr")): int(ln.get("ci")) for ln in source.iter("line")}
    return files


def cobertura_lines(path: Path) -> Lines:
    files: Lines = {}
    for cls in ET.parse(path).getroot().iter("class"):
        lines = files.setdefault(cls.get("filename"), {})
        for ln in cls.iter("line"):
            lines[int(ln.get("number"))] = int(ln.get("hits"))
    return files


def sancov_lines(path: Path) -> Lines:
    """`sancov -symbolize` output: each point's line, hit if any point on it was covered."""
    report = json.loads(path.read_text())
    covered = set(report.get("covered-points", []))
    files: Lines = {}
    for name, functions in report.get("point-symbol-info", {}).items():
        lines = files.setdefault(name, {})
        for points in functions.values():
            for point, location in points.items():
                n = int(location.split(":")[0])
                if n:
                    lines[n] = max(lines.get(n, 0), int(point in covered))
    return files


def to_lines(raw: Path) -> Lines:
    """The coverage report that a coverage build left in `raw`, whatever its format."""
    if (raw / "lcov.info").exists():
        return read_lcov((raw / "lcov.info").read_text())
    if (raw / "go-cover.txt").exists():
        return go_cover_lines((raw / "go-cover.txt").read_text())
    if (raw / "jacoco.xml").exists():
        return jacoco_lines(raw / "jacoco.xml")
    if (raw / "cobertura.xml").exists():
        return cobertura_lines(raw / "cobertura.xml")
    if (raw / "sancov.json").exists():
        return sancov_lines(raw / "sancov.json")
    sys.exit(f"no coverage report in {raw}")


def lines_of(files: Lines, source: str) -> dict[int, int] | None:
    """The lines of the one file that names `source`, as its path or a suffix of it."""
    found = [lines for name, lines in files.items() if name == source or name.endswith("/" + source)]
    return {n: max(f.get(n, 0) for f in found) for f in found for n in f} if found else None


def sdk_hits(out: Path) -> set[str]:
    hits = set()
    for path in out.glob("sdk*.jsonl"):
        for row in path.read_text().splitlines():
            assertion = json.loads(row).get("antithesis_assert")
            if assertion and assertion.get("hit"):
                hits.add(assertion["message"])
    return hits


def coverage_local(a: argparse.Namespace) -> int:
    out = Path(a.out).resolve()
    tags = sdk_tags()
    bad = 0
    for p in PROGRAMS:
        print(f"building and running {p.context} with coverage", flush=True)
        dest = out / p.context
        shutil.rmtree(dest, ignore_errors=True)
        flags = [f"--build-arg={k}={v}" for k, v in build_args(p.context, {}, tags).items()]
        sh(
            "docker",
            "build",
            "--platform",
            "linux/amd64",
            "-q",
            *flags,
            "-f",
            str(
                HERE / "coverage" / f"{p.context}.Dockerfile",
            ),
            "--output",
            f"type=local,dest={dest / 'raw'}",
            str(HERE / p.context),
        )
        files = to_lines(dest / "raw")
        (dest / "lcov.info").write_text(write_lcov(files))
        hits = sdk_hits(dest / "raw")
        for source, n, message in reachables(p):
            lines = lines_of(files, source) or {}
            line_hit, sdk_hit = lines.get(n, 0) > 0, message in hits
            bad += not (line_hit and sdk_hit)
            print(
                f"{'ok ' if line_hit and sdk_hit else 'BAD'}  {p.context}/{source}:{n:<4} {message!r:28}"
                f" line {'hit' if line_hit else 'not hit' if n in lines else 'not in the report'},"
                f" assertion {'hit' if sdk_hit else 'not hit'}"
            )
    print(f"\nwrote {out}/<program>/lcov.info")
    return 1 if bad else 0


def check_coverage(a: argparse.Namespace) -> int:
    local_dir = Path(a.local).resolve()
    run = read_lcov(sh("snouty", "runs", "coverage", a.run_id, "--lcov"))
    bad = 0
    for p in PROGRAMS:
        local_path = local_dir / p.context / "lcov.info"
        local = read_lcov(local_path.read_text()) if local_path.exists() else {}
        for source in p.sources:
            mine, theirs = lines_of(local, source) or {}, lines_of(run, source)
            if not p.instrumented:
                # A build with a symbol catalog but no coverage lists its lines, none hit.
                hit = sorted(n for n, hits in (theirs or {}).items() if hits)
                bad += bool(hit)
                print(
                    f"{'BAD' if hit else 'ok '}  {p.context}/{source:22} expected no line hit in the run"
                    f"  got {hit or ('none' if theirs is None else f'none of {len(theirs)}')}"
                )
                continue
            for s, n, message in reachables(p):
                if s != source:
                    continue
                local_row = f"local: {'hit' if mine.get(n) else 'not hit'}"
                if theirs is not None and n not in theirs:
                    # No location begins on the line, as when the instrumentor marks only a
                    # branch's condition, or the compiler moved the reachable's code: the line
                    # data can't say whether its block ran, so the row doesn't count.
                    above = max((m for m in theirs if m < n), default=None)
                    nearest = "none" if above is None else f"{above}, {'hit' if theirs[above] else 'not hit'}"
                    print(
                        f"?    {p.context}/{source}:{n:<4} {message!r:28} run: no location on the line;"
                        f" nearest line above: {nearest}, {local_row}"
                    )
                    continue
                got = "no file" if theirs is None else "hit" if theirs[n] else "not hit"
                match = got == "hit"
                bad += not match
                print(
                    f"{'ok ' if match else 'BAD'}  {p.context}/{source}:{n:<4} {message!r:28} run: {got}, {local_row}"
                )
            if theirs is not None and mine:
                both = sorted(set(mine) & set(theirs))
                local_only = [n for n in both if mine[n] and not theirs[n]]
                run_only = [n for n in both if theirs[n] and not mine[n]]
                print(
                    f"     {p.context}/{source}: {len(both)} lines in both reports;"
                    f" hit only locally: {local_only or 'none'}; hit only in the run: {run_only or 'none'}"
                )
    return 1 if bad else 0


def annotate(a: argparse.Namespace) -> int:
    """Print each instrumented program's sources with, on each line, its local hit count and the
    run's locations that begin there: R for reached, . for not, with -<end line> for a span. To
    read why a location went unreached, compare it with what the program does when it loops
    forever, as it does in a run."""
    local_dir = Path(a.local).resolve()
    run: dict[str, list[tuple[int, int, bool]]] = {}
    for row in sh("snouty", "--json", "runs", "coverage", a.run_id, "--rollup", "none").splitlines():
        module = json.loads(row)
        for f in module["files"]:
            for cls in f["classes"]:
                for fn in cls["functions"]:
                    for loc in fn["locations"]:
                        if f["file"] and loc.get("begin_line"):
                            begin = loc["begin_line"]
                            run.setdefault(f["file"], []).append(
                                (begin, loc.get("end_line") or begin, "first_reached" in loc)
                            )
    for p in PROGRAMS:
        if not p.instrumented:
            continue
        local_path = local_dir / p.context / "lcov.info"
        local = read_lcov(local_path.read_text()) if local_path.exists() else {}
        for source in p.sources:
            mine = lines_of(local, source) or {}
            theirs = [
                loc
                for name, locs in run.items()
                if name == source or name.endswith("/" + source)
                for loc in locs
            ]
            reached = sum(r for _, _, r in theirs)
            print(f"\n{p.context}/{source}: {len(theirs)} locations in the run, {reached} reached")
            for n, text in enumerate((HERE / p.context / source).read_text().splitlines(), 1):
                tags = " ".join(
                    ("R" if r else ".") + (f"-{e}" if e != b else "") for b, e, r in theirs if b == n
                )
                print(f"{n:4} {mine.get(n, ''):>4} | {tags:12} | {text}")
    return 0


def hide(_: argparse.Namespace) -> int:
    """Delete what Docker keeps of the builds: the images, and BuildKit's build history and
    cache, whose records hold each build's args and its Dockerfile with the comments."""

    # `snouty launch` tags each image again under the tenant's registry, such as
    # registry.<tenant>.antithesis.com/shop-ledger, and that copy keeps the same history.
    def ours(repository: str) -> bool:
        return repository.rsplit("/", 1)[-1].startswith(f"{TAG}-")

    images = [
        i
        for i in sh("docker", "images", "--format", "{{.Repository}}:{{.Tag}}").split()
        if ours(i.rsplit(":", 1)[0])
    ]
    if images:
        sh("docker", "rmi", "-f", *images)
    sh("docker", "buildx", "history", "rm", "--all")
    sh("docker", "builder", "prune", "-af")
    left = [i for i in sh("docker", "images", "--format", "{{.Repository}}").split() if ours(i)]
    history = sh("docker", "buildx", "history", "ls", "--format", "{{.Ref}}").split()
    if left or history:
        sys.exit(f"still there: images {left}, build records {history}")
    print(f"deleted {len(images)} images, the build history and the build cache")
    return 0


def export(a: argparse.Namespace) -> int:
    """Copy what a user's checkout would hold: the sources, Dockerfiles without their
    comments, the compose file, and a build script with each image's build args. Leave out this script and the README, which name the
    broken builds."""
    dest = Path(a.dir)
    if dest.exists():
        sys.exit(f"{dest} exists")
    for c in sorted({c.context for c in COMPONENTS}) + ["config"]:
        shutil.copytree(HERE / c, dest / c, ignore=shutil.ignore_patterns("__pycache__"))
    for dockerfile in dest.rglob("Dockerfile"):
        lines = dockerfile.read_text().splitlines(keepends=True)
        dockerfile.write_text("".join(line for line in lines if not line.lstrip().startswith("#")))
    # A checkout holds how each image is built. Without it, every Dockerfile's defaults
    # say the image is built correctly.
    tags = sdk_tags()
    script = ["#!/bin/sh", "set -e", 'cd "$(dirname "$0")"']
    for c in COMPONENTS:
        flags = "".join(f" --build-arg {k}={v}" for k, v in build_args(c.context, c.args, tags).items())
        script.append(f"docker build --platform linux/amd64 -t {image(c)}{flags} {c.context}")
    build_sh = dest / "build.sh"
    build_sh.write_text("\n".join(script) + "\n")
    build_sh.chmod(0o755)
    print(f"exported to {dest}")
    return 0


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(required=True)
    sub.add_parser("build", help="build every image").set_defaults(func=build)
    sub.add_parser("check-local", help="run the local checks on the images").set_defaults(func=check_local)
    run = sub.add_parser("check-run", help="compare a run's modules with the expected ones")
    run.add_argument("run_id")
    run.set_defaults(func=check_run)
    cov = sub.add_parser("coverage-local", help="run each program locally with coverage")
    cov.add_argument("--out", default=str(HERE / "coverage-out"), help="where to write the reports")
    cov.set_defaults(func=coverage_local)
    cmp = sub.add_parser("check-coverage", help="check a run's coverage against the reachables")
    cmp.add_argument("run_id")
    cmp.add_argument("--local", default=str(HERE / "coverage-out"), help="the reports of coverage-local")
    cmp.set_defaults(func=check_coverage)
    ann = sub.add_parser("annotate", help="print the sources with local and run coverage per line")
    ann.add_argument("run_id")
    ann.add_argument("--local", default=str(HERE / "coverage-out"), help="the reports of coverage-local")
    ann.set_defaults(func=annotate)
    sub.add_parser("hide", help="delete the images and their build records").set_defaults(func=hide)
    exp = sub.add_parser("export", help="copy the build files, without the answers, for a blind triage")
    exp.add_argument("dir")
    exp.set_defaults(func=export)
    a = p.parse_args()
    sys.exit(a.func(a))


if __name__ == "__main__":
    main()

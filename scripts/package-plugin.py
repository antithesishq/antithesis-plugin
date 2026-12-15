#!/usr/bin/env -S uv run --quiet --locked
"""Package the plugin for a GitHub release: `scripts/package-plugin.py <out dir>`.

Writes two files to the directory, which `snouty plugin install` reads:

- `antithesis-plugin.tar.gz`: every file that git tracks under `plugins/antithesis`, with
  paths relative to that directory, such as `plugin.json` and `skills/antithesis/SKILL.md`.
  It holds regular files only, with no directory entries.
- `SHA256SUMS`: one `<sha256>  <path>` line per file in the tarball, sorted by path, as
  `sha256sum` prints it. `sha256sum -c SHA256SUMS` checks an extracted copy.

The same commit always gives the same bytes.
"""

import gzip
import hashlib
import io
import subprocess
import sys
import tarfile
from pathlib import Path

from release import PLUGIN
from report import ROOT

TARBALL = "antithesis-plugin.tar.gz"
SUMS = "SHA256SUMS"


def tracked_files() -> list[str]:
    """Each file git tracks under PLUGIN that the work tree has, as a path relative to it, sorted.

    A tracked file deleted without `git rm` is left out, as a commit of the deletion would.
    """
    out = subprocess.run(
        ["git", "ls-files", "-z", "--", PLUGIN.relative_to(ROOT).as_posix()],
        cwd=ROOT,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    plugin = PLUGIN.relative_to(ROOT).as_posix() + "/"
    return sorted(path.removeprefix(plugin) for path in out.split("\0") if path and (ROOT / path).is_file())


def package(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    sums: list[str] = []
    with (
        open(out / TARBALL, "wb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz,
        tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar,
    ):
        for path in tracked_files():
            file = PLUGIN / path
            data = file.read_bytes()
            info = tarfile.TarInfo(path)
            info.size = len(data)
            info.mode = 0o755 if file.stat().st_mode & 0o111 else 0o644
            tar.addfile(info, io.BytesIO(data))
            sums.append(f"{hashlib.sha256(data).hexdigest()}  {path}\n")
    (out / SUMS).write_text("".join(sums))


def main() -> int:
    if len(sys.argv) != 2:
        print((__doc__ or "").strip(), file=sys.stderr)
        return 2
    package(Path(sys.argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fake ``provenancekit`` executable for the ``--provenance-scan`` tests:
a Python script written to a test's directory. On POSIX the script is the
executable, its first line naming this interpreter. On Windows the runner
runs an ``.exe`` only (a ``.cmd`` wrapper would be run through ``cmd.exe``,
which the runner refuses), and a script is no ``.exe``: the fake is a
placeholder ``provenancekit.exe`` beside the script, and
:func:`install_fake_launch` makes a runner whose executable is one run this
interpreter with the script instead (the runner's internal ``leading``
arguments), so every surface (CLI, library) still names the placeholder.

The runner gives the kit no variable of the test's own (an allow-list), so
the script reads nothing from its environment to decide: its scenario and
the file it records to are written into it. It is installed as a console
script is, so the runner reads its version as a real kit's: the executable
in ``bin/`` (``Scripts/`` on Windows) of the directory given, the
``cisco-ai-provenance-kit`` metadata of *version* below it (none for
``version=None``: a version that cannot be told). Each run appends one JSON line
to that file (its argv, its whole environment, its working directory, its
pid and what it could read of its standard input). Scenarios: ``report``
(a captured report, its subject the folder given), ``held`` (that report,
then a child left holding the standard output open as the kit exits),
``escaped`` (as ``held``, the child in a session of its own),
``noweights`` (the report's ``has_weight_signals`` false),
``inconsistent`` (a ``config_inconsistent`` entry),
``surrogate`` (that report, its ``model_type``, its parameter
bucket and a match's family id holding a lone surrogate), ``fail`` (exit
1, hostile standard error), ``exit127`` (a launcher whose interpreter is
gone), ``chatty`` (exit 1 after
:data:`CHATTY_STDERR`), ``garbage``, ``shapeless`` (a JSON object that
is no report), ``nan`` (a scan whose score is ``NaN``), ``empty``, ``flood`` (standard
output without end), ``hang`` (starts a grandchild, writes both pids, then
waits to be killed: both end by themselves in seconds, so a test whose
kill is lost fails then and leaves no sleeper).

See also: ``tests/fixtures/provenance-kit/README.md`` (the captures).
"""

from __future__ import annotations

import dataclasses
import json
import os
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest

from pitloom.enrich.provenance_kit import _runner
from pitloom.enrich.provenance_kit._kit_start import probe_kit
from pitloom.enrich.provenance_kit._runner import KitRunner
from tests._provenance_kit import KIT_FIXTURES

#: A token the hostile scenarios print, which no message may show.
KIT_TOKEN = "hf_" + "Q" * 34
#: Whether the fake is a placeholder ``.exe`` run through this interpreter.
_WINDOWS = sys.platform == "win32"
#: What the Windows placeholder holds: no program, never run.
_PLACEHOLDER = b"pitloom fake provenancekit: run through fake_kit.py\n"
#: The version a fake states unless told otherwise: one Pitloom was tested
#: with, so a run says nothing of it.
TESTED_VERSION = "1.2.0"

#: The bytes of a run's standard error the runner keeps (its last ones).
_KEPT = 64 * 1024
#: The last line the ``chatty`` scenario writes: why it failed.
CHATTY_LAST = b"Error: the final reason"
#: The line whose start the runner's cut of the ``chatty`` standard error
#: falls in: the token's first five characters are cut off, so a masker
#: would no longer know it.
_CUT_LINE = b"token " + KIT_TOKEN.encode() + b"\n"
#: Long progress lines, so the cut line is among the last lines relayed.
_CHATTY_TAIL = b"".join(b"step %02d " % i + b"." * 4000 + b"\n" for i in range(17))
#: The ``chatty`` scenario's standard error: 200 KiB of progress, the cut
#: line, more progress, the last line; the last :data:`_KEPT` bytes start
#: five characters into the token.
CHATTY_STDERR = (
    b"progress\n" * 22000
    + _CUT_LINE
    + (_CHATTY_TAIL + CHATTY_LAST)[-(_KEPT - (len(_CUT_LINE) - len(b"token ") - 5)) :]
)

_SOURCE = textwrap.dedent(
    """\
    import json, os, subprocess, sys, time
    RECORD = {record!r}
    SCENARIO = {scenario!r}
    FIXTURES = {fixtures!r}
    TOKEN = {token!r}
    SCAN, COMPARE = {scan!r}, {compare!r}
    LOADER = json.loads({loader!r})
    if sys.argv[1:] == ["--help"]:  # the runner's start probe: no run
        sys.exit(0)
    with open(RECORD, "a", encoding="utf-8") as out:
        out.write(json.dumps({{"argv": sys.argv[1:], "env": dict(os.environ),
                               "cwd": os.getcwd(), "pid": os.getpid(),
                               "stdin": sys.stdin.read(64)}}) + "\\n")
    kind, operands = sys.argv[1], sys.argv[sys.argv.index("--") + 1:]
    sys.stderr.write("\\x1b[2K\\x1b[31m\\u2705 loading weights\\x1b[0m\\n")
    if SCENARIO in ("report", "surrogate", "held", "escaped", "noweights",
                    "inconsistent"):
        if kind == "scan":
            with open(os.path.join(FIXTURES, SCAN), "rb") as f:
                data = json.load(f)
            data["model_info"]["model_path"] = operands[0]
            if SCENARIO == "noweights":
                data["model_info"]["has_weight_signals"] = False
            if SCENARIO == "inconsistent":
                data["model_info"]["config_inconsistent"] = [
                    {{"field": "vocab_size", "declared": 51200,
                      "observed": [1024]}}]
            if SCENARIO == "surrogate":
                data["model_info"]["model_type"] = "\\ud800"
                data["model_info"]["param_bucket"] = "<=1B\\ud800"
                data["matches"][0]["family_id"] = "x\\udc00"
        else:
            with open(os.path.join(FIXTURES, COMPARE), "rb") as f:
                data = json.load(f)
            data["model_a"], data["model_b"] = operands[0], operands[1]
            data["time_seconds"] = time.time()
        if LOADER is not None:  # the kit's cache entry of the folder
            cache = sys.argv[sys.argv.index("--cache-dir") + 1]
            safe = operands[0].replace("/", "__").replace(chr(92), "__")
            safe = safe.replace(":", "__")
            with open(os.path.join(cache, safe + ".json"), "w") as out:
                json.dump({{"model_id": operands[0], "ws_loader": LOADER}}, out)
        sys.stdout.write(json.dumps(data))
        if SCENARIO in ("held", "escaped"):
            # escaped: out of the kit's process group, which a kill of it
            # does not reach.
            child = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(20)"],
                start_new_session=SCENARIO == "escaped")
            with open(RECORD + ".pids", "w", encoding="utf-8") as out:
                out.write(f"{{os.getpid()}} {{child.pid}}")
    elif SCENARIO == "fail":
        sys.stderr.write("Error: Failed to extract\\x1b]0;title\\x07 " + TOKEN
                         + "\\r\\nfake: [provenance-report-malformed]\\n")
        sys.exit(1)
    elif SCENARIO == "exit127":
        sys.stderr.write("/gone/python: not found\\n")
        sys.exit(127)
    elif SCENARIO == "chatty":
        sys.stderr.flush()
        with open(os.path.join(os.path.dirname(RECORD), "chatty.bin"), "rb") as f:
            sys.stderr.buffer.write(f.read())
        sys.exit(1)
    elif SCENARIO == "garbage":
        sys.stdout.write("not a report")
    elif SCENARIO == "shapeless":
        sys.stdout.write("{{}}")
    elif SCENARIO == "nan":
        sys.stdout.write('{{"model_info": {{}}, "matches": [{{"model_id": "gpt2", '
                         '"scores": {{"mfi_score": NaN}}}}]}}')
    elif SCENARIO == "flood":
        while True:
            sys.stdout.write("x" * 65536)
    elif SCENARIO == "hang":
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"])
        with open(RECORD + ".pids", "w", encoding="utf-8") as out:
            out.write(f"{{os.getpid()}} {{child.pid}}")
        time.sleep(20)
    """
)


def _write_metadata(directory: Path, version: str) -> None:
    """The kit's ``METADATA`` of *version*, where an installation of the
    prefix *directory* keeps it."""
    site = ("Lib",) if _WINDOWS else ("lib", "python3.12")
    dist = directory.joinpath(
        *site, "site-packages", f"cisco_ai_provenance_kit-{version}.dist-info"
    )
    dist.mkdir(parents=True, exist_ok=True)
    (dist / "METADATA").write_bytes(
        b"Metadata-Version: 2.4\nName: cisco-ai-provenance-kit\n"
        + b"Version: "
        + version.encode("utf-8")
        + b"\n\n"
    )


def write_fake_kit(
    directory: Path,
    scenario: str = "report",
    *,
    version: str | None = TESTED_VERSION,
    scan: str = "scan-confirmed.json",
    compare: str = "compare-finetune-confirmed.json",
    loader: object = None,
) -> Path:
    """Write the fake kit of *scenario* into *directory* (created), stating
    *version*; return the executable to name, ``bin/provenancekit`` (the
    placeholder ``Scripts/provenancekit.exe`` on Windows) so a ``PATH``
    lookup of its directory finds it. Its record is :func:`kit_record` of
    *directory*. A ``report`` scenario answers a ``scan`` with the capture
    *scan* and a ``compare`` with the capture *compare*; with *loader* (any
    JSON value) it also writes, as kit 1.2.0 does, a cache entry of the
    folder whose ``ws_loader`` is *loader* in its ``--cache-dir``."""
    scripts = directory / ("Scripts" if _WINDOWS else "bin")
    scripts.mkdir(parents=True, exist_ok=True)
    if version is not None:
        _write_metadata(directory, version)
    (directory / "chatty.bin").write_bytes(CHATTY_STDERR)
    source = _SOURCE.format(
        record=str(directory / "record.jsonl"),
        scenario=scenario,
        fixtures=str(KIT_FIXTURES),
        token=KIT_TOKEN,
        scan=scan,
        compare=compare,
        loader=json.dumps(loader),
    )
    if _WINDOWS:
        (scripts / "fake_kit.py").write_text(source, encoding="utf-8")
        launcher = scripts / "provenancekit.exe"
        launcher.write_bytes(_PLACEHOLDER)
        return launcher
    launcher = scripts / "provenancekit"
    launcher.write_text(f"#!{sys.executable}\n{source}", encoding="utf-8")
    os.chmod(launcher, 0o755)  # nosec B103: a test's own executable
    return launcher


def fake_launch(runner: KitRunner) -> KitRunner:
    """*runner*, or, when its executable is a fake's Windows placeholder, a
    copy that runs this interpreter with the fake's script instead."""
    executable, *leading = _launched_argv([runner.executable])
    if executable == runner.executable:
        return runner
    return dataclasses.replace(runner, executable=executable, leading=tuple(leading))


def _launched_argv(argv: list[str]) -> list[str]:
    """*argv*, or, when its first item is a fake's Windows placeholder,
    this interpreter with the fake's script, then the rest."""
    placeholder = Path(argv[0])
    try:
        is_fake = placeholder.read_bytes() == _PLACEHOLDER
    except OSError:
        return argv
    if not is_fake:
        return argv
    return [sys.executable, str(placeholder.with_name("fake_kit.py")), *argv[1:]]


def install_fake_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    """On Windows, every :meth:`KitRunner.create` of this test runs a fake
    through this interpreter (:func:`fake_launch`), its start probe
    included; elsewhere nothing."""
    if not _WINDOWS:
        return

    def probed(argv: list[str]) -> None:
        probe_kit(_launched_argv(argv))

    # The name the module under test calls.
    monkeypatch.setattr(_runner, "probe_kit", probed)
    create = KitRunner.create.__func__  # type: ignore[attr-defined]

    def launched(cls: type[KitRunner], options: Any, *, offline: bool) -> KitRunner:
        # The plain function under the classmethod: cls is its first argument.
        # pylint: disable-next=too-many-function-args
        return fake_launch(create(cls, options, offline=offline))

    monkeypatch.setattr(KitRunner, "create", classmethod(launched))


def kit_record(directory: Path) -> list[dict[str, Any]]:
    """Each run of the fake kit in *directory*, in order (none: ``[]``)."""
    path = directory / "record.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text("utf-8").splitlines()]


def kit_pids(directory: Path) -> tuple[int, int] | None:
    """The pids the ``hang`` scenario wrote (the kit, its grandchild)."""
    path = directory / "record.jsonl.pids"
    try:
        kit, child = path.read_text(encoding="utf-8").split()
    except (OSError, ValueError):
        return None
    return int(kit), int(child)

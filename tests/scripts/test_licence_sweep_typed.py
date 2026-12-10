# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The trial of the licence sweep harness that runs the typed licence
modules over real elements (``scripts/licence_sweep/_sweep_typed.py``,
``_sweep_typed_report.py``): the statements gathered for a
distribution and for an sdist root, the records, and the trial run
from the command line.

No test reads the distributions installed here: each builds its own.

See also: ``test_licence_sweep_typed_report.py`` (the counts and the
moves between two trees), ``test_licence_sweep_stated.py`` (the trials
on the SBOM records), ``test_licence_sweep.py`` (the corpus, the
runner).
"""

import importlib.metadata
import io
import json
import subprocess  # nosec B404
import sys
import tarfile
import zlib
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from pitloom.assemble.spdx3._deps_license_files import (
    dist_license_files,
    read_dist_info_text,
)
from pitloom.extract._core_metadata import license_from_classifiers
from pitloom.extract._license_conclude import conclude
from pitloom.extract._license_statement import StatementSource, read_statement
from tests.build_and_read_shared import pitloom_subprocess_env

pytestmark = pytest.mark.platform

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
_MIT = (_FIXTURES / "license-texts" / "six-1.17.0-LICENSE").read_bytes()
_MIT_CLASSIFIER = "License :: OSI Approved :: MIT License"
_BSD_CLASSIFIER = "License :: OSI Approved :: BSD License"


def _no_path(text: str, path: Path) -> bool:
    """*text* holds *path* in none of its spellings: native, POSIX, and
    as JSON escapes it (a Windows backslash doubled)."""
    spellings = {str(path), path.as_posix(), json.dumps(str(path))[1:-1]}
    return bool(text) and not any(spelling in text for spelling in spellings)


def _typed(sweep: dict[str, ModuleType]) -> Any:
    """The tree's own functions, as the worker hands them over."""
    return sweep["_sweep_typed"].Typed(
        read_statement,
        StatementSource,
        conclude,
        license_from_classifiers,
        dist_license_files,
        read_dist_info_text,
    )


def _install(site: Path, name: str, headers: list[str], **files: bytes) -> None:
    """A distribution *name* 1.0 under *site*: its Core Metadata
    *headers* and its *files* (path under ``.dist-info``, ``__`` for
    ``/``), each in ``RECORD``; ``b""`` makes a folder of that name,
    which has no text."""
    info = site / f"{name}-1.0.dist-info"
    info.mkdir(parents=True)
    lines = ["Metadata-Version: 2.4", f"Name: {name}", "Version: 1.0", *headers]
    (info / "METADATA").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    record = [f"{info.name}/METADATA,,"]
    for key, raw in files.items():
        path = info / key.replace("__", "/")
        record.append(f"{path.relative_to(site).as_posix()},,")
        path.parent.mkdir(parents=True, exist_ok=True)
        if raw:
            path.write_bytes(raw)
        else:
            path.mkdir()
    (info / "RECORD").write_bytes(("\n".join(record) + "\n").encode("utf-8"))


def _records(
    sweep: dict[str, ModuleType], site: Path, **more: Any
) -> dict[str, dict[str, Any]]:
    typed = sweep["_sweep_typed"]
    dists = list(importlib.metadata.distributions(path=[str(site)]))
    pending = typed.installed_elements(_typed(sweep), dists)
    found = typed.typed_records(_typed(sweep), pending, **more)
    return {record["name"]: record for record in found}


def _said(record: dict[str, Any]) -> list[tuple[str, str, Any]]:
    return [(s["label"], s["outcome"], s["expression"]) for s in record["statements"]]


def test_an_installed_distribution_is_read_statement_by_statement(
    sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    _install(
        tmp_path,
        "agrees",
        [
            "License-Expression: MIT",
            f"Classifier: {_MIT_CLASSIFIER}",
            "License-File: LICENSE",
        ],
        licenses__LICENSE=_MIT,
    )
    # A value that names no licence beside a text: left out, not a conflict.
    # No field lists a file: the licence-named one at the root is read.
    _install(tmp_path, "vague", ["License: BSD"], LICENSE=_MIT)
    _install(tmp_path, "silent", ["License: UNKNOWN"])
    # Listed and recorded, with no text; a file no field names is not read.
    _install(
        tmp_path,
        "gone",
        ["License: MIT", "License-File: LICENSE", "License-File: NOTICE"],
        licenses__LICENSE=_MIT,
        licenses__NOTICE=b"",
        licenses__OTHER=_MIT,
    )
    found = _records(sweep, tmp_path)
    assert list(found) == ["agrees 1.0", "gone 1.0", "silent 1.0", "vague 1.0"]

    agrees = found["agrees 1.0"]
    file = "agrees-1.0.dist-info/licenses/LICENSE"
    assert (agrees["record"], agrees["id"], agrees["kind"]) == (
        "typed",
        "typed:dist:agrees 1.0",
        "dist",
    )
    assert _said(agrees) == [
        ("License-Expression", "id", "MIT"),
        ("classifiers", "id", "MIT"),
        (file, "id", "MIT"),
    ]
    assert agrees["statements"][0]["similarity"] is None
    assert agrees["statements"][2]["similarity"] > 0.9
    assert agrees["conclusion"] == {
        "expression": "MIT",
        "rule": "statements-agree",
        "reason": None,
        "blocked_by": None,
        "left_out": [],
    }

    vague = found["vague 1.0"]
    assert _said(vague)[0] == ("License", "no-match", None)
    assert vague["conclusion"]["expression"] == "MIT"
    assert vague["conclusion"]["rule"] == "sole-statement"
    assert vague["conclusion"]["left_out"] == ["License"]

    assert _said(found["silent 1.0"]) == [("License", "not-read", None)]
    assert found["silent 1.0"]["conclusion"]["reason"] == "no-statement"

    gone = found["gone 1.0"]
    assert [s["label"] for s in gone["statements"]] == [
        "License",
        "gone-1.0.dist-info/licenses/LICENSE",
    ]
    assert gone["no_text"] == ["gone-1.0.dist-info/licenses/NOTICE"]
    # No machine path in a record, however the platform spells or escapes it.
    assert _no_path(json.dumps(found), tmp_path)


def test_elements_are_chosen_before_they_are_read(
    sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    typed = sweep["_sweep_typed"]
    for name in ("a", "b", "c", "d", "e"):
        _install(tmp_path, name, ["License: MIT"])
    # The same release found twice is one element.
    _install(tmp_path / "again", "a", ["License: MIT"])
    paths = [str(tmp_path), str(tmp_path / "again")]
    dists = list(importlib.metadata.distributions(path=paths))
    pending = list(typed.installed_elements(_typed(sweep), dists))
    assert [label for label, _ in pending] == [
        f"typed:dist:{name} 1.0" for name in "abcde"
    ]

    def never() -> None:
        raise AssertionError("read although not wanted")

    guarded = [*pending, ("typed:sdist:x.tar.gz", never)]
    shards = [
        typed.typed_records(_typed(sweep), guarded, ["typed:dist:*"], (index, 2))
        for index in range(2)
    ]
    assert [[r["name"][0] for r in shard] for shard in shards] == [
        ["a", "c", "e"],
        ["b", "d"],
    ]
    only = typed.typed_records(_typed(sweep), guarded, ["typed:dist:[bd] *", "none"])
    assert [r["id"] for r in only] == ["typed:dist:b 1.0", "typed:dist:d 1.0"]


def _sdist(path: Path, **members: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(path, "w:gz") as archive:
        for name, raw in members.items():
            info = tarfile.TarInfo(name.replace("__", "/"))
            info.size = len(raw)
            archive.addfile(info, io.BytesIO(raw))


def _pkg_info(*headers: str) -> bytes:
    lines = ["Metadata-Version: 2.4", "Name: Pkg", "Version: 2.0", *headers]
    return ("\n".join(lines) + "\n").encode("utf-8")


def test_an_sdist_root_is_read_through_its_pkg_info(
    sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    typed = sweep["_sweep_typed"]
    fixtures = tmp_path / "tests" / "fixtures"
    cap = sweep["_sweep_corpus"].MAX_BYTES
    _sdist(
        fixtures / "a" / "pkg-2.0.tar.gz",
        **{
            "pkg-2.0__PKG-INFO": _pkg_info(
                "License: MIT",
                f"Classifier: {_BSD_CLASSIFIER}",
                "License-File: LICENSE",
                "License-File: docs/MISSING",
                "License-File: BIG",
                "License-File: LICENSE",
            ),
            "pkg-2.0__LICENSE": _MIT,
            "pkg-2.0__BIG": b"x" * (cap + 1),
            # Not listed, and a PKG-INFO deeper down: neither is read.
            "pkg-2.0__COPYING": _MIT,
            "pkg-2.0__vendored__PKG-INFO": _pkg_info("License: GPL-2.0-only"),
        },
    )
    _sdist(fixtures / "b" / "bare-1.0.tar.gz", **{"bare-1.0__LICENSE": _MIT})
    hostile = fixtures / "aimodels" / "hostile" / "h-1.0.tar.gz"
    _sdist(hostile, **{"h-1.0__PKG-INFO": _pkg_info("License: MIT")})

    pending = list(typed.sdist_elements(_typed(sweep), tmp_path))
    assert [label for label, _ in pending] == [
        "typed:sdist:a/pkg-2.0.tar.gz",
        "typed:sdist:b/bare-1.0.tar.gz",
    ]
    (record,) = typed.typed_records(_typed(sweep), pending)
    assert (record["id"], record["kind"], record["name"]) == (
        "typed:sdist:a/pkg-2.0.tar.gz",
        "sdist",
        "Pkg 2.0",
    )
    assert _said(record) == [
        ("License", "id", "MIT"),
        ("classifiers", "no-match", None),
        ("LICENSE", "id", "MIT"),
    ]
    assert record["no_text"] == ["docs/MISSING", "BIG"]
    assert record["conclusion"]["expression"] == "MIT"
    assert record["conclusion"]["rule"] == "statements-agree"
    assert record["conclusion"]["left_out"] == ["classifiers"]

    (fixtures / "c").mkdir()
    (fixtures / "c" / "broken-1.0.tar.gz").write_bytes(b"no archive")
    pending = typed.sdist_elements(_typed(sweep), tmp_path)
    with pytest.raises(sweep["_sweep_corpus"].SweepError, match="broken-1.0.tar.gz"):
        typed.typed_records(_typed(sweep), pending)


def _link(path: Path, name: str, target: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(path, "w:gz") as archive:
        info = tarfile.TarInfo(name)
        info.type = tarfile.SYMTYPE
        info.linkname = target
        archive.addfile(info)


def test_an_sdist_whose_pkg_info_is_not_read_is_listed_with_its_reason(
    sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    typed = sweep["_sweep_typed"]
    fixtures = tmp_path / "tests" / "fixtures"
    cap = sweep["_sweep_corpus"].MAX_BYTES
    big = _pkg_info("License: MIT") + b"X-Padding: " + b"x" * cap + b"\n"
    _sdist(fixtures / "a" / "big-1.0.tar.gz", **{"big-1.0__PKG-INFO": big})
    _link(fixtures / "b" / "link-1.0.tar.gz", "link-1.0/PKG-INFO", "../outside")
    _sdist(fixtures / "c" / "ok-1.0.tar.gz", **{"ok-1.0__PKG-INFO": _pkg_info()})
    records = typed.typed_records(
        _typed(sweep), typed.sdist_elements(_typed(sweep), tmp_path)
    )
    skipped = {r["id"]: r["reason"] for r in records if r["record"] == "typed-skipped"}
    assert skipped == {
        "typed:sdist:a/big-1.0.tar.gz": f"PKG-INFO is over the cap of {cap} bytes",
        "typed:sdist:b/link-1.0.tar.gz": "PKG-INFO is a link",
    }
    assert [r["id"] for r in records if r["record"] == "typed"] == [
        "typed:sdist:c/ok-1.0.tar.gz"
    ]


def test_a_corrupt_archive_member_is_a_sweep_error(
    sweep: dict[str, ModuleType],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    typed = sweep["_sweep_typed"]
    _sdist(
        tmp_path / "tests" / "fixtures" / "a" / "bad-1.0.tar.gz",
        **{"bad-1.0__PKG-INFO": _pkg_info()},
    )

    def corrupt(_self: tarfile.TarFile) -> list[tarfile.TarInfo]:
        # What reading a damaged deflate stream raises: no TarError.
        raise zlib.error("Error -3 while decompressing data")

    assert not issubclass(zlib.error, (tarfile.TarError, OSError, EOFError))
    monkeypatch.setattr(tarfile.TarFile, "getmembers", corrupt)
    for read in (
        lambda: typed.typed_records(
            _typed(sweep), typed.sdist_elements(_typed(sweep), tmp_path)
        ),
        lambda: list(sweep["_sweep_corpus"].sdist_files(tmp_path)),
    ):
        with pytest.raises(sweep["_sweep_corpus"].SweepError, match="bad-1.0"):
            read()


def test_a_corrupt_member_of_a_built_text_is_a_sweep_error(
    sweep: dict[str, ModuleType],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    corpus = sweep["_sweep_corpus"]

    def corrupt(_root: Path, _part: str) -> bytes:
        raise zlib.error("Error -3 while decompressing data")

    monkeypatch.setattr(corpus, "_fixture_part", corrupt)
    with pytest.raises(corpus.SweepError, match="cannot read a.tar.gz!m"):
        corpus.build_text(tmp_path, ("a.tar.gz!m",))


def test_distribution_names_are_compared_the_pep_503_way(
    sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    typed = sweep["_sweep_typed"]
    _install(tmp_path / "x", "Foo_Bar", ["License: MIT"])
    _install(tmp_path / "y", "foo.bar", ["License: MIT"])
    paths = [str(tmp_path / "x"), str(tmp_path / "y")]
    dists = list(importlib.metadata.distributions(path=paths))
    pending = list(typed.installed_elements(_typed(sweep), dists))
    assert len(dists) == 2 and len(pending) == 1


def test_a_tree_without_the_new_fields_gives_them_empty(
    sweep: dict[str, ModuleType],
) -> None:
    typed = sweep["_sweep_typed"]
    statement = SimpleNamespace(
        label="License",
        outcome="notice",
        expression=None,
        candidates=("MIT", "X11"),
        similarity=0.123456,
    )
    older = typed.Typed(
        lambda text, source: None if text is None else statement,
        lambda label, path=None: (label, path),
        lambda statements: SimpleNamespace(
            expression=None, rule=None, reason=f"{len(statements)} read"
        ),
        license_from_classifiers,
        dist_license_files,
        read_dist_info_text,
    )
    said = [
        ("License", None, "x"),
        ("License-Expression", None, None),
        ("F", "F", None),
    ]
    record = typed.typed_record(older, "typed:dist:p 1.0", "p 1.0", said)
    assert record["statements"] == [
        {
            "label": "License",
            "outcome": "notice",
            "expression": None,
            "candidates": ["MIT", "X11"],
            "similarity": 0.1235,
        }
    ]
    assert record["no_text"] == ["F"]
    assert record["conclusion"] == {
        "expression": None,
        "rule": None,
        "reason": "1 read",
        "blocked_by": None,
        "left_out": [],
    }


def test_the_trial_runs_from_the_command_line(
    scripts_dir: Path, tmp_path: Path
) -> None:
    repo = scripts_dir.parent
    out = tmp_path / "out"
    # The glob below names a fixture that is there.
    assert list((repo / "tests" / "fixtures").rglob("tomli-*.tar.gz"))
    done = subprocess.run(  # nosec B603
        [
            sys.executable,
            str(scripts_dir / "licence_sweep"),
            *("--base", str(repo), "--head", str(repo), "--out", str(out)),
            *("--only", "typed:sdist:*/tomli-*", "--files", "none", "-j", "2"),
        ],
        env=pitloom_subprocess_env(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=600,
        check=False,
    )
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    # Nothing is unread here; stdout is KEY=VALUE lines only.
    assert b"WARNING: not read" not in done.stderr
    assert all("=" in line for line in done.stdout.decode().splitlines())
    assert b"MOVES=0" in done.stdout
    assert b"TREE=head TYPED=sdist ELEMENTS=1 CONCLUDED=1 SKIPPED=0" in done.stdout
    assert b"TREE=head TYPED=dist ELEMENTS=0 CONCLUDED=0 SKIPPED=0" in done.stdout
    base = (out / "base.jsonl").read_bytes()
    assert base == (out / "head.jsonl").read_bytes()
    assert b"\r" not in base and _no_path(base.decode("ascii"), tmp_path)
    records = [json.loads(line) for line in base.splitlines()]
    assert [r["record"] for r in records] == ["meta", "typed"]
    assert records[1]["id"] == (
        "typed:sdist:real-world-projects/flit/tomli-2.4.1/tomli-2.4.1.tar.gz"
    )
    assert records[1]["name"] == "tomli 2.4.1"
    assert records[1]["conclusion"]["expression"] == "MIT"
    report = json.loads((out / "typed.json").read_bytes())
    assert report["sdist"]["summary"]["head"]["concluded"] == 1
    assert not any(report["sdist"]["moves"].values())
    text = (out / "typed.txt").read_bytes()
    assert b"## The sdist roots" in text and b"\r" not in text

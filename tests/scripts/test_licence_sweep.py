# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence sweep harness (``scripts/licence_sweep``): its corpus and
manifest, the wheels it builds, and one real run that sweeps this tree
against itself: no record moves.

See also: ``test_licence_sweep_records.py`` (the records, the diff and
the counters).
"""

import hashlib
import inspect
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path
from types import ModuleType

import pytest

from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES
from pitloom.extract._license_file_name import _LICENSE_STEMS, _LICENSE_SUFFIXES
from pitloom.extract._license_text_match import (
    _FRAGMENT_COVERAGE,
    _MIN_LICENSE_TEXT_LENGTH,
    read_license_text,
)
from tests.build_and_read_shared import pitloom_subprocess_env

pytestmark = pytest.mark.platform


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("LICENSE", True),
        ("LICENCE.txt", True),
        ("COPYING", True),
        ("NOTICE.txt", True),
        ("LICENSE.APACHE", True),
        ("apache-2.0.LICENSE", True),
        ("dragon4_LICENSE.txt", True),
        ("licenses.json", False),
        ("license.py", False),
        ("UNLICENSED_NOTES", False),
        ("README.md", False),
    ],
)
def test_licence_file_names(
    sweep: dict[str, ModuleType], name: str, expected: bool
) -> None:
    assert sweep["_sweep_corpus"].is_licence_name(name) is expected


def _sdist(path: Path, members: dict[str, bytes]) -> None:
    with tarfile.open(path, "w:gz") as archive:
        for name, raw in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            archive.addfile(info, io.BytesIO(raw))


def _corpus_root(tmp_path: Path) -> Path:
    """A small corpus. Its hostile folder holds a licence file and an
    ``.tar.gz`` that is no archive: opening either fails the test."""
    fixtures = tmp_path / "tests" / "fixtures"
    hostile = fixtures / "aimodels" / "hostile"
    hostile.mkdir(parents=True)
    (hostile / "LICENSE").write_bytes(b"never read")
    (hostile / "h-1.tar.gz").write_bytes(b"never opened")
    (fixtures / "a").mkdir()
    (fixtures / "a" / "LICENSE").write_bytes(b"one\n")
    (fixtures / "a" / "setup.py").write_bytes(b"")
    (fixtures / "a" / "COPYING").write_bytes(b"x" * (1024 * 1024 + 1))
    _sdist(
        fixtures / "a" / "p-1.tar.gz",
        {"p-1/COPYING": b"two\n", "p-1/x.py": b"", "p-1/NOTICE": b"y" * 1_200_000},
    )
    _sdist(fixtures / "p-1.tar.gz", {"p-1/LICENSE": b"three\n"})
    return tmp_path


def test_the_copied_constants_are_pitlooms(sweep: dict[str, ModuleType]) -> None:
    corpus, trials = sweep["_sweep_corpus"], sweep["_sweep_trials"]
    read = inspect.signature(read_license_text)
    assert corpus.MAX_BYTES == LICENSE_FILE_MAX_BYTES
    assert trials.MIN_CHARS == _MIN_LICENSE_TEXT_LENGTH
    assert trials.GATE == read.parameters["threshold"].default
    assert trials.FRAGMENT == _FRAGMENT_COVERAGE
    assert corpus.PROJECT_STEMS == _LICENSE_STEMS
    assert corpus.PROJECT_SUFFIXES == _LICENSE_SUFFIXES
    for name, kind, expected in [
        ("site-packages/p.dist-info/licenses/licence.MD", "dist", True),
        ("site-packages/p.dist-info/licenses/AUTHORS", "dist", False),
        ("site-packages/p.dist-info/NOTICE", "dist", False),
        ("a/p.tar.gz!p-1/COPYING.rst", "sdist", True),
        ("a/p.tar.gz!p-1/vendor/COPYING", "sdist", False),
    ]:
        assert corpus.on_project_route(name, kind) is expected, name


def test_corpus_lists_fixtures_sdists_and_probes_never_the_hostile_folder(
    sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    corpus = sweep["_sweep_corpus"]
    root = _corpus_root(tmp_path)
    probes = {
        "twice": (
            "tests/fixtures/a/LICENSE",
            "literal:x\n",
            "lines:1:1:" + "tests/fixtures/a/LICENSE",
        )
    }
    found = {e.shown: (e, raw) for e, raw in corpus.collect(root, probes)}
    ours = {k: v for k, v in found.items() if v[0].kind != "dist"}
    assert sorted(ours) == [
        "probe/twice",
        "tests/fixtures/a/COPYING",
        "tests/fixtures/a/LICENSE",
        "tests/fixtures/a/p-1.tar.gz!p-1/COPYING",
        "tests/fixtures/a/p-1.tar.gz!p-1/NOTICE",
        "tests/fixtures/p-1.tar.gz!p-1/LICENSE",
    ]
    assert ours["probe/twice"][1] == b"one\nx\none\n"
    # Over the cap: listed with its size and the reason, never read.
    for name, size in (("COPYING", 1_048_577), ("p-1.tar.gz!p-1/NOTICE", 1_200_000)):
        entry, raw = ours[f"tests/fixtures/a/{name}"]
        assert (entry.sha256, entry.size, raw) == ("", size, b"")
        assert entry.skipped == "over the cap of 1048576 bytes"
    lines = corpus.manifest_lines(e for e, _ in ours.values())
    assert corpus.skipped_lines(lines) == [
        "tests/fixtures/a/COPYING: over the cap of 1048576 bytes",
        "tests/fixtures/a/p-1.tar.gz!p-1/NOTICE: over the cap of 1048576 bytes",
    ]
    assert "skipped" not in json.loads(lines[2])
    with pytest.raises(corpus.SweepError, match="over the cap"):
        corpus.build_text(root, ("tests/fixtures/a/COPYING",))
    entry = ours["tests/fixtures/a/LICENSE"][0]
    assert (entry.kind, entry.size, len(entry.sha256)) == ("fixture", 4, 64)
    # The environment's own files are there too, each with its distribution.
    dists = [e for e, _ in found.values() if e.kind == "dist"]
    assert dists and all(e.dist and e.version for e in dists)
    assert all(e.shown.startswith("site-packages/") for e in dists)


@pytest.mark.parametrize(
    "path",
    [
        "tests/fixtures/aimodels/hostile/x.pt",
        "/abs/tests/fixtures/aimodels/hostile",
        "tests/fixtures/AIMODELS/Hostile/x",
        "tests/fixtures/aimodels/hostile/a.tar.gz!a/LICENSE",
        "tests/fixtures/aimodels/gguf/../hostile/x",
        "tests/fixtures/aimodels/hostile/../gguf/x",
    ],
)
def test_hostile_fixtures_are_refused(sweep: dict[str, ModuleType], path: str) -> None:
    corpus = sweep["_sweep_corpus"]
    with pytest.raises(ValueError, match="hostile"):
        corpus.refuse_hostile(path)
    with pytest.raises(corpus.SweepError, match="hostile"):
        corpus.build_text(Path("."), (path,))
    corpus.refuse_hostile("tests/fixtures/aimodels/gguf/hostile.gguf")


def test_targets_skip_the_hostile_folder_and_keep_two_sdists_apart(
    sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    targets = sweep["_sweep_targets"]
    root = _corpus_root(tmp_path / "root")
    fixtures = root / "tests" / "fixtures"
    (fixtures / "projects" / "one").mkdir(parents=True)
    (fixtures / "projects" / "one" / "LICENSE").write_bytes(b"one\n")
    model = fixtures / "aimodels" / "safetensors" / "phi-tiny-random.safetensors"
    model.parent.mkdir()
    model.write_bytes(b"")
    (fixtures / "license-texts").mkdir()
    (fixtures / "license-texts" / "six-1.17.0-LICENSE").write_bytes(b"MIT\n")
    # A folder of a real-world group is a project where it has a manifest.
    for group, name, manifest in (
        ("real-world-extras", "flit/e-1", "pyproject.toml"),
        ("real-world-locks", "uv/k-1", "setup.cfg"),
        ("real-world-locks", "uv/k-2", "setup.py"),
        ("real-world-locks", "uv/notes", "README.md"),
    ):
        folder = fixtures / group / name
        folder.mkdir(parents=True)
        (folder / manifest).write_bytes(b"")
        (folder / "LICENCE").write_bytes(b"one\n")
    (fixtures / "real-world-extras" / "README.md").write_bytes(b"")
    found = targets.prepare(root, tmp_path / "work", cases=())
    assert [t.label for t in found] == [
        "env:installed",
        "extras:flit/e-1",
        "locks:uv/k-1",
        "locks:uv/k-2",
        "model-folder:one-text",
        "project:one",
        "sdist:a/p-1.tar.gz",
        "sdist:p-1.tar.gz",
    ]
    by_label = {t.label: t for t in found}
    assert by_label["sdist:a/p-1.tar.gz"].licence_files == ("COPYING", "NOTICE")
    extras = by_label["extras:flit/e-1"]
    assert (extras.kind, extras.licence_files) == ("project", ("LICENCE",))
    # A working copy, never the fixture itself.
    assert Path(extras.path) == tmp_path / "work" / "real-world-extras/flit/e-1"
    assert (Path(extras.path) / "pyproject.toml").is_file()
    # A fixture that is no archive stops the sweep with its own error.
    (fixtures / "a" / "q-1.tar.gz").write_bytes(b"no archive")
    error = sweep["_sweep_corpus"].SweepError
    with pytest.raises(error, match="q-1.tar.gz"):
        targets.prepare(root, tmp_path / "again", cases=())
    with pytest.raises(error, match="q-1.tar.gz"):
        sweep["_sweep_corpus"].collect(root)


def test_a_worker_of_another_tree_fails_the_run(
    sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    run = sweep["_sweep_run"]
    tree = run.Tree("head", tmp_path / "tree")
    inside = (tmp_path / "tree" / "src").resolve() / "pitloom" / "__init__.py"
    assert run.check_tree(tree, {"pitloom_file": str(inside), "error": None}) == {
        "error": None
    }
    for record in ({"pitloom_file": str(tmp_path / "other" / "x.py")}, {}):
        with pytest.raises(run.SweepError, match="head: pitloom came from"):
            run.check_tree(tree, record)


_CONNECT = """
import socket, subprocess, sys
for attempt in (
    lambda: socket.create_connection(("192.0.2.1", 9)),
    lambda: socket.getaddrinfo("example.invalid", 80),
    lambda: socket.socket().connect(("192.0.2.1", 9)),
    lambda: socket.socket().connect_ex(("192.0.2.1", 9)),
):
    try:
        attempt()
    except OSError as exc:
        assert "NETGUARD" in str(exc), exc
    else:
        raise SystemExit("not blocked")
if len(sys.argv) > 1:
    sys.exit(subprocess.run([sys.executable, "-c", sys.argv[1]]).returncode)
"""


def test_the_network_guard_covers_a_worker_and_the_python_it_starts(
    sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    run = sweep["_sweep_run"]
    log = tmp_path / "attempts.net"
    env = run.child_env(run.Tree("base", tmp_path), log)
    assert env["PYTHONPATH"].split(os.pathsep)[0] == str(tmp_path / "src")
    done = subprocess.run(  # nosec B603
        [sys.executable, "-c", _CONNECT, _CONNECT],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    assert (
        log.read_bytes().split()
        == [
            b"create_connection",
            b"getaddrinfo",
            b"connect",
            b"connect_ex",
        ]
        * 2
    )
    assert done.stderr.count(b"NETGUARD: blocked") == 8


def test_manifest_is_sorted_and_tells_two_corpora_apart(
    sweep: dict[str, ModuleType],
) -> None:
    corpus = sweep["_sweep_corpus"]
    file = corpus.CorpusFile
    old = [file("b", "fixture", "1" * 64, 1), file("a", "dist", "2" * 64, 2, "p", "1")]
    lines = corpus.manifest_lines(old)
    assert lines == corpus.manifest_lines(reversed(old))
    assert json.loads(lines[0]) == {
        "dist": "p",
        "kind": "dist",
        "sha256": "2" * 64,
        "shown": "a",
        "size": 2,
        "version": "1",
    }
    same: dict[str, list[str]] = {"added": [], "removed": [], "changed": []}
    assert corpus.compare_manifests(lines, reversed(lines)) == same
    assert corpus.corpus_digest(lines) == corpus.corpus_digest(reversed(lines))
    kinds = corpus.kind_digests(lines)
    assert {kind: count for kind, (count, _) in kinds.items()} == {
        "dist": 1,
        "fixture": 1,
    }
    assert kinds["dist"][1] == corpus.corpus_digest(lines[:1]) != kinds["fixture"][1]
    new = [file("b", "fixture", "3" * 64, 1), file("c", "sdist", "4" * 64, 4)]
    new.append(file("d", "sdist", "", 9, skipped="over the cap"))
    moved = corpus.compare_manifests(lines, corpus.manifest_lines(new))
    assert moved == {"added": ["c", "d"], "removed": ["a"], "changed": ["b"]}
    assert corpus.corpus_digest(lines) != corpus.corpus_digest(
        corpus.manifest_lines(new)
    )


def test_a_built_wheel_is_the_same_bytes_every_time(
    sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    cases = sweep["_sweep_cases"]
    at_root = cases.Case("r", "", "expression", "MIT", ("literal:text\n",), True)
    under = cases.Case("u", "", "", "", ("literal:text\n",))
    first = cases.write_wheel(tmp_path, at_root, tmp_path / "one").read_bytes()
    second = cases.write_wheel(tmp_path, at_root, tmp_path / "two").read_bytes()
    assert first == second
    wheel_licences = sweep["_sweep_targets"].wheel_licences
    assert wheel_licences(tmp_path / "one" / cases.wheel_name(at_root)) == ("LICENSE",)
    other = cases.write_wheel(tmp_path, under, tmp_path / "one")
    assert wheel_licences(other) == ("licenses/LICENSE",)


def test_a_tree_against_itself_moves_nothing(scripts_dir: Path, tmp_path: Path) -> None:
    repo = scripts_dir.parent
    done = subprocess.run(  # nosec B603
        [
            sys.executable,
            str(scripts_dir / "licence_sweep"),
            *("--base", str(repo), "--head", str(repo), "--out", str(tmp_path / "out")),
            *("--only", "case-*:other-licence", "--files", "probe/tag-*", "-j", "2"),
        ],
        env=pitloom_subprocess_env(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=600,
        check=False,
    )
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    out = tmp_path / "out"
    assert b"MOVES=0" in done.stdout and b"LICENCES_LOST=0" in done.stdout
    assert json.loads((out / "diff.json").read_bytes()) == {}
    base = (out / "base.jsonl").read_bytes()
    assert base == (out / "head.jsonl").read_bytes()
    assert b"\r" not in base and str(tmp_path).encode() not in base
    records = [json.loads(line) for line in base.splitlines()]
    # Non-vacuous: a file, both targets and their licence facts were recorded.
    by_id = {r["id"]: r for r in records}
    project = by_id[
        "case-project:other-licence :: software_Package sweep-case-other-licence 1.0"
    ]
    assert (project["declared"], project["concluded"]) == (["Apache-2.0", "MIT"], [])
    assert len(project["conflicts"]) == 1
    wheel = by_id[
        "case-wheel:other-licence :: software_Package sweep-case-other-licence 1.0"
    ]
    assert (wheel["declared"], wheel["concluded"]) == (["Apache-2.0", "MIT"], [])
    assert len(wheel["conflicts"]) == 1
    assert (
        by_id["probe/tag-over-other-text"]["tag"]["beside_first"]["expression"] == "MIT"
    )
    assert by_id["case-wheel:other-licence"]["licence_files"] == ["licenses/LICENSE"]


def test_paths_of_the_machine_are_masked(sweep: dict[str, ModuleType]) -> None:
    run = sweep["_sweep_run"]
    masks = [("C:\\w", "<work>"), ("C:\\w\\src", "<tree>/src"), ("", "<never>")]
    # A home that is only a root (a container's) would replace every separator.
    masks += [("/", "<home>"), ("D:\\", "<home>"), ("b", "<one>")]
    text = "WARNING: DIR=C:\\w\\src\\a and C:/w/b D:\\z"
    assert run.mask(text, masks) == "WARNING: DIR=<tree>/src\\a and <work>/b D:\\z"
    deep = run.mask_deep({"C:\\w": ["C:\\w\\x", 3, None]}, masks)
    assert deep == {"C:\\w": ["<work>\\x", 3, None]}
    stderr = "INFO: a\nTraceback\n  INFO: b\nERROR: c\r\nWARNING: d"
    assert run.tagged_lines(stderr) == ["INFO: a", "ERROR: c", "WARNING: d"]


def test_the_digest_of_a_document_ignores_the_machine_path(
    sweep: dict[str, ModuleType],
) -> None:
    """Two trees that write one document from two working folders give
    one digest; another document, another; no document, none."""
    digest = sweep["_sweep_run"].sbom_digest
    base = digest('{"p": "/w/base/x"}', [("/w/base", "<work>")])
    head = digest('{"p": "/w/head/x"}', [("/w/head", "<work>")])
    assert base == head == hashlib.sha256(b'{"p": "<work>/x"}').hexdigest()
    assert digest('{"p": "/w/head/y"}', [("/w/head", "<work>")]) != base
    assert digest('{"p": "/w/base/x"}', []) != base
    assert digest(None, [("/w/base", "<work>")]) is None

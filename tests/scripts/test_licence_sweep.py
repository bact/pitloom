# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence sweep harness (``scripts/licence_sweep``): its corpus and
manifest, the wheels it builds, and one real run that sweeps this tree
against itself: no record moves.

See also: ``test_licence_sweep_records.py`` (the records, the diff and
the counters).
"""

import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path
from types import ModuleType

import pytest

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
    fixtures = tmp_path / "tests" / "fixtures"
    hostile = fixtures / "aimodels" / "hostile"
    hostile.mkdir(parents=True)
    (hostile / "LICENSE").write_bytes(b"never read")
    (fixtures / "a").mkdir()
    (fixtures / "a" / "LICENSE").write_bytes(b"one\n")
    (fixtures / "a" / "setup.py").write_bytes(b"")
    _sdist(fixtures / "a" / "p-1.tar.gz", {"p-1/COPYING": b"two\n", "p-1/x.py": b""})
    return tmp_path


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
        "tests/fixtures/a/LICENSE",
        "tests/fixtures/a/p-1.tar.gz!p-1/COPYING",
    ]
    assert ours["probe/twice"][1] == b"one\nx\none\n"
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
    ],
)
def test_hostile_fixtures_are_refused(sweep: dict[str, ModuleType], path: str) -> None:
    corpus = sweep["_sweep_corpus"]
    with pytest.raises(ValueError, match="hostile"):
        corpus.refuse_hostile(path)
    with pytest.raises(ValueError, match="hostile"):
        corpus.build_text(Path("."), (path,))
    corpus.refuse_hostile("tests/fixtures/aimodels/gguf/hostile.gguf")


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
    moved = corpus.compare_manifests(lines, corpus.manifest_lines(new))
    assert moved == {"added": ["c"], "removed": ["a"], "changed": ["b"]}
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
    assert b"MOVES=0" in done.stdout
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
    assert (project["declared"], project["concluded"]) == (["Apache-2.0"], ["MIT"])
    assert len(project["conflicts"]) == 1
    wheel = by_id[
        "case-wheel:other-licence :: software_Package sweep-case-other-licence 1.0"
    ]
    assert (wheel["declared"], wheel["concluded"]) == (["Apache-2.0"], [])
    assert (
        by_id["probe/tag-over-other-text"]["tag"]["beside_first"]["expression"] == "MIT"
    )
    assert by_id["case-wheel:other-licence"]["licence_files"] == ["licenses/LICENSE"]

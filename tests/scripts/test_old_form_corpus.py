# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The probe corpus of old-form input: the files are as their manifest says,
and ``scripts/old_form_corpus`` says why when it cannot make them.

No old release is needed; ``python -m scripts.old_form_corpus --check`` (which
needs the refs) says whether the files are as generated.

See also: tests/scripts/test_old_form_corpus_merge.py (what today's merge does
with each file), ``tests/fixtures/old-forms/README.md``.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pitloom.__main__ import main
from tests._spdx3_validate import use_offline_model
from tests.scripts._old_form_corpus import corpus, forms, load, release

pytestmark = pytest.mark.platform

_MANIFEST = json.loads((corpus.CORPUS / corpus.MANIFEST).read_bytes())
_FILES: dict[str, dict[str, Any]] = _MANIFEST["files"]
#: A path of the machine that made a file.
_HOST_PATH = re.compile(
    rb"/home/|/Users/|/root/|/tmp/|/var/folders/|old-forms-|[A-Z]:\\\\"
)


def _json_files() -> list[Path]:
    return sorted(corpus.CORPUS.rglob("*.json"))


def test_manifest_matches_the_files() -> None:
    held = {p.relative_to(corpus.CORPUS).as_posix() for p in _json_files()}
    assert held == set(_FILES) | {corpus.MANIFEST}
    for path, entry in _FILES.items():
        data = (corpus.CORPUS / path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == entry["sha256"], path
        assert entry["ref"] in corpus.REFS.values(), path
        assert entry["command"], path
        assert b"\r" not in data, path
        assert not _HOST_PATH.search(data), path
    assert sum(p.stat().st_size for p in _json_files()) < 200_000


@pytest.mark.parametrize("path", sorted(_FILES))
def test_listed_forms_occur(path: str) -> None:
    assert sorted(forms(load(path))) == _FILES[path]["forms"]


def test_the_corpus_holds_every_form_it_is_for() -> None:
    assert {form for entry in _FILES.values() for form in entry["forms"]} >= {
        *("fields/1", "fields/2", "legacy-map", "typed-claim", "conflict/1"),
        *("enrichment/1", "artifact-metadata/2", "unification/1", "unification/2"),
        *("caller-entry", "comment-line", "not-measured-entry", "generated-name"),
        *("credential-in-line", "credential-in-statement"),
    }


@pytest.mark.parametrize("name", sorted(corpus.HAND))
def test_hand_files_are_the_script_edit_of_their_base(name: str) -> None:
    hand = corpus.HAND[name]
    base = (corpus.CORPUS / f"{hand.base}.spdx3.json").read_bytes()
    made = hand.make(base)
    assert made != base
    assert made == (corpus.CORPUS / f"hand/{name}.spdx3.json").read_bytes()


def test_fragment_validate_accepts_the_corpus(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("spdx3_validate")
    use_offline_model(monkeypatch)
    paths = [str(corpus.CORPUS / path) for path in sorted(_FILES)]
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "validate", "--no-merge", *paths]
    )

    assert main() == 0
    out, err = capsys.readouterr()
    assert out.count("STATUS=valid") == len(_FILES)
    assert not [line for line in err.splitlines() if not line.startswith("INFO: ")]


def test_stale_names_changed_added_and_missing_files(tmp_path: Path) -> None:
    (tmp_path / "same.json").write_bytes(b"{}")
    (tmp_path / "changed.json").write_bytes(b"{}\r\n")
    (tmp_path / "extra.json").write_bytes(b"{}")
    made = {"same.json": b"{}", "changed.json": b"{}\n", "missing.json": b"{}"}

    assert corpus.stale(made, tmp_path) == [
        "changed.json",
        "extra.json",
        "missing.json",
    ]


def _no_git(args: list[str], **_: Any) -> Any:
    raise FileNotFoundError(2, "No such file or directory", args[0])


def _slow_git(args: list[str], **_: Any) -> Any:
    raise subprocess.TimeoutExpired(args[0], 600)


def _no_archive(args: list[str], **_: Any) -> Any:
    failed = "archive" in args
    return subprocess.CompletedProcess(args, int(failed), b"", b"fatal: bad object\n")


@pytest.mark.parametrize(
    ("run", "said"),
    [
        (_no_git, "git cat-file did not run"),
        (_slow_git, "git cat-file did not run"),
        (_no_archive, "git archive of v0.25.2 failed: fatal: bad object"),
    ],
    ids=["no-git", "timeout", "archive"],
)
def test_check_says_one_line_when_it_cannot_run(
    run: Any,
    said: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(release, "run", run)

    assert corpus.main(["--check"]) == 2
    err = capsys.readouterr().err
    assert err.startswith(f"ERROR: {said}")
    assert err.count("\n") == 1


def test_check_says_a_ref_is_not_in_the_clone(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    monkeypatch.setattr(corpus, "REFS", {"v0.25.2": "no-such-ref"})

    assert corpus.main(["--check"]) == 2
    assert "ref no-such-ref is not in this clone" in capsys.readouterr().err


def test_git_is_not_redirected_by_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, str] = {}

    def record(args: list[str], env: dict[str, str], **_: Any) -> Any:
        seen.update(env)
        return subprocess.CompletedProcess(args, 1, b"", b"")

    monkeypatch.setattr(release, "run", record)
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.setenv(name, "elsewhere")

    assert corpus.main(["--check"]) == 2
    assert seen
    assert not {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"} & set(seen)

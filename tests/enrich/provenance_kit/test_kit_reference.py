# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What identifies the Model Provenance Kit's reference set (a claim's
``Reference``): the archive the installed weight fingerprints declare, the
measured catalogue of a database the user names, and nothing for the kit's
own database (its version identifies it) or for anything that cannot be
read: never a guess, never an error.

See also: :mod:`tests.enrich.provenance_kit.test_kit_version` (where the
kit's installation is found).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import hashlib
import os
import threading
from pathlib import Path

import pytest

from pitloom.enrich.provenance_kit import _kit_reference
from pitloom.enrich.provenance_kit._kit_reference import reference_set
from pitloom.enrich.provenance_kit._kit_version import kit_version
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform  # paths of an installation

_SHA = "ab" * 32
_URL = (
    "https://huggingface.co/datasets/cisco-ai/model-provenance-kit/resolve/main/"
    "deep-signals-v2.zip"
)
_MARKER = f"installed_from={_URL}\nsha256={_SHA}\n"
_MANIFEST = b'{"families": []}\n'


def _kit(tmp_path: Path) -> tuple[str, Path]:
    """A kit's executable in a virtual environment, and its own database."""
    script = tmp_path / "venv" / "bin" / "provenancekit"
    script.parent.mkdir(parents=True)
    script.write_bytes(b"#!/x/python\n")
    site = tmp_path / "venv" / "lib" / "python3.12" / "site-packages"
    return str(script), site / "provenancekit" / "data" / "database"


def _fill(database: Path, marker: str | None, manifest: bytes | None) -> None:
    (database / "features" / "deep-signals").mkdir(parents=True)
    (database / "catalog").mkdir()
    if marker is not None:
        marker_file = database / "features" / "deep-signals" / ".deep-signals-installed"
        marker_file.write_bytes(marker.encode("utf-8"))
    if manifest is not None:
        (database / "catalog" / "manifest.json").write_bytes(manifest)


@pytest.mark.parametrize(
    ("marker", "expected"),
    [
        (_MARKER, f"deep-signals-v2 sha256:{_SHA}"),
        # The first statement of a key stands; other lines say nothing.
        (f"# note\n{_MARKER}sha256={'cd' * 32}\n", f"deep-signals-v2 sha256:{_SHA}"),
        (
            f"installed_from={_URL}/\nsha256={_SHA.upper()}\n",
            f"deep-signals-v2 sha256:{_SHA}",
        ),
        (
            f"installed_from=file:///x/local-set\nsha256={_SHA}\n",
            f"local-set sha256:{_SHA}",
        ),
        (None, None),  # the kit's own catalogue: its version identifies it
        ("", None),
        (f"installed_from={_URL}\n", None),  # only the name
        (f"sha256={_SHA}\n", None),  # only the digest
        (f"installed_from={_URL}\nsha256={_SHA[:-1]}\n", None),
        (f"installed_from=https://h/a|b\\n.zip\nsha256={_SHA}\n", None),
        (f"installed_from=https://h/{'n' * 80}.zip\nsha256={_SHA}\n", None),
    ],
    ids=[
        "marker",
        "first-wins",
        "trailing-slash-upper-hex",
        "other-name",
        "no-marker",
        "empty",
        "no-digest",
        "no-name",
        "short-digest",
        "hostile-name",
        "overlong-name",
    ],
)
def test_the_kit_s_own_database(
    tmp_path: Path, marker: str | None, expected: str | None
) -> None:
    kit, database = _kit(tmp_path)
    _fill(database, marker, _MANIFEST)
    assert reference_set(kit, {}) == expected


@pytest.mark.parametrize(
    ("marker", "manifest", "expected"),
    [
        (_MARKER, _MANIFEST, f"deep-signals-v2 sha256:{_SHA}"),
        (None, _MANIFEST, "catalog sha256:" + hashlib.sha256(_MANIFEST).hexdigest()),
        (
            "not a marker",
            _MANIFEST,
            "catalog sha256:" + hashlib.sha256(_MANIFEST).hexdigest(),
        ),
        (None, None, None),
    ],
    ids=["marker", "measured-catalogue", "bad-marker", "nothing"],
)
def test_a_database_the_user_names(
    tmp_path: Path, marker: str | None, manifest: bytes | None, expected: str | None
) -> None:
    """Named by PROVENANCEKIT_DB_ROOT: the kit's own is not looked at."""
    kit, own = _kit(tmp_path)
    _fill(own, f"installed_from=https://h/own.zip\nsha256={_SHA}\n", _MANIFEST)
    named = tmp_path / "db"
    _fill(named, marker, manifest)
    source = {"PROVENANCEKIT_DB_ROOT": str(named)}
    assert reference_set(kit, source) == expected


def test_the_environment_of_the_process_is_the_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kit, own = _kit(tmp_path)
    _fill(own, None, _MANIFEST)
    named = tmp_path / "db"
    _fill(named, _MARKER, None)
    monkeypatch.setenv("PROVENANCEKIT_DB_ROOT", str(named))
    assert reference_set(kit) == f"deep-signals-v2 sha256:{_SHA}"
    monkeypatch.setenv("PROVENANCEKIT_DB_ROOT", "")  # empty: not named
    assert reference_set(kit) is None


def test_nothing_is_told_of_what_cannot_be_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kit, own = _kit(tmp_path)
    assert reference_set(kit, {}) is None  # no database at all
    assert reference_set(str(tmp_path / "absent"), {}) is None
    # A marker and a manifest that are directories: open fails on every OS.
    named = tmp_path / "db"
    (named / "features" / "deep-signals" / ".deep-signals-installed").mkdir(
        parents=True
    )
    (named / "catalog" / "manifest.json").mkdir(parents=True)
    assert reference_set(kit, {"PROVENANCEKIT_DB_ROOT": str(named)}) is None
    # A manifest over the cap is not measured.
    big = tmp_path / "big"
    _fill(big, None, b"x" * 100)
    monkeypatch.setattr(_kit_reference, "_MANIFEST_BYTES", 99)
    assert reference_set(kit, {"PROVENANCEKIT_DB_ROOT": str(big)}) is None
    assert not own.exists()


def test_two_installations_behind_one_executable_name_no_database(
    tmp_path: Path,
) -> None:
    kit, own = _kit(tmp_path)
    _fill(own, _MARKER, _MANIFEST)
    other = tmp_path / "venv" / "lib" / "python3.13" / "site-packages"
    _fill(other / "provenancekit" / "data" / "database", _MARKER, _MANIFEST)
    assert reference_set(kit, {}) is None


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symbolic links here")
def test_one_installation_reached_by_two_spellings_is_one(tmp_path: Path) -> None:
    """``lib64`` a link to ``lib``, as a virtual environment has it on some
    systems: one database, so its identity is told."""
    kit, own = _kit(tmp_path)
    _fill(own, _MARKER, _MANIFEST)
    (tmp_path / "venv" / "lib64").symlink_to(tmp_path / "venv" / "lib")
    assert reference_set(kit, {}) == f"deep-signals-v2 sha256:{_SHA}"
    assert kit_version(kit) is None  # no metadata: still none


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFOs are POSIX")
@pytest.mark.parametrize("which", ["marker", "manifest"])
def test_a_fifo_is_never_waited_on(tmp_path: Path, which: str) -> None:
    """A marker or a manifest that is a FIFO with no writer gives no
    identity at once; an open of it that waited is released by this test
    (so a regression fails, never hangs)."""
    kit, _own = _kit(tmp_path)
    named = tmp_path / "db"
    _fill(named, None, None)
    fifo = (
        named / "features" / "deep-signals" / ".deep-signals-installed"
        if which == "marker"
        else named / "catalog" / "manifest.json"
    )
    os.mkfifo(fifo)
    found: list[str | None] = []
    reader = threading.Thread(
        target=lambda: found.append(
            reference_set(kit, {"PROVENANCEKIT_DB_ROOT": str(named)})
        ),
        daemon=True,
    )
    reader.start()
    reader.join(10)
    waited = reader.is_alive()
    if waited:
        with open(fifo, "wb"):  # the writer the read waits for
            pass
        reader.join(10)
    assert not waited, "the read waited for a writer"
    assert found == [None]

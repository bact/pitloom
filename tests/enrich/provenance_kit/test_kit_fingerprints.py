# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether the Model Provenance Kit's database holds a weight fingerprint a
scan can compare with, and what a scan is recorded as by it.

See also: :mod:`tests.enrich.provenance_kit.test_kit_reference` (the
identity of the reference set) and
:mod:`tests.enrich.provenance_kit.test_enricher_no_reference` (the reason).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import ProvenanceKitEnricher, _kit_reference
from pitloom.enrich.provenance_kit._kit_reference import holds_fingerprints
from pitloom.enrich.provenance_kit._runner import KitRunner, RunResult
from tests._fake_kit import TESTED_VERSION, install_fake_launch, write_fake_kit
from tests._kit_enrich import kit_model
from tests._provenance_kit import make_hf_folder
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform  # paths of an installation

_VARIABLE = "PROVENANCEKIT_DB_ROOT"
_FINGERPRINT = "features/deep-signals/by-family/o--f/m_deep-signals.parquet"


def _write(database: Path, *names: str) -> Path:
    """A database as the kit ships it (a catalogue and base features) in
    *database*, with the files *names* too."""
    for name in (
        "catalog/manifest.json",
        "features/base/by-family/o--f/m.json",
        *names,
    ):
        path = database / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"{}")
    return database


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        ((), False),
        ((_FINGERPRINT,), True),
        ((_FINGERPRINT.upper(),), True),
        # The marker of a download says nothing of the files.
        (("features/deep-signals/.deep-signals-installed",), False),
    ],
    ids=["as-shipped", "downloaded", "upper-case", "marker-only"],
)
def test_the_files_of_the_database_tell(
    tmp_path: Path, names: tuple[str, ...], expected: bool
) -> None:
    database = _write(tmp_path / "db", *names)
    assert holds_fingerprints("kit", {_VARIABLE: str(database)}) is expected


def test_the_kit_s_own_database_is_the_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(_VARIABLE, raising=False)
    kit = tmp_path / "venv" / "bin" / "provenancekit"
    kit.parent.mkdir(parents=True)
    kit.write_bytes(b"#!/x/python\n")
    assert holds_fingerprints(str(kit)) is None  # no database found
    site = tmp_path / "venv" / "lib" / "python3.12" / "site-packages"
    _write(site / "provenancekit" / "data" / "database")
    assert holds_fingerprints(str(kit)) is False
    monkeypatch.setenv(_VARIABLE, str(_write(tmp_path / "db", _FINGERPRINT)))
    assert holds_fingerprints(str(kit)) is True


def test_a_database_that_cannot_be_listed_whole_is_not_known(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = {_VARIABLE: str(tmp_path / "db")}
    assert holds_fingerprints("kit", source) is None  # no such directory
    _write(tmp_path / "db")  # 7 names, two of them files
    monkeypatch.setattr(_kit_reference, "_MAX_NAMES", 7)
    assert holds_fingerprints("kit", source) is False
    monkeypatch.setattr(_kit_reference, "_MAX_NAMES", 6)
    assert holds_fingerprints("kit", source) is None


def test_a_directory_that_cannot_be_listed_is_not_known(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One below the root: the rest is listed, and may lack the fingerprints."""
    database = _write(tmp_path / "db", "features/deep-signals/x.json")
    source = {_VARIABLE: str(database)}
    assert holds_fingerprints("kit", source) is False
    real = os.scandir

    def scandir(path: str) -> Any:
        if os.path.basename(path) == "deep-signals":
            raise PermissionError(13, "Permission denied", path)
        return real(path)

    # ``os.walk`` looks the name up in its own module.
    monkeypatch.setattr(os, "scandir", scandir)
    known = holds_fingerprints("kit", source)
    monkeypatch.undo()
    assert known is None


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symbolic links here")
def test_a_linked_directory_is_not_known(tmp_path: Path) -> None:
    elsewhere = _write(tmp_path / "elsewhere", _FINGERPRINT)
    database = _write(tmp_path / "db")
    (database / "features" / "deep-signals").symlink_to(
        elsewhere / "features" / "deep-signals", target_is_directory=True
    )
    assert holds_fingerprints("kit", {_VARIABLE: str(database)}) is None


@pytest.mark.parametrize(
    ("before", "during", "version", "reason"),
    [
        ((), (), TESTED_VERSION, "no-reference"),
        ((_FINGERPRINT,), (), TESTED_VERSION, "no-match"),
        # A download that ends while the scan runs: looked at after it.
        ((), (_FINGERPRINT,), TESTED_VERSION, "no-match"),
        # A kit not tested may keep its fingerprints another way.
        ((), (), "99.0", "no-match"),
    ],
    ids=["as-shipped", "downloaded", "downloaded-meanwhile", "kit-not-tested"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_scan_of_each_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    before: tuple[str, ...],
    during: tuple[str, ...],
    version: str,
    reason: str,
) -> None:
    """A run, from the kit's executable to the outcome recorded."""
    install_fake_launch(monkeypatch)
    monkeypatch.setenv(_VARIABLE, str(_write(tmp_path / "db", *before)))
    kit = write_fake_kit(
        tmp_path / "kit", scan="scan-metadata-only.json", version=version
    )
    options = ProvenanceScanOptions(command=str(kit))
    folder = make_hf_folder(tmp_path / "ft")
    model: AiModelMetadata = kit_model()
    model.format_info.physical_path = str(folder / "model.safetensors")
    runner = KitRunner.create(options, offline=False)
    run = runner.results_for

    def results_for(*args: Any) -> list[RunResult]:
        results = run(*args)
        _write(tmp_path / "db", *during)
        return results

    monkeypatch.setattr(runner, "results_for", results_for)
    assert model.format_info.file_name and not model.source_outcome
    ProvenanceKitEnricher(runner).enrich(model, model_dir=folder)
    assert [outcome.reason for outcome in model.source_outcome] == [reason]

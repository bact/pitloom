# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The resolver of an SBOM target (:mod:`pitloom.extract.model_target`) on
the formats recognised but not read: a named file by its content and name,
and a folder, where the one model of a format Pitloom reads wins.

See also: tests/extract/test_model_target.py (the rule, every read format)
and tests/_model_fixtures.py (one fixture per format).
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract.model_target import (
    ModelFile,
    is_model_file_target,
    model_files_in,
    named_model_file,
    resolve_sbom_target,
)
from tests._model_fixtures import (
    UNREAD_FIXTURES,
    UNREAD_FORMATS,
    UNREAD_NEEDS_NAME,
    fixture_path,
    unread_files,
)

pytestmark = pytest.mark.platform  # as test_model_target.py: copied files


def _copy_unread(fmt: AiModelFormat, folder: Path) -> Path:
    """The files of the unread format *fmt*'s fixture copied into *folder*;
    its model file."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, source in unread_files(fmt).items():
        shutil.copyfile(source, folder / name)
    return folder / Path(UNREAD_FIXTURES[fmt]).name


@pytest.mark.parametrize("fmt", UNREAD_FORMATS, ids=str)
def test_an_unread_format_is_sniffed_by_content_and_name(
    fmt: AiModelFormat, tmp_path: Path
) -> None:
    path = _copy_unread(fmt, tmp_path)
    assert named_model_file(path, "m") == ModelFile(path, "m", fmt)
    assert is_model_file_target(path)
    renamed = tmp_path / "x.dat"
    shutil.copyfile(path, renamed)
    found = named_model_file(renamed, "x.dat")
    assert (found is None) is (fmt in UNREAD_NEEDS_NAME)
    assert is_model_file_target(renamed) is (found is not None)


@pytest.mark.parametrize("fmt", UNREAD_FORMATS, ids=str)
@pytest.mark.parametrize(
    ("config", "named"),
    [(None, True), (b'{"theme": "dark"}', True), (b'{"model_type": "bert"}', False)],
    ids=["no-config", "app-config", "model-config"],
)
def test_a_folder_finds_an_unread_format_and_its_one_read_model_wins(
    fmt: AiModelFormat,
    config: bytes | None,
    named: bool,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A folder target finds a format recognised but not read, as a scan
    does; beside the folder's one model file of a format Pitloom reads,
    that file is the target, as before the tier (ruling 2026-11-29 after
    review), and the other is named in one ``INFO:`` unless a Hugging Face
    ``config.json`` makes the two one model
    (tests/extract/model_grouping/test_model_grouping_surfaces.py)."""
    path = _copy_unread(fmt, tmp_path)
    assert named_model_file(path, path.name) == ModelFile(path, path.name, fmt)
    assert model_files_in(tmp_path) == [ModelFile(path, path.name, fmt)]
    assert resolve_sbom_target(tmp_path, subject="here").model == ModelFile(
        path, path.name, fmt
    )
    safetensors = fixture_path(AiModelFormat.SAFETENSORS)
    shutil.copyfile(safetensors, tmp_path / safetensors.name)
    if config is not None:
        (tmp_path / "config.json").write_bytes(config)
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        target = resolve_sbom_target(tmp_path, subject="here").model
    assert target == ModelFile(
        tmp_path / safetensors.name, safetensors.name, AiModelFormat.SAFETENSORS
    )
    unlisted = [
        r.getMessage() for r in caplog.records if "no part of" in r.getMessage()
    ]
    assert unlisted == (
        [
            f"FILE={safetensors.name}: the one AI model file of a format Pitloom "
            f"reads in its directory; 1 other model(s) there, recognised but not "
            f"read ({path.name}), are no part of its model and not listed"
        ]
        if named
        else []
    )

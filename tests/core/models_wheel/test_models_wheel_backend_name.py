# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The build backend a file discovery line names: as declared.

See also: tests/core/models_wheel/test_models_wheel_dispatch.py (the choice).
"""

import logging
from pathlib import Path
from unittest.mock import patch

import pytest

from pitloom.core.build_options import BuildOptions
from pitloom.core.models import get_wheel_files


@pytest.mark.parametrize("allow", [False, True], ids=["static", "build"])
def test_the_line_names_the_backend_as_declared(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, allow: bool
) -> None:
    """Not its first part in lower case, the key a discoverer is found by."""
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = []\nbuild-backend = "Acme_Build.api:hooks"\n',
        encoding="utf-8",
    )
    with (
        patch(
            "pitloom.core._models_wheel_build_and_read.build_and_read_wheel",
            return_value=None,
        ),
        caplog.at_level(logging.WARNING),
    ):
        get_wheel_files(tmp_path, build_options=BuildOptions(allow=allow))
    lines = [r.getMessage() for r in caplog.records]
    assert len(lines) == 1 + allow
    assert all("Acme_Build.api:hooks" in line for line in lines)


def test_a_registered_backend_whose_discovery_failed_is_named_as_declared(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[build-system]\nrequires = []\n"
        'build-backend = "Poetry.core.masonry.api"\n'
        '[project]\nname = "demo"\nversion = "1"\n',
        encoding="utf-8",
    )
    with (
        patch(
            "pitloom.core._models_wheel_build_and_read.build_and_read_wheel",
            return_value=None,
        ),
        patch("pitloom.core._models_wheel_poetry.discover", return_value=None),
        caplog.at_level(logging.WARNING),
    ):
        get_wheel_files(tmp_path, build_options=BuildOptions(allow=True))
    (line,) = [m for m in caplog.messages if "static discovery failed" in m]
    assert "Poetry.core.masonry.api" in line

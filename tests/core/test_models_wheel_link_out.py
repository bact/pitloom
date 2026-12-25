# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A packaged file that is a link out of the project is not read as a model
or as a file beside one, whichever build backend lists it.

See also: tests/extract/model_directory/test_model_link_confinement.py.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pitloom import __main__
from tests._symlink import CAN_SYMLINK
from tests._wheel_models import safetensors_bytes

pytestmark = [
    pytest.mark.platform,
    pytest.mark.skipif(not CAN_SYMLINK, reason="no symlink privilege"),
]

_BACKENDS = {
    "setuptools": """
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"
[tool.setuptools.package-data]
"*" = ["*"]
""",
    "hatchling": """
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
""",
    "flit": """
[build-system]
requires = ["flit_core"]
build-backend = "flit_core.buildapi"
""",
    "pdm": """
[build-system]
requires = ["pdm-backend"]
build-backend = "pdm.backend"
""",
}


@pytest.mark.parametrize("linked", ["config.json", "b.safetensors"])
@pytest.mark.parametrize("backend", _BACKENDS)
def test_a_packaged_link_out_is_not_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    backend: str,
    linked: str,
) -> None:
    package = tmp_path / "project" / "src" / "demo"
    package.mkdir(parents=True)
    (package / "__init__.py").write_bytes(b'"""Demo."""\n')
    (package / "a.safetensors").write_bytes(safetensors_bytes())
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    if linked == "config.json":
        (outside / linked).write_bytes(b'{"model_type": "OUTSIDE"}')
    else:
        (outside / linked).write_bytes(
            safetensors_bytes(metadata={"license": "OUTSIDE"})
        )
    (package / linked).symlink_to(outside / linked)
    pyproject = tmp_path / "project" / "pyproject.toml"
    pyproject.write_text(
        '[project]\nname = "demo"\nversion = "1"\ndescription = "x"\n'
        + _BACKENDS[backend],
        encoding="utf-8",
    )
    output = tmp_path / "o.json"
    monkeypatch.setattr(
        "sys.argv",
        ["loom", "project", str(pyproject.parent), "-o", str(output)],
    )
    assert __main__.main() == 0
    text = output.read_text(encoding="utf-8")
    assert "OUTSIDE" not in text
    names = {e.get("name") for e in json.loads(text)["@graph"]}
    assert "a" in names or "demo/a.safetensors" in names  # the model beside it is read
    err = capsys.readouterr().err
    assert err.count("[file-unreadable/outside-model]") == 1

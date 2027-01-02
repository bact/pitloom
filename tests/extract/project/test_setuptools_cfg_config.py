# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for [tool:pitloom] configuration parsing from setup.cfg.

See also:
- :mod:`tests.extract.project.test_setuptools_cfg`
  for core metadata extraction from setup.cfg.
- :mod:`tests.extract.project.test_setuptools_py` for setup.py extraction.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from pitloom.core.config import FragmentConfig
from pitloom.core.content_type_config import ContentTypeOverride
from pitloom.core.creation import Creator
from pitloom.extract.project.setuptools import read_setup_cfg
from pitloom.extract.project.setuptools_cfg import setup_cfg_has_config
from pitloom.messages import code_of


def test_read_setup_cfg_pitloom_config() -> None:
    """Reads [tool:pitloom] settings into PitloomConfig."""
    content = """
[metadata]
name = pkg
version = 1.0

[tool:pitloom]
pretty = true
sbom-basename = my-sbom
creator-name = Test Creator
creator-email = test@example.com
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_text(content)
        _, config = read_setup_cfg(Path(d))
    assert config.pretty is True
    assert config.sbom_basename == "my-sbom"
    assert config.creators == [Creator(name="Test Creator", email="test@example.com")]


def test_read_setup_cfg_pitloom_config_creation_section() -> None:
    """Reads [tool:pitloom:creation] sub-section into PitloomConfig."""
    content = """
[metadata]
name = pkg
version = 1.0

[tool:pitloom:creation]
creator-name = Sub Creator
creation-datetime = 2026-01-01T00:00:00+00:00
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_text(content)
        _, config = read_setup_cfg(Path(d))
    assert config.creators == [Creator(name="Sub Creator")]
    assert config.creation_datetime == "2026-01-01T00:00:00+00:00"


def test_read_setup_cfg_pitloom_config_modern_sections() -> None:
    """Reads [tool:pitloom:fragment], [tool:pitloom:provenance], etc."""
    content = """
[metadata]
name = pkg
version = 1.0

[tool:pitloom]
fragments =
    abc.json
    def.json
describe-relationship = false

[tool:pitloom:fragment]
files =
    xyz.json

[tool:pitloom:provenance]
format = both
detail = minimal

[tool:pitloom:content-type]
enabled = true

[tool:pitloom:content-type:override]
"*.myext" = "application/x-myext"
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_text(content)
        _, config = read_setup_cfg(Path(d))

    assert config.fragments == [FragmentConfig(path="xyz.json")]
    assert config.provenance_format == "both"
    assert config.provenance_detail == "minimal"
    assert config.content_type_enabled is True
    assert config.content_type_overrides == (
        ContentTypeOverride(pattern='"*.myext"', content_type='"application/x-myext"'),
    )
    assert config.describe_relationship is False


def test_read_setup_cfg_no_creation_tool_suppresses_tools() -> None:
    """``[tool:pitloom:creation] no-creation-tool = true`` maps to ``tools == []``."""
    content = """
[metadata]
name = pkg
version = 1.0

[tool:pitloom:creation]
no-creation-tool = true
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_text(content)
        _, config = read_setup_cfg(Path(d))
    assert config.tools == []


def test_read_setup_cfg_no_creation_tool_overrides_explicit_tool_name() -> None:
    """``no-creation-tool = true`` forces ``tools == []`` even with creation-tool."""
    content = """
[metadata]
name = pkg
version = 1.0

[tool:pitloom]
creation-tool = MyWrapper
no_creation_tool = yes
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_text(content)
        _, config = read_setup_cfg(Path(d))
    assert config.tools == []


@pytest.mark.parametrize("value", ["maybe", ""])
def test_read_setup_cfg_no_creation_tool_invalid_value_raises(value: str) -> None:
    """An unparsable or empty top-level ``no-creation-tool`` fails as the
    ``[tool:pitloom:creation]`` spelling does, not silently ignored."""
    content = f"""
[metadata]
name = pkg
version = 1.0

[tool:pitloom]
no-creation-tool = {value}
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_text(content)
        with pytest.raises(
            ValueError,
            match=r"^FILE=.*setup\.cfg: \[tool:pitloom:creation\] no-creation-tool: "
            r"must be true or false, got a string",
        ) as exc_info:
            read_setup_cfg(Path(d))
    assert code_of(exc_info.value) == "config-invalid"


def test_read_setup_cfg_no_pitloom_section_returns_defaults() -> None:
    """Returns default PitloomConfig when [tool:pitloom] is absent."""
    content = "[metadata]\nname = pkg\nversion = 1.0\n"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_text(content)
        _, config = read_setup_cfg(Path(d))
    assert config.pretty is False
    assert config.sbom_basename is None
    assert not config.fragments


def test_read_setup_cfg_moved_key_error_names_setup_cfg_table() -> None:
    """A moved-key error triggered from ``setup.cfg``'s ``[tool:pitloom]``
    must name that table (colon separator), not
    ``pyproject.toml``'s ``[tool.pitloom]`` (dot separator) -- the
    generic moved-key checks in :mod:`pitloom.core._config_legacy` are
    shared by both sources via ``parse_pitloom_config(..., is_setup_cfg=
    ...)``."""
    content = """
[metadata]
name = pkg
version = 1.0

[tool:pitloom]
ids-file = registry.json
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_text(content)
        with pytest.raises(ValueError) as exc_info:
            read_setup_cfg(Path(d))
    message = str(exc_info.value)
    assert code_of(exc_info.value) == "config-moved"
    # the key sits in the setup.cfg table (colon); the destination is named
    # as TOML spells it
    assert "[tool:pitloom] ids-file: moved to " in message
    assert "[tool.pitloom] ids-file" not in message
    assert message.endswith("moved to [tool.pitloom] id-registry")


_PRINTED = "sha256:0123456789abcdef"
_LONGER = "sha256:fedcba98765432100123"


@pytest.mark.parametrize(
    "value",
    [
        f"{_PRINTED}",
        f"\n    {_LONGER}\n    {_PRINTED}",
        f"{_LONGER}, {_PRINTED},",
        f"{_LONGER} {_PRINTED}",
        "",
    ],
    ids=["one", "lines", "commas", "spaces", "empty"],
)
def test_read_setup_cfg_accept_url_credentials_is_a_list(value: str) -> None:
    """``accept-url-credentials`` is a list in ``setup.cfg`` too: one
    fingerprint per line, or separated by commas or white space."""
    content = "[metadata]\nname = pkg\nversion = 1.0\n[tool:pitloom]\n"
    content += f"accept-url-credentials = {value}\n"
    expected = tuple(sorted(e for e in (_PRINTED, _LONGER) if e in value))
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_bytes(content.encode())
        _, config = read_setup_cfg(Path(d))
    assert config.accept_url_credentials == expected


def test_read_setup_cfg_accept_url_credentials_error_names_its_table() -> None:
    content = (
        "[metadata]\nname = pkg\nversion = 1.0\n[tool:pitloom]\n"
        f"accept-url-credentials = {_PRINTED}\n    ghp_secretvalue\n"
    )
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_bytes(content.encode())
        with pytest.raises(ValueError) as exc_info:
            read_setup_cfg(Path(d))
    message = str(exc_info.value)
    assert message.startswith("FILE=")
    assert "setup.cfg: [tool:pitloom] accept-url-credentials entry 1:" in message
    assert code_of(exc_info.value) == "config-invalid"
    assert "ghp_secretvalue" not in message


@pytest.mark.parametrize(
    ("value", "refuse"), [("refuse", True), ("warn", False)], ids=["refuse", "warn"]
)
def test_read_setup_cfg_url_credentials_mode(value: str, refuse: bool) -> None:
    content = "[metadata]\nname = pkg\nversion = 1.0\n[tool:pitloom]\n"
    content += f"url-credentials = {value}\n"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "setup.cfg").write_bytes(content.encode())
        _, config = read_setup_cfg(Path(d))
    assert config.url_credentials == value
    assert config.credential_policy.refuse is refuse


@pytest.mark.parametrize(
    ("text", "has"),
    [
        ("[tool:pitloom]\n", True),
        ("[tool:pitloom:creation]\n", True),
        ("[flake8]\na = 1\n[tool:pitloom]\n", True),
        ("  [tool:pitloom]\n", True),
        ("[flake8]\n  [tool:pitloom]\n", True),
        ("[flake8]\na = 1\n  [tool:pitloom]\n", False),
        ("# [tool:pitloom]\n[flake8]\n", False),
        ("[tool:pitloomx]\n", False),
        ("[flake8]\na = %(b)s\n", False),
        (None, False),
    ],
    ids=[
        *("first", "below", "second", "indented", "indented-after-header"),
        *("in-a-value", "comment", "longer-name", "percent", "no-file"),
    ],
)
def test_setup_cfg_has_config_is_what_the_parser_reads(
    tmp_path: Path, text: str | None, has: bool
) -> None:
    if text is not None:
        (tmp_path / "setup.cfg").write_text(text, encoding="utf-8")
    assert setup_cfg_has_config(tmp_path) is has

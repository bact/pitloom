# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for read_pyproject()'s [tool.poetry] fallback/override behaviour,
fixture-based integration coverage, and G2 licence fallback/conflict on the
poetry-only path.

See also: test_poetry_parsing.py for low-level [tool.poetry] parsing helpers.
"""

import tempfile
from pathlib import Path

import pytest

from pitloom.extract._license_root import read_root_licences
from pitloom.extract.project import read_project
from pitloom.extract.project.pyproject import _try_read_poetry, read_pyproject
from tests._licence_route_readers import MIT
from tests.fixtures.real_world import requests_license_bytes

FIXTURE_DIR = Path(__file__).parent.parent.parent / "fixtures"
POETRY_FIXTURE = FIXTURE_DIR / "projects" / "sampleproject-poetry"
_APACHE = requests_license_bytes()


# ---------------------------------------------------------------------------
# read_pyproject -- poetry fallback when [project] absent
# ---------------------------------------------------------------------------


def test_read_pyproject_falls_back_to_poetry() -> None:
    content = """
[build-system]
requires = ["poetry-core>=2.0.0"]
build-backend = "poetry.core.masonry.api"

[tool.poetry]
name = "poetry-only"
version = "2.0.0"
description = "No [project] section"
authors = ["Dev <dev@example.com>"]
license = "Apache-2.0"
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "pyproject.toml").write_text(content)
        metadata, _ = read_pyproject(Path(d) / "pyproject.toml")
    assert metadata.name == "poetry-only"
    assert metadata.version == "2.0.0"
    assert metadata.description == "No [project] section"
    assert metadata.license_name == "Apache-2.0"
    assert metadata.authors == [{"name": "Dev", "email": "dev@example.com"}]


def test_read_pyproject_poetry_deps_converted() -> None:
    content = """
[tool.poetry]
name = "pkg"
version = "1.0"

[tool.poetry.dependencies]
python = "^3.10"
requests = "^2.28"
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "pyproject.toml").write_text(content)
        metadata, _ = read_pyproject(Path(d) / "pyproject.toml")
    assert metadata.requires_python == ">=3.10,<4.0.0"
    assert any("requests" in d for d in metadata.dependencies)


def test_read_pyproject_poetry_wrong_typed_version_does_not_crash(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """`version = 3` reaches extract_poetry_metadata() through
    _try_read_poetry(), which catches only ValueError."""
    content = '[tool.poetry]\nname = "poetry-only"\nversion = 3\n'
    with tempfile.TemporaryDirectory() as d, caplog.at_level("WARNING"):
        (Path(d) / "pyproject.toml").write_text(content, encoding="utf-8")
        metadata, _ = read_pyproject(Path(d) / "pyproject.toml")
    assert metadata.name == "poetry-only"
    assert metadata.version is None
    assert "[tool.poetry] 'version' is an integer 3, expected a string" in caplog.text


@pytest.mark.parametrize(
    ("data", "warning"),
    [
        ({"tool": {"poetry": []}}, "[tool.poetry] is an array"),
        ({"tool": {"poetry": ""}}, "[tool.poetry] is a string ''"),
        ({"tool": {"poetry": "x"}}, "[tool.poetry] is a string 'x'"),
        ({"tool": 3}, "[tool] is an integer 3"),
        ({"tool": {"poetry": {}}}, None),
    ],
)
def test_try_read_poetry_non_table_warns_even_when_falsy(
    data: dict[str, object], warning: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    """A non-table `[tool]`/`[tool.poetry]`, falsy or not, is present, not
    absent: it warns once and is ignored; an empty table stays silent."""
    with tempfile.TemporaryDirectory() as d, caplog.at_level("WARNING"):
        result = _try_read_poetry(data, Path(d))
    assert result is None
    assert [r.getMessage().split(": ", 1)[1] for r in caplog.records] == (
        [f"{warning}, expected a table; ignored"] if warning else []
    )


@pytest.mark.parametrize("poetry", ["x", ""], ids=["string", "empty-string"])
def test_a_non_table_poetry_section_with_a_lock_is_said_once(
    poetry: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A ``poetry.lock`` makes the caller relay a failed gap-fill; the
    wrong type is said by its own warning, so the relay stays silent (once,
    not twice)."""
    (tmp_path / "poetry.lock").write_text(
        '[[package]]\nname = "requests"\nversion = "2.31.0"\n\n'
        '[metadata]\nlock-version = "2.0"\n',
        encoding="utf-8",
    )
    with caplog.at_level("WARNING"):
        result = _try_read_poetry({"tool": {"poetry": poetry}}, tmp_path)
    assert result is not None and result.locked_dependencies  # the lock applied
    assert len(caplog.records) == 1
    assert "expected a table; ignored" in caplog.records[0].getMessage()


# ---------------------------------------------------------------------------
# read_pyproject -- [project] overrides [tool.poetry]
# ---------------------------------------------------------------------------


def test_read_pyproject_project_overrides_poetry() -> None:
    content = """
[project]
name = "project-name"
version = "3.0.0"
description = "From [project]"

[tool.poetry]
name = "poetry-name"
version = "1.0.0"
description = "From [tool.poetry]"
keywords = ["from-poetry"]
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "pyproject.toml").write_text(content)
        metadata, _ = read_pyproject(Path(d) / "pyproject.toml")
    # [project] wins on fields it has
    assert metadata.name == "project-name"
    assert metadata.version == "3.0.0"
    assert metadata.description == "From [project]"
    # [tool.poetry] fills gap not covered by [project]
    assert metadata.keywords == ["from-poetry"]


def test_read_pyproject_explicit_empty_keywords_not_filled_from_poetry() -> None:
    """`[project] keywords = []` is an explicit declaration of zero keywords:
    `[tool.poetry] keywords` does not fill it back in via
    `merge_project_metadata()`'s empty-container gap-fill (see
    `_pyproject_fields.build_provenance`'s `"keywords"` entry)."""
    content = """
[project]
name = "project-name"
version = "1.0.0"
keywords = []

[tool.poetry]
name = "project-name"
version = "1.0.0"
keywords = ["from-poetry"]
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "pyproject.toml").write_text(content)
        metadata, _ = read_pyproject(Path(d) / "pyproject.toml")

    assert metadata.keywords == []


def test_read_pyproject_poetry_fills_missing_project_fields() -> None:
    content = """
[project]
name = "my-pkg"
version = "1.0.0"

[tool.poetry]
name = "my-pkg"
version = "1.0.0"
license = "MIT"
authors = ["Alice <a@example.com>"]
keywords = ["extra"]
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "pyproject.toml").write_text(content)
        metadata, _ = read_pyproject(Path(d) / "pyproject.toml")
    # Poetry fills license and authors that [project] didn't declare
    assert metadata.license_name == "MIT"
    assert metadata.keywords == ["extra"]


# ---------------------------------------------------------------------------
# Fixture-based integration tests (mistral-inference pyproject.toml)
#
# The fixture at tests/fixtures/projects/sampleproject-poetry/ is a copy of
# https://github.com/mistralai/mistral-inference/blob/main/pyproject.toml
# It uses Poetry as build backend with no [project] section.
# ---------------------------------------------------------------------------


def test_fixture_read_poetry_name_and_version() -> None:
    metadata, _ = read_pyproject(POETRY_FIXTURE / "pyproject.toml")
    assert metadata.name == "mistral_inference"
    assert metadata.version == "1.6.0"


def test_fixture_read_poetry_description_empty() -> None:
    # mistral-inference has description = "" -- maps to None after stripping.
    metadata, _ = read_pyproject(POETRY_FIXTURE / "pyproject.toml")
    assert metadata.description is None


def test_fixture_read_poetry_author() -> None:
    metadata, _ = read_pyproject(POETRY_FIXTURE / "pyproject.toml")
    assert metadata.authors == [{"name": "bam4d", "email": "bam4d@mistral.ai"}]


def test_fixture_read_poetry_license_absent() -> None:
    # mistral-inference has no license field in [tool.poetry].
    metadata, _ = read_pyproject(POETRY_FIXTURE / "pyproject.toml")
    assert metadata.license_name is None


def test_fixture_read_poetry_keywords_empty() -> None:
    metadata, _ = read_pyproject(POETRY_FIXTURE / "pyproject.toml")
    assert not metadata.keywords


def test_fixture_read_poetry_urls_empty() -> None:
    # mistral-inference declares no homepage/repository/documentation.
    metadata, _ = read_pyproject(POETRY_FIXTURE / "pyproject.toml")
    assert not metadata.urls


def test_fixture_read_poetry_requires_python() -> None:
    # python = "^3.9.10" -> >=3.9.10,<4.0.0
    metadata, _ = read_pyproject(POETRY_FIXTURE / "pyproject.toml")
    assert metadata.requires_python == ">=3.9.10,<4.0.0"


def test_fixture_read_poetry_main_dependencies_only() -> None:
    # Only [tool.poetry.dependencies] (not group deps) end up in SBOM deps.
    metadata, _ = read_pyproject(POETRY_FIXTURE / "pyproject.toml")
    dep_names = {
        d.split(">=")[0].split("==")[0].split("<")[0] for d in metadata.dependencies
    }
    # main deps present
    assert "xformers" in dep_names
    assert "fire" in dep_names
    assert "mistral-common" in dep_names
    assert "safetensors" in dep_names
    assert "pillow" in dep_names
    # dev-group deps NOT present (pytest, ruff, mypy, etc.)
    assert "pytest" not in dep_names
    assert "ruff" not in dep_names
    assert "mypy" not in dep_names


def test_fixture_read_poetry_no_pitloom_section_defaults() -> None:
    # mistral-inference has no [tool.pitloom] -- all defaults apply.
    _, config = read_pyproject(POETRY_FIXTURE / "pyproject.toml")
    assert config.sbom_basename is None
    assert config.pretty is False
    assert not config.creators


def test_read_poetry_multiple_creators_array_of_tables() -> None:
    """Poetry projects also support ``[[tool.pitloom.creator]]``."""
    content = """
[tool.poetry]
name = "poetry-multi-creator"
version = "0.1.0"
description = "Test"
authors = ["Someone <someone@example.com>"]

[[tool.pitloom.creator]]
name = "Acme Corp"
type = "organization"

[[tool.pitloom.creator]]
name = "Alice"
"""
    with tempfile.TemporaryDirectory() as d:
        pyproject_path = Path(d) / "pyproject.toml"
        pyproject_path.write_text(content, encoding="utf-8")
        _, config = read_pyproject(pyproject_path)

    assert [c.name for c in config.creators] == ["Acme Corp", "Alice"]
    assert config.creators[0].type == "organization"


def test_fixture_read_pyproject_falls_back_to_poetry() -> None:
    # No [project] section -> falls back to [tool.poetry].
    metadata, _ = read_pyproject(POETRY_FIXTURE / "pyproject.toml")
    assert metadata.name == "mistral_inference"
    assert metadata.version == "1.6.0"


# ---------------------------------------------------------------------------
# G2: licence fallback detection / conflict (poetry-only path)
#
# The project's licence files are read once every metadata source is
# settled (read_project()), by apply_in_package_license() in _license.py,
# the one rule every project route shares: a fallback when [tool.poetry]
# states no licence, the second opinion when it does.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("licence", "file", "declared", "concluded"),
    [
        pytest.param(None, MIT, ["MIT"], "MIT", id="fallback"),
        pytest.param("MIT", _APACHE, ["MIT", "Apache-2.0"], None, id="conflict"),
        pytest.param("MIT", MIT, ["MIT", "MIT"], "MIT", id="agrees"),
    ],
)
def test_a_poetry_project_reads_its_licence_file(
    tmp_path: Path,
    licence: str | None,
    file: bytes,
    declared: list[str],
    concluded: str | None,
) -> None:
    """``[tool.poetry]``'s licence, else the licence file's; both are
    declared, and one is concluded only when they agree."""
    line = "" if licence is None else f'license = "{licence}"\n'
    content = f'[tool.poetry]\nname = "pkg"\nversion = "1.0.0"\n{line}'
    (tmp_path / "pyproject.toml").write_text(content, encoding="utf-8")
    (tmp_path / "LICENSE").write_bytes(file)
    metadata = read_project(tmp_path, include_locked_dependencies=False)[0]
    root = read_root_licences(metadata)
    assert (metadata.license_name, metadata.license_concluded) == ("MIT", None)
    assert [x.value for x in root.declared] == declared
    assert (root.concluded and root.concluded.value) == concluded
    assert root.declared[-1].entry.startswith("Source: LICENSE | ")

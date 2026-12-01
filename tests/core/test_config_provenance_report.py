# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``[tool.pitloom] provenance-report`` and its cascade: a string or an array
of strings in the file, a ``--config`` file's relative path against its own
directory, a run's override replacing the file's, and the library argument.

See also: :mod:`tests.test_provenance_kit_surfaces` (every route).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.config import parse_pitloom_config
from pitloom.core.config_cascade import (
    ConfigOverrides,
    apply_overrides,
    load_config_file,
)
from pitloom.core.enrich_config import provenance_report_argument
from pitloom.core.given_path import given_spelling
from pitloom.messages import code_of

pytestmark = pytest.mark.platform


def _config(value: object) -> dict[str, object]:
    return {"tool": {"pitloom": {"provenance-report": value}}}


@pytest.mark.parametrize(
    ("value", "reports"),
    [("a.json", ("a.json",)), (["a.json", "b.json"], ("a.json", "b.json")), ([], ())],
)
def test_the_key_takes_a_string_or_an_array(
    value: object, reports: tuple[str, ...]
) -> None:
    cfg = parse_pitloom_config(_config(value))
    assert cfg.provenance_reports == reports
    assert cfg.enrich.provenance_reports == reports
    assert cfg.enrich.local is False  # a report needs no enrich key


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (3, "a string or an array of strings"),
        (["a", 1], "a string or an array"),
        ([""], "a non-empty string"),
    ],
)
def test_the_key_refuses_another_value(value: object, expected: str) -> None:
    with pytest.raises(ValueError) as caught:
        parse_pitloom_config(_config(value))
    assert code_of(caught.value) == "config-invalid"
    assert "provenance-report" in str(caught.value) and expected in str(caught.value)


def test_a_config_files_relative_report_is_its_directorys(tmp_path: Path) -> None:
    config = tmp_path / "conf" / "pitloom.toml"
    config.parent.mkdir()
    absolute = str(tmp_path / "abs.json")
    config.write_text(
        # A TOML literal string: a Windows path's backslashes stay as written.
        f"[tool.pitloom]\nprovenance-report = ['kit.json', '{absolute}']\n",
        encoding="utf-8",
    )
    relative, kept = load_config_file(config).provenance_reports
    assert Path(relative) == tmp_path / "conf" / "kit.json"
    assert given_spelling(relative) == "kit.json"  # a message names it as written
    assert kept == absolute


@pytest.mark.parametrize("override", [("cli.json",), ()])
def test_a_runs_reports_replace_the_files(override: tuple[str, ...]) -> None:
    cfg = parse_pitloom_config(_config("file.json"))
    merged = apply_overrides(cfg, ConfigOverrides(provenance_report=override))
    assert merged.provenance_reports == override
    assert apply_overrides(cfg, ConfigOverrides()).provenance_reports == ("file.json",)


@pytest.mark.parametrize(
    ("value", "normalised"),
    [
        (None, None),
        ("a.json", ("a.json",)),
        (Path("a.json"), (Path("a.json"),)),
        (["a", Path("b")], ("a", Path("b"))),
    ],
)
def test_the_library_argument(value: object, normalised: object) -> None:
    assert provenance_report_argument(value) == normalised


@pytest.mark.parametrize("value", [3, [3], {"a": 1}, "", [""]])
def test_the_library_argument_refuses_another_value(value: object) -> None:
    with pytest.raises((TypeError, ValueError)) as caught:
        provenance_report_argument(value)
    assert code_of(caught.value) == "option-invalid"

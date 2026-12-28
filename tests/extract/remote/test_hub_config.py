# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A JSON config file of a Hugging Face Hub model: read, and said when it
is not one.

See also: test_hub_outcomes.py (its source outcome in the SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import create_autospec

import pytest

from pitloom.extract.remote import _hub_config
from pitloom.extract.remote._hub_config import load_hub_config
from pitloom.extract.remote._hub_files import HUB_JSON_CAP, FileKind, HubFiles
from pitloom.extract.remote._hub_outcomes import FileOutcomes
from pitloom.logging_config import CODE_ATTR

_NOT_JSON = "not valid JSON for the model config; "


def _hub(path: Path | None) -> Any:
    """A :class:`HubFiles` whose every read gives *path*."""
    hub = create_autospec(HubFiles, instance=True)
    hub.outcomes = FileOutcomes()
    hub.read.return_value = path
    return hub


def test_load_hub_config_with_pinned_revision_succeeds_without_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The download at a pinned revision and the parse succeed, returning
    the parsed JSON dict, with no warning."""
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"model_type": "mistral"}), encoding="utf-8")

    hub = _hub(config_file)
    with caplog.at_level(logging.WARNING):
        result = load_hub_config(hub, "org/model", "config.json", revision="deadbeef")
    hub.read.assert_called_once_with(
        "org/model",
        "config.json",
        revision="deadbeef",
        kind=FileKind(HUB_JSON_CAP, "config.json not read", "repository"),
    )

    assert result == {"model_type": "mistral"}
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_load_hub_config_without_revision_says_nothing_itself(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No revision: the file is read all the same, and the reader says
    nothing of it (the unpinned model is said once, where the revision is
    decided)."""
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"a": 1}), encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        result = load_hub_config(_hub(config_file), "org/model", "config.json")

    assert result == {"a": 1}
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


@pytest.mark.parametrize(
    ("content", "said"),
    [
        (None, None),
        (b"{not json", _NOT_JSON),
        (
            b"[" + b"9" * 5000 + b"]",
            "JSON not parsed for the model config; an integer of too many digits",
        ),
        (b"[1, 2]", "not a JSON object for the model config"),
        (b'{"a": "\xe9"}', "could not read for the model config; not UTF-8"),
    ],
    ids=["absent", "not-json", "too-long", "not-an-object", "not-utf8"],
)
def test_load_hub_config_without_an_object_returns_none(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    content: bytes | None,
    said: str | None,
) -> None:
    """No file (the download warned, or the repository holds none): quiet. A
    file that is not JSON, or no object: one ``WARNING:``. All ``None``."""
    path = None
    if content is not None:
        path = tmp_path / "config.json"
        path.write_bytes(content)
    with caplog.at_level(logging.DEBUG):
        result = load_hub_config(_hub(path), "org/model", "config.json", "1")
    assert result is None
    lines = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(lines) == (said is not None)
    if said is not None:
        assert lines[0].startswith(f"FILE=org/model/config.json: {said}")


def test_a_config_too_deep_for_the_parser_is_said_in_our_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """How deep the parser goes varies by interpreter and stack size."""

    def deep(_raw: bytes) -> None:
        raise RecursionError("maximum recursion depth exceeded")

    monkeypatch.setattr(_hub_config, "json", SimpleNamespace(loads=deep))
    path = tmp_path / "config.json"
    path.write_bytes(b"{}")
    assert load_hub_config(_hub(path), "org/model", "config.json", "1") is None
    (record,) = caplog.records
    said = "JSON not parsed for the model config; arrays and objects nested too deeply"
    assert record.getMessage().startswith(f"FILE=org/model/config.json: {said}")


def test_a_config_file_the_system_refuses_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The local copy does not open (a directory here): not malformed."""
    hub = _hub(tmp_path)
    assert load_hub_config(hub, "org/model", "config.json", "1") is None
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "file-unreadable"
    assert not hub.outcomes.of(("model", "org/model"), "c")

# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The settings of a run, made from its resolved configuration
(:func:`pitloom.core.run_route.run_settings_of`): the word each setting is
written as, an optional step the target never takes, and the drift guard:
every configuration field and every flag of an SBOM-writing command is
recorded or on the left-out list, with its reason.

See also: tests/assemble/test_run_record_settings.py (each route and
surface writes the settings it ran with).
"""

from __future__ import annotations

import argparse
import dataclasses
import inspect
import re
import unicodedata
from collections.abc import Callable
from typing import Any

import pytest

from pitloom.assemble.spdx3._document_deployed import (
    _build_deployed_document_envelope,
)
from pitloom.assemble.spdx3._run_record import add_run_record, run_statement
from pitloom.assemble.spdx3._run_record_check import run_record_is_valid
from pitloom.assemble.spdx3.document import build, build_deployed, build_model
from pitloom.cli.parser import _build_parser
from pitloom.core import inert_options as kinds
from pitloom.core.build_options import BuildOptions
from pitloom.core.config import PitloomConfig
from pitloom.core.iri import iri_segment
from pitloom.core.output_settings import OUTPUT_SETTING_NAMES, OUTPUT_SETTING_SHAPES
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.core.run_route import run_settings_of
from pitloom.core.run_settings import RunSettings, run_record_id
from pitloom.core.untrusted_text import DISPLAY_CONTROLS
from pitloom.messages import CodedValueError
from pitloom.messages.config import SIZE_MAXIMUM
from tests._assembling import ALL_SETTINGS_RUN, DEFAULT_RUN

_DEFAULTS = {
    "content_type_detection": "off",
    "content_type_detector": "auto",
    "download_size": "536870912 B",
    "file_header_read": "on",
    "id_registry": "off",
    "license_variant": "only",
    "local_enrichment": "off",
    "lock_file_use": "on",
    "model_usage_scan": "off",
    "network_access": "on",
    "project_build": "off",
    "provenance_detail": "minimal",
    "provenance_format": "both",
    "provenance_scan": "off",
    "dependency_license_file_read": "on",
    "relationship_description": "off",
    "source_metadata": "auto",
    "source_metadata_size": "unbounded",
}


def _output(
    config: PitloomConfig | None = None, kind: str = kinds.PROJECT, **route: Any
) -> dict[str, str]:
    """The settings that shape the output, of a run of *kind* on *config*."""
    given: dict[str, Any] = {"has_registry": False, "build_options": None, **route}
    written = run_settings_of(config or PitloomConfig(), kind, **given).written()
    return {k: v for k, v in written.items() if k in OUTPUT_SETTING_NAMES}


def _scan(**options: Any) -> dict[str, Any]:
    return {"provenance_scan": ProvenanceScanOptions(**options)}


#: The change of the configuration or the route, and what it changes.
_CASES: list[tuple[dict[str, Any], dict[str, Any], dict[str, str]]] = [
    ({"provenance_detail": "full"}, {}, {"provenance_detail": "full"}),
    ({"provenance_format": "comment"}, {}, {"provenance_format": "comment"}),
    ({"offline": True}, {}, {"network_access": "off"}),
    ({"use_lockfile": False}, {}, {"lock_file_use": "off"}),
    ({"extract_file_header": False}, {}, {"file_header_read": "off"}),
    ({"content_type_enabled": True}, {}, {"content_type_detection": "on"}),
    # Also with no detection: it steers a dependency's authors file.
    (
        {"content_type_detector": "extension"},
        {},
        {"content_type_detector": "extension"},
    ),
    ({"license_variant": "or-later"}, {}, {"license_variant": "or-later"}),
    ({"license_variant": "none"}, {}, {"license_variant": "none"}),
    (
        {"read_dependency_license_files": False},
        {},
        {"dependency_license_file_read": "off"},
    ),
    ({"enrich_local": True}, {}, {"local_enrichment": "on"}),
    ({"scan_model_usage": True}, {}, {"model_usage_scan": "on"}),
    ({"scan_model_usage": False}, {}, {}),
    ({"describe_relationship": True}, {}, {"relationship_description": "on"}),
    ({"describe_relationship": False}, {}, {}),
    (
        {"provenance_preserve_source_metadata": "always"},
        {},
        {"source_metadata": "always"},
    ),
    (
        {"provenance_max_source_metadata_bytes": 65536},
        {},
        {"source_metadata_size": "65536 B"},
    ),
    ({"max_download_bytes": 7}, {}, {"download_size": "7 B"}),
    ({}, {"has_registry": True}, {"id_registry": "on"}),
    ({}, {"build_options": BuildOptions()}, {}),
    ({}, {"build_options": BuildOptions(allow=True)}, {"project_build": "isolated"}),
    (
        {},
        {"build_options": BuildOptions(allow=True, no_isolation=True)},
        {"project_build": "environment"},
    ),
    (
        _scan(),
        {},
        {"provenance_scan": "on", "provenance_scan_timeout": "600 s"},
    ),
    (
        _scan(timeout=5),
        {},
        {"provenance_scan": "on", "provenance_scan_timeout": "5 s"},
    ),
]


def test_the_defaults_are_the_documented_ones() -> None:
    assert _output() == _DEFAULTS
    assert set(OUTPUT_SETTING_NAMES) - set(_DEFAULTS) == {"provenance_scan_timeout"}


@pytest.mark.parametrize(
    ("config", "route", "changed"),
    _CASES,
    ids=[f"{n}-{'-'.join(c) or 'none'}" for n, (_, _, c) in enumerate(_CASES)],
)
def test_a_setting_changes_its_own_entry_alone(
    config: dict[str, Any], route: dict[str, Any], changed: dict[str, str]
) -> None:
    assert _output(PitloomConfig(**config), **route) == {**_DEFAULTS, **changed}


def test_every_setting_has_a_case() -> None:
    assert {name for _, _, changed in _CASES for name in changed} == set(
        OUTPUT_SETTING_NAMES
    )


_OPTIONAL = {
    "content_type": "content_type_detection",
    "describe_relationship": "relationship_description",
    "enrich": "local_enrichment",
    "provenance_scan": "provenance_scan",
    "read_dependency_license_files": "dependency_license_file_read",
    "scan_model_usage": "model_usage_scan",
}


@pytest.mark.parametrize("kind", sorted(set(kinds.INERT) - {kinds.EMBED_SBOM}))
def test_an_optional_step_a_target_never_takes_is_off(kind: str) -> None:
    """Whatever a named configuration asks for: the word is the flag's, which
    is left out with a "has no effect" line. Any other setting stands."""
    every = PitloomConfig(
        content_type_enabled=True,
        describe_relationship=True,
        enrich_local=True,
        scan_model_usage=True,
        read_dependency_license_files=True,
        offline=True,
        use_lockfile=False,
        extract_file_header=False,
        **_scan(),
    )
    written = _output(every, kind)
    for option, name in _OPTIONAL.items():
        assert (written[name] == "off") == (option in kinds.INERT[kind]), name
    assert ("provenance_scan_timeout" in written) == (
        written["provenance_scan"] == "on"
    )
    assert written["network_access"] == written["lock_file_use"] == "off"
    assert written["file_header_read"] == "off"


def test_no_path_or_command_reaches_the_record() -> None:
    config = PitloomConfig(
        id_registry="/home/user/secret\nregistry.json",
        **_scan(command="/opt/kit\nhunter2/provenancekit"),
    )
    written = _output(config, has_registry=True)
    assert (written["id_registry"], written["provenance_scan"]) == ("on", "on")
    for name, value in written.items():
        assert re.fullmatch(OUTPUT_SETTING_SHAPES[name], value), (name, value)


@pytest.mark.parametrize("name", OUTPUT_SETTING_NAMES)
def test_a_value_of_the_wrong_shape_is_refused(name: str) -> None:
    statement = run_statement(ALL_SETTINGS_RUN, {})
    assert run_record_is_valid(statement)
    for wrong in ("", "On", "on\n", "7", "-1 B", "/a/path", True):
        statement["setting"][name] = wrong
        assert not run_record_is_valid(statement), wrong


@pytest.mark.parametrize(
    "cap", ["max_dataset_hash_bytes", "max_download_bytes", "max_model_extract_bytes"]
)
def test_a_cap_that_is_none_is_refused(cap: str) -> None:
    """The backstop: a field can be set after the configuration checked it."""
    config = PitloomConfig()
    setattr(config, cap, -1)
    with pytest.raises(CodedValueError, match=f"PitloomConfig.{cap}"):
        _output(config)


def test_the_largest_size_is_one_a_merge_takes() -> None:
    size = SIZE_MAXIMUM
    config = PitloomConfig(
        max_dataset_hash_bytes=size,
        max_download_bytes=size,
        max_model_extract_bytes=size,
        provenance_max_source_metadata_bytes=size,
    )
    run = run_settings_of(config, kinds.PROJECT, has_registry=False, build_options=None)
    assert list(run.written().values()).count(f"{size} B") == 4
    assert run_record_is_valid(run_statement(run, {}))


def _is_id(text: str) -> bool:
    scope = {"namespace": f"urn:{text}", "element": [f"urn:{text}"]}
    return run_record_is_valid(run_statement(DEFAULT_RUN, scope))


def test_an_id_takes_what_iri_segment_keeps_but_a_non_ascii_space() -> None:
    """Every character :func:`iri_segment` keeps is taken, but a white space
    of another script; every control, invisible or bidi one, white space but
    U+0020 as before, surrogate and private-use one is refused."""
    for char in map(chr, range(0x110000)):
        taken = run_record_id(char)
        blank = char.isspace() and char != " "
        if iri_segment(char) == char:
            assert taken != blank, hex(ord(char))
        if char in DISPLAY_CONTROLS or unicodedata.category(char) in ("Cc", "Cs", "Co"):
            assert not taken, hex(ord(char))
    assert _is_id("s\u03b2") and _is_id("\u30e2\u30c7\u30eb \U00020000")
    for hidden in ("\n", "\u200b", "\u202e", "\u3000", "\ufeff", "\U000e0041"):
        assert not _is_id(f"a{hidden}b"), hex(ord(hidden))
    assert not run_record_id("") and not run_record_id("\u00e9" * 2049)


@pytest.mark.parametrize(
    "builder",
    [build, build_deployed, build_model, add_run_record],
    ids=lambda f: f.__name__,
)
def test_no_builder_has_default_settings(builder: Callable[..., Any]) -> None:
    """A route that forgets them fails, and records nothing false."""
    parameters = inspect.signature(builder).parameters
    given = parameters.get("run_settings") or parameters["settings"]
    assert given.default is inspect.Parameter.empty
    envelope = inspect.signature(_build_deployed_document_envelope).parameters
    assert envelope["run_settings"].default is inspect.Parameter.empty
    output = next(f for f in dataclasses.fields(RunSettings) if f.name == "output")
    assert output.default is dataclasses.MISSING


# -- The drift guard --------------------------------------------------------

_IN_CREATION = "in the creation information already"
_OTHER_FILE = "names or writes another file; the SBOM is the same"
_NOT_WRITTEN = "the SBOM is the same, or not written"
_LOCAL_PATH = "a local path"

#: A ``PitloomConfig`` field -> the setting that records it.
_FIELD_SETTINGS = {
    "describe_relationship": "relationship_description",
    "id_registry": "id_registry",
    "provenance_format": "provenance_format",
    "provenance_detail": "provenance_detail",
    "provenance_preserve_source_metadata": "source_metadata",
    "provenance_max_source_metadata_bytes": "source_metadata_size",
    "enrich_local": "local_enrichment",
    "extract_file_header": "file_header_read",
    "scan_model_usage": "model_usage_scan",
    "max_model_extract_bytes": "model_extract_size",
    "max_dataset_hash_bytes": "dataset_hash_size",
    "max_download_bytes": "download_size",
    "content_type_enabled": "content_type_detection",
    "content_type_detector": "content_type_detector",
    "license_variant": "license_variant",
    "read_dependency_license_files": "dependency_license_file_read",
    "offline": "network_access",
    "use_lockfile": "lock_file_use",
    "provenance_scan": "provenance_scan",
}
_LEFT_OUT_FIELDS = {
    "fragments": "their elements and records show",
    "pretty": "white space",
    "sbom_basename": _OTHER_FILE,
    "creators": _IN_CREATION,
    "tools": _IN_CREATION,
    "creation_datetime": _IN_CREATION,
    "creation_comment": _IN_CREATION,
    "update_id_registry": _OTHER_FILE,
    "tools_unused": "which file set tools that lost, no setting",
    "sbom_basename_given": "how sbom_basename was written, no setting",
    "table_keys": "which keys were written, no setting",
    "provenance_schema": "one value; the statement's marker says it",
    "content_type_overrides": "each on its file's own entry",
    "accept_url_credentials": _NOT_WRITTEN,
    "url_credentials": _NOT_WRITTEN,
}
#: A flag's dest -> the setting that records it.
_FLAG_SETTINGS = {
    "describe_relationship": "relationship_description",
    "enrich": "local_enrichment",
    "extract_file_header": "file_header_read",
    "scan_model_usage": "model_usage_scan",
    "trust_model_files": "model_reader",
    "provenance_scan": "provenance_scan",
    "provenance_scan_timeout": "provenance_scan_timeout",
    "max_model_extract_bytes": "model_extract_size",
    "max_download_bytes": "download_size",
    "content_type": "content_type_detection",
    "content_type_detector": "content_type_detector",
    "license_variant": "license_variant",
    "read_dependency_license_files": "dependency_license_file_read",
    "max_source_metadata_bytes": "source_metadata_size",
    "id_registry": "id_registry",
    "offline": "network_access",
    "use_lockfile": "lock_file_use",
    "allow_build": "project_build",
    "no_build_isolation": "project_build",
}
_LEFT_OUT_FLAGS = {
    "output": _OTHER_FILE,
    "pretty": "white space",
    "provenance_kit_command": _LOCAL_PATH,
    "accept_url_credentials": _NOT_WRITTEN,
    "refuse_url_credentials": _NOT_WRITTEN,
    "config": _LOCAL_PATH,
    "verbose": "stderr only",
    "update_id_registry": _OTHER_FILE,
    "creators": _IN_CREATION,
    "creation_tools": _IN_CREATION,
    "no_creation_tool": _IN_CREATION,
    "creation_datetime": _IN_CREATION,
    "creation_comment": _IN_CREATION,
    "archive_project_dir": _LOCAL_PATH,
    "project_dir": _LOCAL_PATH,
    "build_timeout": _NOT_WRITTEN,
    "embed": "the SBOM of the run is the same",
    "allow_signed_wheel": "the SBOM of the run is the same",
    "allow_mismatch": "the SBOM of the run is the same",
    "sbom": _LOCAL_PATH,
    "sbom_basename": _OTHER_FILE,
    "verify": "the SBOM of the run is the same",
    "validate": "the SBOM of the run is the same",
    "help": "no run",
}
#: The commands that write an SBOM with a run record of these settings.
_COMMANDS = ("generate", "project", "wheel", "embed-wheel", "model", "env")


def test_every_configuration_field_is_recorded_or_left_out() -> None:
    fields = {f.name for f in dataclasses.fields(PitloomConfig)}
    assert not set(_FIELD_SETTINGS) & set(_LEFT_OUT_FIELDS)
    assert fields == set(_FIELD_SETTINGS) | set(_LEFT_OUT_FIELDS)
    assert set(_FIELD_SETTINGS.values()) <= set(ALL_SETTINGS_RUN.written())


def _option_dests(command: str) -> set[str]:
    (commands,) = [
        action
        for action in _build_parser()._actions  # pylint: disable=protected-access
        if isinstance(action, argparse._SubParsersAction)
    ]
    # pylint: disable-next=protected-access
    actions = commands.choices[command]._actions
    return {action.dest for action in actions if action.option_strings}


def test_every_flag_is_recorded_or_left_out() -> None:
    flags = set().union(*(_option_dests(command) for command in _COMMANDS))
    assert not set(_FLAG_SETTINGS) & set(_LEFT_OUT_FLAGS)
    assert flags == set(_FLAG_SETTINGS) | set(_LEFT_OUT_FLAGS)
    # And every setting that shapes the output has a flag or a field.
    named = {*_FLAG_SETTINGS.values(), *_FIELD_SETTINGS.values()}
    assert set(OUTPUT_SETTING_NAMES) <= named <= set(ALL_SETTINGS_RUN.written())

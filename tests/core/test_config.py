# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for [tool.pitloom] config parsing: extract-file-header,
[tool.pitloom.content-type], id-registry, enrich, [tool.pitloom.fragment].

See also: test_config_moved_keys.py (moved-key guards, PitloomConfig
helper properties, provenance, sbom-basename -- split out of this file,
see AGENTS.md's file-size rule).
"""

from collections.abc import Callable
from typing import Any

import pytest

from pitloom.core._config_parse_scan import (
    _read_max_dataset_hash_bytes,
    _read_max_download_bytes,
    _read_max_model_extract_bytes,
    _read_scan_model_usage,
)
from pitloom.core.config import (
    FragmentConfig,
    _read_content_type_settings,
    _read_enrich_settings,
    _read_extract_file_header,
    _read_fragments,
    _read_id_registry,
    _read_use_lockfile_setting,
    parse_pitloom_config,
)
from pitloom.core.content_type_config import ContentTypeOverride
from pitloom.messages import code_of

_FILES = r"\[tool.pitloom.fragment\] files"
_PATTERN_LINE = (
    r"\[\[tool.pitloom.content-type.override\]\] entry 0 pattern: "
    r"must be a non-empty string, "
)
_MEDIA_LINE = (
    r"\[\[tool.pitloom.content-type.override\]\] entry 0 content-type: "
    r"must be a media type type/subtype \(image/png\), "
)

# ---------------------------------------------------------------------------
# _read_extract_file_header
# ---------------------------------------------------------------------------


def test_read_extract_file_header_defaults_true_when_absent() -> None:
    """No 'extract-file-header' key: defaults to True."""
    assert _read_extract_file_header({}) is True


def test_read_extract_file_header_explicit_false() -> None:
    assert _read_extract_file_header({"extract-file-header": False}) is False


def test_read_extract_file_header_non_bool_raises() -> None:
    with pytest.raises(
        ValueError, match=r"\[tool.pitloom\] extract-file-header: must be true or false"
    ):
        _read_extract_file_header({"extract-file-header": "yes"})


def test_read_scan_model_usage_keeps_absent_none_and_false_false() -> None:
    assert _read_scan_model_usage({}) is None
    assert _read_scan_model_usage({"scan-model-usage": False}) is False
    assert _read_scan_model_usage({"scan-model-usage": True}) is True
    with pytest.raises(
        ValueError, match=r"\[tool.pitloom\] scan-model-usage: must be true or false"
    ):
        _read_scan_model_usage({"scan-model-usage": "yes"})


#: (reader, key, PitloomConfig field, default) of each byte ceiling.
_CEILINGS = [
    (
        _read_max_model_extract_bytes,
        "max-model-extract-bytes",
        "max_model_extract_bytes",
        512 * 1024 * 1024,
    ),
    (
        _read_max_dataset_hash_bytes,
        "max-dataset-hash-bytes",
        "max_dataset_hash_bytes",
        4 * 1024 * 1024 * 1024,
    ),
    (
        _read_max_download_bytes,
        "max-download-bytes",
        "max_download_bytes",
        512 * 1024 * 1024,
    ),
]
_CEILING_IDS = ["model-extract", "dataset-hash", "download"]


@pytest.mark.parametrize(
    ("reader", "key", "field", "default"), _CEILINGS, ids=_CEILING_IDS
)
def test_read_byte_ceiling_default_and_value(
    reader: Callable[[dict[str, Any]], int], key: str, field: str, default: int
) -> None:
    assert reader({}) == default
    assert reader({key: 64}) == 64
    assert getattr(parse_pitloom_config({}), field) == default
    assert getattr(parse_pitloom_config({"tool": {"pitloom": {key: 1}}}), field) == 1


@pytest.mark.parametrize(
    ("reader", "key", "field", "default"), _CEILINGS, ids=_CEILING_IDS
)
@pytest.mark.parametrize(
    ("value", "message"),
    [
        (0, "must be an integer of at least 1, got an integer 0"),  # not "unlimited"
        (-1, "must be an integer of at least 1, got an integer -1"),
        (True, "must be an integer, got a boolean true"),
        ("64", "must be an integer, got a string '64'"),
        (1.5, "must be an integer, got a float 1.5"),
    ],
)
def test_read_byte_ceiling_rejects_non_positive_and_non_int(
    reader: Callable[[dict[str, Any]], int],
    key: str,
    field: str,
    default: int,
    value: object,
    message: str,
) -> None:
    del field, default
    with pytest.raises(ValueError, match=message) as exc:
        reader({key: value})
    assert str(exc.value).startswith(f"[tool.pitloom] {key}: ")
    assert "\n" not in str(exc.value)
    assert code_of(exc.value) == "config-invalid"


# ---------------------------------------------------------------------------
# _read_content_type_settings
# ---------------------------------------------------------------------------


def test_read_content_type_settings_defaults_when_section_absent() -> None:
    """No [tool.pitloom.content-type] section: enabled defaults False,
    method defaults 'auto', overrides defaults to an empty tuple."""
    assert _read_content_type_settings({}) == (False, "auto", ())


def test_read_content_type_settings_explicit_enabled() -> None:
    pitloom_data = {"content-type": {"enabled": True}}
    assert _read_content_type_settings(pitloom_data) == (True, "auto", ())


@pytest.mark.parametrize("method", ["auto", "magika", "extension"])
def test_read_content_type_settings_valid_methods(method: str) -> None:
    pitloom_data = {"content-type": {"detector": method}}
    _, resolved_method, _ = _read_content_type_settings(pitloom_data)
    assert resolved_method == method


def test_read_content_type_settings_invalid_method_raises() -> None:
    pitloom_data = {"content-type": {"detector": "mimetypes"}}
    with pytest.raises(
        ValueError,
        match=r"\[tool.pitloom.content-type\] detector: must be one of auto, "
        r"extension, magika",
    ):
        _read_content_type_settings(pitloom_data)


def test_read_content_type_settings_non_table_raises() -> None:
    """[tool.pitloom.content-type] must be a table."""
    with pytest.raises(
        ValueError, match=r"\[tool.pitloom.content-type\]: must be a table"
    ):
        _read_content_type_settings({"content-type": "not-a-table"})


def test_read_content_type_settings_non_bool_enabled_raises() -> None:
    with pytest.raises(
        ValueError, match=r"content-type\] enabled: must be true or false"
    ):
        _read_content_type_settings({"content-type": {"enabled": "yes"}})


# ---------------------------------------------------------------------------
# [[tool.pitloom.content-type.override]]
# ---------------------------------------------------------------------------


def test_read_content_type_settings_override_valid() -> None:
    """Valid entries parse to ContentTypeOverride tuples, in declaration order."""
    pitloom_data = {
        "content-type": {
            "override": [
                {"pattern": "*.woff2", "content-type": "font/woff2"},
                {"pattern": "vendor/*", "content-type": "application/octet-stream"},
            ]
        }
    }
    _, _, overrides = _read_content_type_settings(pitloom_data)
    assert overrides == (
        ContentTypeOverride(pattern="*.woff2", content_type="font/woff2"),
        ContentTypeOverride(
            pattern="vendor/*", content_type="application/octet-stream"
        ),
    )


def test_read_content_type_settings_override_absent_defaults_empty() -> None:
    pitloom_data = {"content-type": {"enabled": True}}
    _, _, overrides = _read_content_type_settings(pitloom_data)
    assert not overrides


def test_read_content_type_settings_override_non_list_raises() -> None:
    """'override' must be an array (of tables)."""
    pitloom_data = {"content-type": {"override": "not-a-list"}}
    with pytest.raises(
        ValueError,
        match=r"\[\[tool.pitloom.content-type.override\]\]: must be an array of tables",
    ):
        _read_content_type_settings(pitloom_data)


def test_read_content_type_settings_override_entry_non_table_raises() -> None:
    pitloom_data = {"content-type": {"override": ["not-a-table"]}}
    with pytest.raises(
        ValueError,
        match=r"\[\[tool.pitloom.content-type.override\]\] entry 0: must be a table",
    ):
        _read_content_type_settings(pitloom_data)


def test_read_content_type_settings_override_missing_pattern() -> None:
    pitloom_data = {
        "content-type": {"override": [{"content-type": "image/png"}]},
    }
    with pytest.raises(ValueError, match=_PATTERN_LINE + "got nothing"):
        _read_content_type_settings(pitloom_data)


def test_read_content_type_settings_override_empty_pattern() -> None:
    """An empty-string 'pattern' raises -- non-empty is required."""
    pitloom_data = {
        "content-type": {"override": [{"pattern": "", "content-type": "image/png"}]},
    }
    with pytest.raises(ValueError, match=_PATTERN_LINE + "got a string ''"):
        _read_content_type_settings(pitloom_data)


def test_read_content_type_settings_override_missing_content_type() -> None:
    pitloom_data = {
        "content-type": {"override": [{"pattern": "*.png"}]},
    }
    with pytest.raises(ValueError, match=_MEDIA_LINE + "got nothing"):
        _read_content_type_settings(pitloom_data)


def test_read_content_type_settings_override_malformed_content_type() -> None:
    """A 'content-type' value not shaped like 'type/subtype' raises."""
    pitloom_data = {
        "content-type": {"override": [{"pattern": "*.png", "content-type": "PNG"}]},
    }
    with pytest.raises(ValueError, match=_MEDIA_LINE + "got a string 'PNG'"):
        _read_content_type_settings(pitloom_data)


# ---------------------------------------------------------------------------
# _read_id_registry
# ---------------------------------------------------------------------------


def test_read_id_registry_defaults_none_when_absent() -> None:
    assert _read_id_registry({}) is None


def test_read_id_registry_explicit_string() -> None:
    assert (
        _read_id_registry({"id-registry": "loom-id-registry.json"})
        == "loom-id-registry.json"
    )


def test_read_id_registry_non_string_raises() -> None:
    with pytest.raises(
        ValueError,
        match=r"\[tool.pitloom\] id-registry: must be a string, got an integer 123",
    ):
        _read_id_registry({"id-registry": 123})


# ---------------------------------------------------------------------------
# _read_enrich_settings
# ---------------------------------------------------------------------------


def test_read_enrich_settings_defaults_false_when_absent() -> None:
    assert _read_enrich_settings({}) is False


def test_read_enrich_settings_explicit_true() -> None:
    assert _read_enrich_settings({"enrich": True}) is True


def test_read_enrich_settings_non_bool_raises() -> None:
    with pytest.raises(
        ValueError, match=r"\[tool.pitloom\] enrich: must be true or false"
    ):
        _read_enrich_settings({"enrich": "yes"})


# ---------------------------------------------------------------------------
# _read_use_lockfile_setting
# ---------------------------------------------------------------------------


def test_read_use_lockfile_setting_defaults_true_when_absent() -> None:
    """Unlike ``offline``/``enrich``, this is opt-out: on by default."""
    assert _read_use_lockfile_setting({}) is True


def test_read_use_lockfile_setting_explicit_false() -> None:
    assert _read_use_lockfile_setting({"use-lockfile": False}) is False


def test_read_use_lockfile_setting_non_bool_raises() -> None:
    with pytest.raises(
        ValueError, match=r"\[tool.pitloom\] use-lockfile: must be true or false"
    ):
        _read_use_lockfile_setting({"use-lockfile": "yes"})


def test_parse_pitloom_config_use_lockfile_default_true() -> None:
    assert parse_pitloom_config({}).use_lockfile is True


def test_parse_pitloom_config_use_lockfile_false() -> None:
    config = parse_pitloom_config({"tool": {"pitloom": {"use-lockfile": False}}})
    assert config.use_lockfile is False


# ---------------------------------------------------------------------------
# _read_fragments
# ---------------------------------------------------------------------------


def test_read_fragments_defaults_empty_when_absent() -> None:
    # pylint: disable-next=use-implicit-booleaness-not-comparison
    assert _read_fragments({}) == []


def test_read_fragments_reads_singular_table() -> None:
    pitloom_data = {"fragment": {"files": ["a.json", "b.json"]}}
    assert _read_fragments(pitloom_data) == [
        FragmentConfig(path="a.json"),
        FragmentConfig(path="b.json"),
    ]


def test_read_fragments_table_entry_with_all_fields() -> None:
    """An inline table entry with every field set must land on the
    FragmentConfig unchanged."""
    pitloom_data = {
        "fragment": {
            "files": [
                {
                    "path": "model.spdx3.json",
                    "describes": "ai_model",
                    "description": "fine-tune training provenance",
                    "required": True,
                    "sha256": "a3f1" * 16,
                    "link-to-main": "trainedOn",
                }
            ]
        }
    }
    assert _read_fragments(pitloom_data) == [
        FragmentConfig(
            path="model.spdx3.json",
            describes="ai_model",
            description="fine-tune training provenance",
            required=True,
            sha256="a3f1" * 16,
            link_to_main="trainedOn",
        )
    ]


def test_read_fragments_unrecognised_describes_value_still_parses() -> None:
    """describes is genuinely unvalidated -- any string is accepted."""
    pitloom_data = {"fragment": {"files": [{"path": "a.json", "describes": "widget"}]}}
    assert _read_fragments(pitloom_data) == [
        FragmentConfig(path="a.json", describes="widget")
    ]


def test_read_fragments_mixes_plain_string_and_table_entries() -> None:
    """A files array may mix a plain string and an inline table -- the
    backward-compatible case the FragmentConfig roadmap item is about."""
    pitloom_data = {
        "fragment": {
            "files": [
                "plain.spdx3.json",
                {"path": "table.spdx3.json", "describes": "dataset"},
            ]
        }
    }
    assert _read_fragments(pitloom_data) == [
        FragmentConfig(path="plain.spdx3.json"),
        FragmentConfig(path="table.spdx3.json", describes="dataset"),
    ]


def test_read_fragments_table_entry_missing_path_raises() -> None:
    pitloom_data = {"fragment": {"files": [{"describes": "ai_model"}]}}
    with pytest.raises(
        ValueError,
        match=_FILES + r" entry 0 path: must be a non-empty string, got nothing",
    ):
        _read_fragments(pitloom_data)


def test_read_fragments_plain_string_empty_path_raises() -> None:
    """An empty-string plain entry must be rejected the same way an
    empty/missing 'path' is rejected for the table-entry form -- the same
    field, validated the same way regardless of which TOML shape it's
    written in."""
    pitloom_data = {"fragment": {"files": [""]}}
    with pytest.raises(
        ValueError,
        match=_FILES + r" entry 0: must be a non-empty string, got a string ''",
    ):
        _read_fragments(pitloom_data)


def test_read_fragments_table_entry_non_bool_required_raises() -> None:
    pitloom_data = {"fragment": {"files": [{"path": "a.json", "required": "yes"}]}}
    with pytest.raises(
        ValueError, match=_FILES + r" entry 0 required: must be true or false"
    ):
        _read_fragments(pitloom_data)


def test_read_fragments_entry_neither_string_nor_table_raises() -> None:
    pitloom_data = {"fragment": {"files": [42]}}
    with pytest.raises(
        ValueError,
        match=_FILES
        + r" entry 0: must be a string or an inline table, got an integer 42",
    ):
        _read_fragments(pitloom_data)


@pytest.mark.parametrize("files", ["a.json", {"path": "a.json"}, 3])
def test_read_fragments_files_not_a_list_raises(files: object) -> None:
    """A malformed 'files' is the user's opinion delivered wrongly, not an
    absent setting: it raises, as a wrong-shaped [tool.pitloom.provenance]
    or [tool.pitloom.content-type] does, instead of dropping every fragment
    (a ``required`` one included) without a word."""
    with pytest.raises(ValueError, match=_FILES + ": must be an array, got "):
        _read_fragments({"fragment": {"files": files}})


def test_read_fragments_fragment_not_a_table_raises() -> None:
    with pytest.raises(
        ValueError,
        match=r"\[tool.pitloom.fragment\]: must be a table, got an integer 3",
    ):
        _read_fragments({"fragment": 3})


def test_read_fragments_table_entry_non_str_describes_raises() -> None:
    pitloom_data = {"fragment": {"files": [{"path": "a.json", "describes": 1}]}}
    with pytest.raises(ValueError, match=_FILES + r" entry 0 describes: must be a"):
        _read_fragments(pitloom_data)


def test_read_fragments_table_entry_non_str_description_raises() -> None:
    pitloom_data = {"fragment": {"files": [{"path": "a.json", "description": ["x"]}]}}
    with pytest.raises(
        ValueError, match=_FILES + r" entry 0 description: must be a string"
    ):
        _read_fragments(pitloom_data)


def test_read_fragments_table_entry_non_str_sha256_raises() -> None:
    pitloom_data = {"fragment": {"files": [{"path": "a.json", "sha256": 123}]}}
    with pytest.raises(ValueError, match=_FILES + r" entry 0 sha256: must be a string"):
        _read_fragments(pitloom_data)


def test_read_fragments_table_entry_non_str_link_to_main_raises() -> None:
    pitloom_data = {"fragment": {"files": [{"path": "a.json", "link-to-main": False}]}}
    with pytest.raises(
        ValueError, match=_FILES + r" entry 0 link-to-main: must be a string"
    ):
        _read_fragments(pitloom_data)

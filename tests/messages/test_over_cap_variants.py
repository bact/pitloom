# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``over-cap/<setting>`` variants stay tied to the run record: each
is a setting of the record with ``_`` as ``-``, each size setting has one,
and the reason of the same name stands behind it in the SBOM. A cap with a
setting warns by its variant, one without by the bare ``over-cap``.

See also: tests/messages/test_over_cap.py (the family),
src/pitloom/messages/_over_cap.py (the variants).
"""

from __future__ import annotations

import logging
from dataclasses import replace

import pytest

from pitloom.core.claim import CATALOGUE_TO_REASON, REASONS
from pitloom.core.internal_error import InternalError
from pitloom.core.run_settings import (
    LIMIT_SETTINGS,
    RUN_SETTING_NAMES,
    SETTING_HUB_FETCH_LIMIT,
    SETTING_HUB_TIMEOUT,
    SETTING_LICENSE_FILE_LIMIT,
    setting_reason,
)
from pitloom.logging_config import CODE_ATTR
from pitloom.messages._catalogue import MESSAGES
from pitloom.messages._over_cap import SETTING_VARIANTS
from pitloom.messages.files import (
    COMPANION_NOT_READ,
    METADATA_NOT_READ,
    Cap,
    over_cap_of,
    reached_cap,
    reached_cap_of,
    warn_over_cap,
)

_LOG = logging.getLogger("pitloom.test_over_cap_variants")
_PREFIX = "over-cap/"
#: Each variant's code, the setting it names.
_VARIANT_CODES = sorted(code for code in MESSAGES if code.startswith(_PREFIX))
#: The limits of the Hugging Face Hub route: each has its reason in the
#: SBOM, and its line keeps the code it had (the bare ``over-cap``,
#: ``download-timeout``) until the catalogue names it for its setting.
_HUB_LIMITS = (SETTING_HUB_FETCH_LIMIT, SETTING_HUB_TIMEOUT)
#: The limits with no variant of the bare ``over-cap``: the Hub's, and those on
#: the licence files.
_BARE_LIMITS = (*_HUB_LIMITS, SETTING_LICENSE_FILE_LIMIT)
#: Every limit of the run record with a variant.
_CAP_SETTINGS = sorted(LIMIT_SETTINGS - set(_BARE_LIMITS))
#: A cap of each setting, as its caller makes it.
_CAPS = {
    "dataset_hash_size": Cap(
        5, "byte", "max-dataset-hash-bytes", "DATASET", setting="dataset_hash_size"
    ),
    "model_extract_size": Cap(
        5,
        "byte",
        "max-model-extract-bytes",
        model_format="gguf",
        setting="model_extract_size",
    ),
    "reader_field_limit": Cap(
        5, "byte", "GGUF-string", model_format="gguf", setting="reader_field_limit"
    ),
    "reader_model_limit": Cap(
        5, "entry", "ZIP-archive", model_format="keras", setting="reader_model_limit"
    ),
    "size_number_limit": Cap(
        5, "item", "canonical-JSON-integer", "FIELD", setting="size_number_limit"
    ),
}
#: What the line of a limit on the whole model says was done, always.
_NOT_READ = "metadata not read"
_OUTCOMES = {"reader_model_limit": _NOT_READ}


def _setting_of(code: str) -> str:
    return code.removeprefix(_PREFIX).replace("-", "_")


def test_each_variant_is_a_setting_of_the_run_record() -> None:
    assert _VARIANT_CODES  # not vacuous
    assert {_setting_of(c) for c in _VARIANT_CODES} <= LIMIT_SETTINGS
    assert {_PREFIX + s.replace("_", "-") for s in SETTING_VARIANTS} == set(
        _VARIANT_CODES
    )


@pytest.mark.parametrize("setting", _CAP_SETTINGS)
def test_each_size_setting_has_a_variant_and_a_reason(setting: str) -> None:
    code = _PREFIX + setting.replace("_", "-")
    assert code in MESSAGES
    assert set(_CAPS) == set(_CAP_SETTINGS)
    assert CATALOGUE_TO_REASON[code] == setting_reason(setting)
    assert CATALOGUE_TO_REASON[code] == "over-" + setting.replace("_", "-")


@pytest.mark.parametrize("setting", _BARE_LIMITS)
def test_a_bare_limit_has_its_reason_and_no_variant_yet(setting: str) -> None:
    assert setting in LIMIT_SETTINGS
    assert LIMIT_SETTINGS <= set(RUN_SETTING_NAMES)
    assert setting_reason(setting) in REASONS
    assert setting_reason(setting) == "over-" + setting.replace("_", "-")
    assert _PREFIX + setting.replace("_", "-") not in MESSAGES
    assert setting not in SETTING_VARIANTS


@pytest.mark.parametrize("setting", sorted(_CAPS))
def test_a_cap_with_a_setting_warns_by_its_variant(
    caplog: pytest.LogCaptureFixture, setting: str
) -> None:
    with caplog.at_level(logging.WARNING, logger=_LOG.name):
        warn_over_cap(_LOG, _CAPS[setting], "x", _OUTCOMES.get(setting, "skipped"))
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == _PREFIX + setting.replace("_", "-")
    assert _CAPS[setting].purpose in record.getMessage()  # as the setting


@pytest.mark.parametrize(
    ("setting", "outcome", "line"),
    [
        (
            "reader_field_limit",
            "no label recorded",
            "FORMAT=gguf FILE=x: larger than the 5-byte GGUF-string cap; "
            "no label recorded",
        ),
        (
            "reader_model_limit",
            _NOT_READ,
            "FORMAT=keras FILE=x: larger than the 5-entry ZIP-archive cap; "
            "metadata not read",
        ),
    ],
)
def test_a_reader_s_cap_keeps_its_own_name_and_unit_in_the_family_s_words(
    caplog: pytest.LogCaptureFixture, setting: str, outcome: str, line: str
) -> None:
    """The variant's line reads as the bare ``over-cap`` line of the same
    cap: only the code tells them apart."""
    cap = _CAPS[setting]
    with caplog.at_level(logging.WARNING, logger=_LOG.name):
        warn_over_cap(_LOG, cap, "x", outcome)
        warn_over_cap(_LOG, replace(cap, setting=None), "x", outcome)
    variant, bare = caplog.records
    assert variant.getMessage() == bare.getMessage() == line
    assert getattr(bare, CODE_ATTR) == "over-cap"
    assert getattr(variant, CODE_ATTR) == _PREFIX + setting.replace("_", "-")
    assert over_cap_of(variant) == (cap, outcome)


def test_a_file_beside_a_model_has_the_variant_s_second_line(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """As the whole model's, it reads as the bare line of the same cap."""
    cap = replace(_CAPS["reader_model_limit"], model_format=None)
    with caplog.at_level(logging.WARNING, logger=_LOG.name):
        warn_over_cap(_LOG, cap, "x", COMPANION_NOT_READ)
        warn_over_cap(_LOG, replace(cap, setting=None), "x", COMPANION_NOT_READ)
    variant, bare = caplog.records
    assert (
        variant.getMessage()
        == bare.getMessage()
        == ("FILE=x: larger than the 5-entry ZIP-archive cap; no fact read from it")
    )
    assert getattr(variant, CODE_ATTR) == "over-cap/reader-model-limit"
    assert over_cap_of(variant) == (cap, COMPANION_NOT_READ)


@pytest.mark.parametrize(
    ("cap", "outcome", "package"),
    [
        (Cap(5, "byte", "x", setting="reader_model_limit"), "skipped", None),
        (
            Cap(5, "byte", "x", subject="DIR", setting="reader_model_limit"),
            COMPANION_NOT_READ,
            None,
        ),
        (Cap(5, "byte", "x", setting="reader_model_limit"), COMPANION_NOT_READ, "p"),
    ],
    ids=["outcome", "subject", "package"],
)
def test_a_companion_line_takes_a_file_and_its_one_outcome(
    caplog: pytest.LogCaptureFixture, cap: Cap, outcome: str, package: str | None
) -> None:
    with pytest.raises(InternalError, match="another line"):
        warn_over_cap(_LOG, cap, "x", outcome, package=package)
    assert not caplog.records


def test_a_cap_without_a_setting_warns_by_the_bare_code(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger=_LOG.name):
        warn_over_cap(_LOG, Cap(5, "byte", "license-detection"), "x")
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "over-cap"


def test_a_cap_of_an_unknown_setting_is_a_programming_error() -> None:
    with pytest.raises(InternalError, match="nope"):
        Cap(5, "byte", "max-x-bytes", setting="nope")


@pytest.mark.parametrize(
    "cap",
    [
        # a model's line, where the setting's variant is a key's line
        Cap(5, "byte", "max-x-bytes", model_format="gguf", setting="dataset_hash_size"),
        # the model-extract variant is a model's line
        Cap(5, "byte", "max-x-bytes", setting="model_extract_size"),
        # a count where the variant counts bytes
        Cap(5, "item", "max-x-bytes", setting="dataset_hash_size"),
        # a reader's limit names its model: a key's line has no variant
        Cap(5, "byte", "GGUF-string", setting="reader_field_limit"),
        Cap(5, "byte", "GGUF-header", setting="reader_model_limit"),
        # a limit on the whole model says one thing was done (here: skipped)
        _CAPS["reader_model_limit"],
    ],
    ids=["model-line", "key-line", "unit", "field-key", "model-key", "outcome"],
)
def test_a_variant_cap_said_in_another_line_is_a_programming_error(
    caplog: pytest.LogCaptureFixture, cap: Cap
) -> None:
    with pytest.raises(InternalError, match="another line"):
        warn_over_cap(_LOG, cap, "x")
    assert not caplog.records


def test_the_words_of_a_whole_model_limit_are_the_scanner_s() -> None:
    assert METADATA_NOT_READ == _NOT_READ
    of_model, of_companion = MESSAGES["over-cap/reader-model-limit"].lines
    assert of_model.template.endswith(" cap; " + _NOT_READ)
    assert of_companion.template.endswith(" cap; " + COMPANION_NOT_READ)


def test_a_line_of_another_family_can_carry_the_cap_it_cut_at() -> None:
    cap = Cap(500, "character", "raw-model-config")
    record = logging.LogRecord("x", logging.WARNING, "f", 1, "m", None, None)
    assert reached_cap_of(record) is None
    for name, value in reached_cap(cap).items():
        setattr(record, name, value)
    assert reached_cap_of(record) is cap
    assert over_cap_of(record) is None

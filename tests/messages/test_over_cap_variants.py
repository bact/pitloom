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

import pytest

from pitloom.core.claim import CATALOGUE_TO_REASON, REASONS
from pitloom.core.internal_error import InternalError
from pitloom.core.run_settings import (
    RUN_SETTING_NAMES,
    SETTING_HUB_FETCH_LIMIT,
    SETTING_HUB_TIMEOUT,
    SETTING_MODEL_READER,
    setting_reason,
)
from pitloom.logging_config import CODE_ATTR
from pitloom.messages._catalogue import MESSAGES
from pitloom.messages._over_cap import SETTING_VARIANTS
from pitloom.messages.files import Cap, warn_over_cap

_LOG = logging.getLogger("pitloom.test_over_cap_variants")
_PREFIX = "over-cap/"
#: Each variant's code, the setting it names.
_VARIANT_CODES = sorted(code for code in MESSAGES if code.startswith(_PREFIX))
#: The limits of the Hugging Face Hub route: each has its reason in the
#: SBOM, and its line keeps the code it had (the bare ``over-cap``,
#: ``download-timeout``) until the catalogue names it for its setting.
_HUB_LIMITS = (SETTING_HUB_FETCH_LIMIT, SETTING_HUB_TIMEOUT)
#: Every size setting of the run record with a variant: the readers
#: setting is no cap.
_CAP_SETTINGS = [
    s for s in RUN_SETTING_NAMES if s not in (SETTING_MODEL_READER, *_HUB_LIMITS)
]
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
    "size_number_limit": Cap(
        5, "item", "canonical-JSON-integer", "FIELD", setting="size_number_limit"
    ),
}


def _setting_of(code: str) -> str:
    return code.removeprefix(_PREFIX).replace("-", "_")


def test_each_variant_is_a_setting_of_the_run_record() -> None:
    assert _VARIANT_CODES  # not vacuous
    assert {_setting_of(c) for c in _VARIANT_CODES} <= set(RUN_SETTING_NAMES)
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


@pytest.mark.parametrize("setting", _HUB_LIMITS)
def test_a_hub_limit_has_its_reason_and_no_variant_yet(setting: str) -> None:
    assert setting in RUN_SETTING_NAMES
    assert setting_reason(setting) in REASONS
    assert setting_reason(setting) == "over-" + setting.replace("_", "-")
    assert _PREFIX + setting.replace("_", "-") not in MESSAGES
    assert setting not in SETTING_VARIANTS


@pytest.mark.parametrize("setting", sorted(_CAPS))
def test_a_cap_with_a_setting_warns_by_its_variant(
    caplog: pytest.LogCaptureFixture, setting: str
) -> None:
    with caplog.at_level(logging.WARNING, logger=_LOG.name):
        warn_over_cap(_LOG, _CAPS[setting], "x")
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == _PREFIX + setting.replace("_", "-")
    assert _CAPS[setting].purpose in record.getMessage()  # as the setting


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
    ],
    ids=["model-line", "key-line", "unit"],
)
def test_a_variant_cap_said_in_another_line_is_a_programming_error(
    caplog: pytest.LogCaptureFixture, cap: Cap
) -> None:
    with pytest.raises(InternalError, match="another line"):
        warn_over_cap(_LOG, cap, "x")
    assert not caplog.records

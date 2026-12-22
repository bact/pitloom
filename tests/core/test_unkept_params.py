# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.unkept_params`: the one reading of a
``code`` or ``model_key`` parameter, and the texts it masks or strips.

See also: tests/export/test_spdx3_credentials_mask.py (which strings of an
SBOM it is given) and tests/core/test_base_model_key.py (an identity).
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from pitloom.core.iri import doc_namespace
from pitloom.core.models import generate_spdx_id
from pitloom.core.unkept_params import (
    holds_mask,
    mask_located,
    mask_unkept,
    mask_value,
    strip_unkept,
    without_mint,
)
from tests._linear_time import assert_linear_time

#: A linear-time bound depends on the machine: run on every OS.
pytestmark = pytest.mark.platform

_UUID = "427ac392-2e8a-53dd-99f7-c6f3177f6996"
_H = "https://h/m"

#: A value, and the same masked.
MASKED = {
    "query": (f"{_H}?code=S&x=1", f"{_H}?code=***&x=1"),
    "fragment": (f"{_H}#code=S#x", f"{_H}#code=***#x"),
    "path-parameter": (f"{_H};code=S", f"{_H};code=***"),
    "over-a-semicolon": (f"{_H}?code=S;T 'x'&y=1", f"{_H}?code=***&y=1"),
    "over-an-encoded-amp": (f"{_H}?code=ab%26S&x=1", f"{_H}?code=***&x=1"),
    "over-a-second-mark": (f"{_H}?code=S?T", f"{_H}?code=***"),
    "in-another-value": (f"{_H}?a=b?code=S&x=1", f"{_H}?a=b?code=***&x=1"),
    "two": (f"{_H}?code=S#modelKey=T", f"{_H}?code=***#modelKey=***"),
    "gguf-title": ("acme/org?Model Key=S", "acme/org?Model Key=***"),
    "plus": ("org/d?model+key=S", "org/d?model+key=***"),
    "joined": ("org/d?MODELKEY=S", "org/d?MODELKEY=***"),
    "index": (f"{_H}?code[x y]=S&code[]=T", f"{_H}?code[x y]=***&code[]=***"),
    "encoded-name": (f"{_H}?%2563ode=S", f"{_H}?%2563ode=***"),
    "encoded-equals": (f"{_H}?code%3DS&x=1", f"{_H}?code%3D***&x=1"),
    "encoded-url": (
        "https://h/r?u=https%3A%2F%2Fx%3Fcode%3DS%26id%3D1&y=2",
        "https://h/r?u=https%3A%2F%2Fx%3Fcode%3D***%26id%3D1&y=2",
    ),
    "encoded-deeper-amp": ("m%3Fcode=S%2526T%26x", "m%3Fcode=***%26x"),
    "line-break-in-name": (f"{_H}?co\nde=S", f"{_H}?co\nde=***"),
    "format-character": (f"{_H}?co\u200bde=S", f"{_H}?co\u200bde=***"),
    "escaped-character": (f"{_H}?co\\u202ede=S", f"{_H}?co\\u202ede=***"),
    "full-width-name": (f"{_H}?\uff43ode=S", f"{_H}?\uff43ode=***"),
    "version": ("1.0?code=S", "1.0?code=***"),
    "given-number": (f"{_H}?code=S-1", f"{_H}?code=***"),
    "mask-and-more": (f"{_H}?code=***S", f"{_H}?code=***"),
}

#: A value with nothing to mask.
LEFT = {
    "empty": f"{_H}?code=",
    "no-value": f"{_H}?code",
    "masked": f"{_H}?code=***&x=1",
    "minted-id": f"https://d/x%3Fcode=***-{_UUID}#Agent-o%3Fmodel_key=***-2",
    "no-parameter": "code=S",
    "another-name": f"{_H}?a.code=S&zip-code=T&barcode=U&sort_key=V",
    "token": f"{_H}?code=S&token=T",
    "password": "https://u:p@h/m?code=S",
    "account": "https://bob@h/m?model_key=S",
    "escaped-token": f"{_H}?code=S&to\\u202eken=T",
    "many-marks": f"{_H}?q=" + "?" * 17 + "code=S",  # read as a secret
    "url-in-a-name": "the model https://u:p@h/m?code=S",
    "token-in-a-name": "acme/org?code=S&token=T",
}


@pytest.mark.parametrize(("text", "masked"), MASKED.values(), ids=MASKED)
def test_a_value_is_masked_whole_once(text: str, masked: str) -> None:
    assert mask_value(text) == mask_unkept(text) == masked
    assert mask_value(masked) == masked
    assert holds_mask(masked)
    assert strip_unkept(text) == strip_unkept(masked)
    assert "=***" not in strip_unkept(masked)


@pytest.mark.parametrize("text", LEFT.values(), ids=LEFT)
def test_a_value_with_nothing_to_mask_or_another_credential_stays(text: str) -> None:
    assert mask_value(text) == text


def test_the_name_alone_is_left_of_a_stripped_parameter() -> None:
    text = "https://u:pw@e.org/get?code=A&id=3&token=T;x#code=&y"
    assert strip_unkept(text) == "https://u:pw@e.org/get?code&id=3&token=T;x#code&y"


def test_a_path_is_no_url() -> None:
    for path in ("pkg/m?code=1.gguf", "C:\\m;code=1.py", "/a/m#code=1"):
        assert mask_located(path) == path
    assert mask_located(f" {_H}?code=S") == f" {_H}?code=***"


def test_an_id_is_made_of_the_name_as_stated() -> None:
    """The number or UUID an id ends in is kept, by the mask too."""
    name = "acme/org?Model Key=SECRET"
    namespace = doc_namespace(name, _UUID)
    made = generate_spdx_id(f"Agent-{name}", doc_name=name, doc_uuid=_UUID)
    assert namespace.endswith(f"/acme%2Forg%3FModel%20Key=***-{_UUID}")
    assert made == f"{namespace}#Agent-acme%2Forg%3FModel%20Key=***-1"
    assert mask_unkept(made) == made
    assert without_mint(made) == made.replace(f"-{_UUID}", "").removesuffix("-1")
    kept = f"{name}&token=T"
    assert doc_namespace(kept, _UUID).endswith(f"Key=SECRET&token=T-{_UUID}")


@pytest.mark.parametrize(
    "make",
    [
        lambda n: f"{_H}?" + "a=b?code=c&" * (n // 11),
        lambda n: f"{_H}?" + "?" * n,
        lambda n: f"{_H}?" + "%25" * (n // 3) + "3F",
        lambda n: f"{_H}?a" + "%3F" * (n // 3),
        lambda n: f"{_H}%3Fcode=" + "%2526" * (n // 5),
        lambda n: f"{_H}?" + "a" * n,
        lambda n: f"{_H}?" + "code " * (n // 5) + "=S",
        lambda n: f"{_H}?" + "%3Fcode%3D%26" * (n // 13),
    ],
    ids=[
        *("nested", "marks", "percents", "encoded-marks", "deeper-ends"),
        *("no-equals", "spaces", "empty-values"),
    ],
)
def test_the_reading_is_linear(make: Callable[[int], str]) -> None:
    assert_linear_time(mask_unkept, make, 20_000)

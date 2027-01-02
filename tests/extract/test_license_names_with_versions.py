# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Names of licences with a version, as projects on PyPI write them, beside the
classifier or the file of the same licences; and files that name no licence.

See also: test_license_parts_and_pages.py and test_license_short_files.py.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

import pytest

from pitloom.extract._license_value_names import names_one_of
from pitloom.extract._license_words_beside import (
    is_notice_alone,
    tells_licence_beside,
)
from pitloom.logging_config import CODE_ATTR
from tests._root_licence import ROUTES, Sources, folded, said

pytestmark = pytest.mark.platform

_TROVE = "License :: OSI Approved :: "
_APACHE, _MIT = f"{_TROVE}Apache Software License", f"{_TROVE}MIT License"
_LGPL2 = f"{_TROVE}GNU Lesser General Public License v2 (LGPLv2)"
_EPL = (
    "This program is made available under the terms of the Eclipse Public License v{} "
    "which accompanies it, at http://www.eclipse.org/legal/epl-v{}.html"
)
_CODE = "The code is MIT licensed."


@pytest.mark.parametrize(
    ("licence", "name", "expected"),
    [
        ("LGPL-2.0", "LGPLv2", True),
        ("LGPL-2.0", "LGPL-2", True),
        ("LGPL-2.0", "LGPL2 License", True),
        ("LGPL-2.0", "LGPLv3", False),
        ("OFL-1.1", "SIL OFL V1.1", True),
        ("OFL-1.1", "SIL OFL V1.0", False),
        ("MIT", "MIT-0", False),
        ("MPL-2.0", "https://www.mozilla.org/en-US/MPL/2.0/", True),
    ],
)
def test_a_name_with_its_version(licence: str, name: str, expected: bool) -> None:
    assert names_one_of(name, [licence]) is expected


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("value", "troves"),
    [
        ("LGPLv2", [_LGPL2]),
        ("MIT / Apache 2.0", [_MIT, _APACHE]),
        ("MIT -or- Apache License 2.0", [_MIT, _APACHE]),
        ("MIT, BSD 3-Clause", [_MIT, f"{_TROVE}BSD License"]),
        ("MIT License\nApache License 2.0", [_MIT, _APACHE]),
    ],
    ids="lgpl slash or-with-hyphens clauses lines".split(),
)
def test_a_value_and_the_classifiers_of_the_same_licences(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    route: str,
    value: str,
    troves: list[str],
) -> None:
    listed = ", ".join(f'"{one}"' for one in troves)
    sources = Sources(
        f'license = {{text = """{value}"""}}\nclassifiers = [{listed}]\n',
        folded(value.encode()) + "".join(f"Classifier: {one}\n" for one in troves),
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found = said(ROUTES[route](tmp_path, sources))
    codes = {getattr(one, CODE_ATTR, None) for one in caplog.records}
    assert "metadata-conflict" not in codes
    assert found.concluded == (["LGPL-2.0-only"] if value == "LGPLv2" else [])


@pytest.mark.parametrize(
    ("licence", "text", "expected"),
    [
        ("EPL-1.0", _EPL.format("1.0", "10"), True),
        ("EPL-2.0", _EPL.format("2.0", "20"), True),
        ("EPL-1.0", _EPL.format("2.0", "20"), False),
        ("MIT", f"{_CODE} Model: Llama 3.1 Community License", False),
        ("MIT", f"{_CODE} The models are under the Llama 3 Community License.", False),
        ("MIT", f"{_CODE} These weights have the llama2 license.", False),
        ("MIT", f"{_CODE} The checkpoints are subject to that of the base.", False),
        ("MIT", "MIT License. This model is released under the license below.", True),
        ("MIT", "MIT License. Model weights license: MIT", True),
    ],
    ids="epl-1 epl-2 epl-other label models these subject below own".split(),
)
def test_a_page_with_no_point_and_the_terms_of_a_model(
    licence: str, text: str, expected: bool
) -> None:
    assert tells_licence_beside(text, [licence], []) is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("YEAR: 2013-2020\nCOPYRIGHT HOLDER: Plotly, Inc.", True),
        ("YEAR: 2020\nCOPYRIGHT HOLDER: Ann\nORGANIZATION: Acme", True),
        ("YEAR: 2020\nCOPYRIGHT HOLDER: Ann. Do not sell.", False),
        ("YEAR: 2020, ask first\nCOPYRIGHT HOLDER: Ann", False),
        ("(c) Acme Corp 2022", True),
        ("Copyright Acme Corp\nAll rights reserved.", True),
        ("Copyright Acme. Do not sell.", False),
    ],
)
def test_copyright_lines_with_no_year_after_the_sign(text: str, expected: bool) -> None:
    assert is_notice_alone(text) is expected


@pytest.mark.parametrize("unit", ["\u00a9", "(c)", "weights Aa b ", "epl-v10.html "])
def test_a_long_run_is_read_in_linear_time(unit: str) -> None:
    text = unit * (500_000 // len(unit))
    started = time.monotonic()
    tells_licence_beside(f"MIT License\n{text} license", ["MIT"], [])
    assert time.monotonic() - started < 20

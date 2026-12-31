# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether the licence a model states, when it is no SPDX id, is another than
those of its licence files.

See also: test_model_licence_conflict.py (a file and a card) and
tests/assemble/test_model_own_words.py (what the SBOM holds then).
"""

from __future__ import annotations

import pytest

from pitloom.extract._model_licence_names import states_another_licence

_HUB = "llama2 llama3.1 gemma openrail++ creativeml-openrail-m proprietary"


@pytest.mark.parametrize("found", ["Apache-2.0", "MIT", "GPL-3.0-only"])
@pytest.mark.parametrize(
    "stated",
    [
        *_HUB.split(),
        "Acme Model Licence",
        "research only",
        "https://acme.example/llama3/license/",
    ],
)
def test_a_name_of_its_own_is_another_licence(stated: str, found: str) -> None:
    assert states_another_licence(stated, [found], ["LICENSE"])


@pytest.mark.parametrize(
    ("stated", "found"),
    [
        ("mit", "MIT"),
        ("mit license", "MIT"),
        ("MIT License (see LICENSE)", "MIT"),
        ("MIT/X11", "MIT"),
        ("apache", "Apache-2.0"),
        ("apache 2.0", "Apache-2.0"),
        ("Apache License 2.0", "Apache-2.0"),
        ("Apache Software License", "Apache-2.0"),
        ("GNU GPL 3", "GPL-3.0-only"),
        ("GPL 3 or later", "GPL-3.0-only"),
        ("GNU General Public License, version 3", "GPL-3.0-only"),
        ("MIT, see LICENSE and README", "MIT"),
        ("bsd", "BSD-3-Clause"),
        ("CC-BY-NC", "CC-BY-NC-4.0"),
    ],
)
def test_a_name_of_the_licence_found_is_not(stated: str, found: str) -> None:
    assert not states_another_licence(stated, [found], ["LICENSE"])
    assert not states_another_licence(stated, ["ISC", found], ["LICENSE"])


_CC = "Creative Commons Attribution"


@pytest.mark.parametrize(
    ("stated", "found"),
    [
        (f"{_CC}-NonCommercial 4.0 International", "CC-BY-NC-4.0"),
        (f"{_CC}-ShareAlike 4.0 International", "CC-BY-SA-4.0"),
        ("Attribution-NonCommercial 4.0 International", "CC-BY-NC-4.0"),
        (_CC, "CC-BY-4.0"),
        ("Apache License Version 2.0, January 2004", "Apache-2.0"),
        ("ASL 2.0", "Apache-2.0"),
        ("Released under the MIT License", "MIT"),
        ("Expat", "MIT"),
        (
            "GNU General Public License, version 3 or any later version",
            "GPL-3.0-or-later",
        ),
        ("https://www.apache.org/licenses/", "Apache-2.0"),
        ("https://mit-license.org", "MIT"),
        ("https://www.gnu.org/licenses/gpl-3.0.en.html", "GPL-3.0-only"),
        ("\uff08MIT\uff09", "MIT"),
        ("Custom Terms", "MIT"),
    ],
    ids=lambda text: ascii(text)[:24],
)
def test_a_name_or_a_page_of_the_licence_found_is_not(stated: str, found: str) -> None:
    assert not states_another_licence(stated, [found], ["LICENSE"])


@pytest.mark.parametrize(
    ("stated", "found"),
    [
        (f"{_CC}-NonCommercial 4.0 International", "CC-BY-4.0"),
        (_CC, "CC-BY-NC-4.0"),
        (f"{_CC} 3.0", "CC-BY-4.0"),
        ("ASL 1.1", "Apache-2.0"),
        ("GNU General Public License, version 2", "GPL-3.0-only"),
        ("https://www.gnu.org/licenses/gpl-2.0.en.html", "GPL-3.0-only"),
        ("https://www.apache.org/licenses/", "MIT"),
        # more than the licence found, in any script
        ("MIT \u975e\u5546\u7528", "MIT"),
        ("MIT\u975e\u5546\u7528", "MIT"),
        ("MIT/\u975e", "MIT"),
        ("MIT\uff0c\u975e\u5546\u7528", "MIT"),
        ("Apache 2.0 \u9644\u52a0\u6761\u6b3e", "Apache-2.0"),
        ("MIT \u0438 \u043e\u0433\u0440\u0430\u043d\u0438\u0447", "MIT"),
        ("MIT, other terms available", "MIT"),
    ],
    ids=lambda text: ascii(text)[:24],
)
def test_more_than_the_licence_found_is_another(stated: str, found: str) -> None:
    assert states_another_licence(stated, [found], ["LICENSE"])


def test_with_no_database_a_name_of_the_list_is_not_known(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for module in ("_license_words", "_model_licence_names"):
        name = f"pitloom.extract.{module}.ask_detector"
        monkeypatch.setattr(name, lambda *_, **__: None)
    assert states_another_licence(_CC, ["CC-BY-4.0"], ["LICENSE"])


@pytest.mark.parametrize("join", [" and ", " & ", ", ", " or ", "/"])
def test_one_of_several_that_is_not_found_is_another(join: str) -> None:
    for stated in (f"MIT{join}Acme Model Licence", f"Acme Model Licence{join}MIT"):
        assert states_another_licence(stated, ["MIT"], ["LICENSE"])
    both = f"MIT{join}Apache"
    assert not states_another_licence(both, ["Apache-2.0", "MIT"], ["LICENSE"])


@pytest.mark.parametrize(
    ("stated", "found"),
    [
        ("GNU GPL 2", "GPL-3.0-only"),
        ("modified-mit", "MIT"),
        ("apache-2.0-with-restrictions", "Apache-2.0"),
        ("CC-BY", "CC-BY-NC-4.0"),
        ("bsd", "MIT"),
    ],
)
def test_a_name_that_holds_that_of_the_licence_found_is(
    stated: str, found: str
) -> None:
    assert states_another_licence(stated, [found], ["LICENSE"])


@pytest.mark.parametrize(
    "stated",
    [
        "other",
        "unknown",
        "N/A",
        "Dual",
        "open source",
        "see LICENSE",
        "See the LICENSE.txt file for details.",
        "https://acme.example/m/blob/main/LICENSE",
        "?",
    ],
)
def test_a_value_that_names_no_licence_is_not(stated: str) -> None:
    assert not states_another_licence(stated, ["MIT"], ["LICENSE"])


def test_an_id_is_compared_by_the_rules_of_a_project() -> None:
    assert not states_another_licence("GPL-2.0-only", ["MIT"], ["LICENSE"])


def test_with_no_licence_found_there_is_none_to_differ_from() -> None:
    assert not states_another_licence("llama3", [], ["LICENSE"])

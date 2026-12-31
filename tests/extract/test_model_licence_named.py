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

from pitloom.extract._model_licence_conflict import states_another_licence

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

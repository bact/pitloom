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

import time

import pytest

from pitloom.extract._license_value_names import (
    licences_agree,
    names_one_of,
    spelling,
    states_another_licence,
)

_GPL = "GNU General Public License, version 3"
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
        ("MIT License, http://www.opensource.org/licenses/mit-license.php", "MIT"),
        ("http://www.opensource.org/licenses/bsd-license.php", "BSD-3-Clause"),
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
    for module in ("_license_words", "_license_value_names"):
        name = f"pitloom.extract.{module}.ask_detector"
        monkeypatch.setattr(name, lambda *_, **__: None)
    assert states_another_licence("Academic Free License", ["AFL-3.0"], ["LICENSE"])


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


@pytest.mark.parametrize(
    ("stated", "found", "differs"),
    [
        # read by a project's rules, with the variant
        (f"{_GPL} or later", "GPL-3.0", False),
        (f"{_GPL} or later", "GPL-3.0-or-later", False),
        (f"{_GPL}, or (at your option) any later version", "GPL-3.0", False),
        (f"{_GPL} +", "GPL-3.0", False),
        (f"{_GPL} only", "GPL-3.0", False),
        (f"{_GPL} only", "GPL-3.0-or-later", True),
        (f"{_GPL} or later", "GPL-3.0-only", True),
        (f"{_GPL} or later", "GPL-2.0", True),
        # not read
        (f"{_GPL} later", "GPL-3.0", True),
        ("GPLv3 and up", "GPL-3.0", True),
        # of no GNU licence
        ("MIT later", "MIT", False),
        ("CC BY 4.0 +", "CC-BY-4.0", False),
        ("ASL 2.0 or later", "Apache-2.0", True),
        (f"{_GPL} later", "GPL-3.0-only", True),
        (f"{_GPL} later", "GPL-3.0-or-later", False),
        (f"any later version of the {_GPL}", "GPL-3.0", True),
        (f"only the {_GPL}", "GPL-3.0", False),
        (f"only the {_GPL}", "GPL-3.0-or-later", True),
        (_GPL, "GPL-3.0-or-later", False),
        ("GNU GPL, version 3 or later", "GPL-3.0", False),
    ],
)
def test_the_later_versions_are_told_from_one_only(
    stated: str, found: str, differs: bool
) -> None:
    assert states_another_licence(stated, [found], ["LICENSE"]) is differs
    assert names_one_of(stated, [found]) is not differs


@pytest.mark.parametrize(
    ("stated", "differs"),
    [
        ("Proprietary, see https://acme.example/LICENSE", True),
        ("MIT, see https://acme.example/terms", True),
        ("MIT, see https://acme.example/LICENSE.", False),
        ("see https://acme.example/LICENSE/", False),
        ("MIT License (https://opensource.org/licenses/MIT)", False),
        ("[MIT](https://opensource.org/licenses/MIT)", False),
        ("MIT (https://www.apache.org/licenses/)", True),
    ],
)
def test_words_beside_a_link_are_read_too(stated: str, differs: bool) -> None:
    assert states_another_licence(stated, ["MIT"], ["LICENSE"]) is differs


@pytest.mark.parametrize(("spaces", "differs"), [(180, False), (181, True)])
def test_a_text_longer_than_a_name_is_another_licence(
    spaces: int, differs: bool
) -> None:
    text = f"Expat, see{' ' * spaces}(LICENSE)"
    assert states_another_licence(text, ["MIT"], ["LICENSE"]) is differs
    assert names_one_of(text, ["MIT"]) is not differs


_RUNS = ["-", " ", "9", "\0", "(", " ,", "v9", " or", "w://"]


@pytest.mark.parametrize("run", _RUNS, ids=ascii)
def test_a_long_run_of_one_sign_takes_no_longer(run: str) -> None:
    """A bound far above what it takes, and far below what a scan of the run from
    each of its places does."""
    text = f"MIT{run * (100_000 // len(run))}x"
    start = time.monotonic()
    assert states_another_licence(text, ["MIT"], ["LICENSE"])
    assert not licences_agree(text, "MIT")
    assert time.monotonic() - start < 15


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("MIT License", "mit"),
        ("MIT-Licence. ", "mit"),
        ("License", "license"),
        ("MITLicense", "mitlicense"),
        ("MIT License 2", "mitlicense2"),
        ("C+License", "c+license"),
    ],
)
def test_a_name_is_compared_without_its_last_word_license(text: str, name: str) -> None:
    assert spelling(text) == name


def test_with_no_licence_found_there_is_none_to_differ_from() -> None:
    assert not states_another_licence("llama3", [], ["LICENSE"])


@pytest.mark.parametrize(
    ("text", "licence"),
    [
        ("Creative Commons Attribution 3.0 Austria (see LICENSE)", "CC-BY-3.0-AT"),
        ("The BSD 3-Clause No Nuclear License", "BSD-3-Clause-No-Nuclear-License"),
        (
            "Mozilla Public Licence 2.0 (no copyleft exception)",
            "MPL-2.0-no-copyleft-exception",
        ),
    ],
)
def test_no_word_of_the_listed_name_denies(text: str, licence: str) -> None:
    assert names_one_of(text, [licence])
    assert not states_another_licence(text, [licence], ["LICENSE"])
    assert not names_one_of(text, ["MIT"])

# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence statements of real licence files, read by the real
LicenseID with its database: a drift guard for the rows the other tests
write by hand (license_statement_rows.py), and the owner's example end to
end.

See also: test_license_statement.py, test_license_conclude.py;
tests/fixtures/license-texts/README.md (the files).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from licenseid import get_default_db_path

from pitloom.extract._license_conclude import (
    SOLE_STATEMENT,
    STATEMENT_BLOCKS,
    STATEMENTS_DIFFER,
    conclude,
)
from pitloom.extract._license_rules import TEXT_VARIANT, VARIANT_DEFAULT
from pitloom.extract._license_statement import (
    ID,
    MATCHED,
    NEAR_MISS,
    NO_MATCH,
    NOTICE,
    READ,
    SEVERAL_TEXTS,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from tests._root_licence import MIT_TEXT

# Reads files and LicenseID's database: run on every operating system.
pytestmark = pytest.mark.platform

_CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "license-texts"
_FILE = StatementSource("LICENSE", "LICENSE")
#: The GPL 2 notice of a source file, as the licence's own appendix words it.
_OR_LATER_NOTICE = """\
This program is free software; you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation; either version 2 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
"""
_GRANT = (
    "Permission is hereby granted, free of charge, to any person obtaining "
    'a copy of this software and associated documentation files (the "Software"), '
    "to deal in the Software without restriction"
)


@pytest.fixture(name="_database", autouse=True)
def _database_fixture() -> None:
    """Skip when the LicenseID database is not built (``licenseid update
    --source packaged``); one that exists and cannot be read must fail."""
    if not Path(get_default_db_path()).exists():
        pytest.skip("licenseid database not built -- run 'licenseid update'")


def _read(text: str) -> LicenseStatement:
    found = read_statement(text, _FILE)
    assert found is not None
    return found


def _corpus(name: str) -> str:
    return (_CORPUS / name).read_bytes().decode("utf-8")


@pytest.mark.parametrize(
    ("name", "expression", "same_text"),
    [
        ("six-1.17.0-LICENSE", "MIT", ()),
        ("pylint-4.1.1-LICENSE", "GPL-2.0", ("GPL-2.0-only", "GPL-2.0-or-later")),
        ("astroid-4.3.2-LICENSE", "LGPL-2.1", ("LGPL-2.1-only", "LGPL-2.1-or-later")),
        ("fickling-0.1.13-LICENSE", "LGPL-3.0", ("LGPL-3.0-only", "LGPL-3.0-or-later")),
    ],
    ids=["mit", "gpl-2", "lgpl-2.1", "lgpl-3"],
)
def test_a_real_text_declares_no_variant(
    name: str, expression: str, same_text: tuple[str, ...]
) -> None:
    """The GPL 2 text with its appendix states no variant: ``GPL-2.0``,
    where 0.25.2 reads ``GPL-2.0-only`` (D1)."""
    found = _read(_corpus(name))
    assert (found.method, found.outcome, found.expression) == (MATCHED, ID, expression)
    assert found.same_text == same_text
    assert found.exact is False and found.coverage == 1.0
    assert found.similarity is not None and found.similarity > 0.97


@pytest.mark.parametrize(
    ("name", "candidates"),
    [
        (
            "numpy-2.5.5-LICENSE",
            ("BSD-3-Clause", "BSD-3-Clause-Open-MPI", "GPL-3.0"),
        ),
        ("types-setuptools-84.2.0.20261122-LICENSE", ("Apache-2.0", "MIT")),
        ("python-dateutil-4.0.0-LICENSE", ("Apache-2.0", "BSD-3-Clause")),
    ],
    ids=["numpy", "types-setuptools", "dateutil"],
)
def test_a_real_file_of_several_texts(name: str, candidates: tuple[str, ...]) -> None:
    found = _read(_corpus(name))
    assert (found.outcome, found.expression) == (SEVERAL_TEXTS, None)
    assert found.candidates == candidates


def test_real_outcomes_that_declare_nothing_or_little() -> None:
    """A notice alone states its variant and is a fragment; a sentence
    many licences hold matches none; a tag is read."""
    notice = _read(_OR_LATER_NOTICE)
    assert (notice.outcome, notice.candidates) == (NOTICE, ("GPL-2.0-or-later",))
    assert notice.variant_stated is True and notice.same_text == ("GPL-2.0-only",)
    assert notice.coverage is not None and notice.coverage < 0.8
    grant = _read(_GRANT)
    assert (grant.outcome, grant.candidates) == (NO_MATCH, ())
    tag = _read("SPDX-License-Identifier: GPL-2.0-only")
    assert (tag.method, tag.outcome, tag.expression) == (READ, ID, "GPL-2.0-only")
    assert (tag.exact, tag.variant_stated) == (True, True)


def test_the_owners_example_with_the_real_reader() -> None:
    """``GPLv2`` declares ``GPL-2.0``; with the GPL 2 text the conclusion
    is ``GPL-2.0-only`` by ``variant-default``; with an "or later" notice
    it is ``GPL-2.0-or-later`` by ``text-variant``."""
    declared = read_statement("GPLv2", StatementSource("project.license"))
    assert declared is not None and declared.expression == "GPL-2.0"
    text = _read(_corpus("pylint-4.1.1-LICENSE"))
    by_default = conclude([declared, text])
    assert (by_default.expression, by_default.rule) == ("GPL-2.0-only", VARIANT_DEFAULT)
    by_words = conclude([declared, _read(_OR_LATER_NOTICE)])
    assert (by_words.expression, by_words.rule) == ("GPL-2.0-or-later", TEXT_VARIANT)
    alone = conclude([_read(_corpus("six-1.17.0-LICENSE"))])
    assert (alone.expression, alone.rule) == ("MIT", SOLE_STATEMENT)


_APACHE_HEADER = """\
Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""
_MPL_1_1_HEADER = """\
The contents of this file are subject to the Mozilla Public License
Version 1.1 (the "License"); you may not use this file except in
compliance with the License. You may obtain a copy of the License at
http://www.mozilla.org/MPL/

Software distributed under the License is distributed on an "AS IS"
basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the
License for the specific language governing rights and limitations
under the License.
"""
_COPYRIGHT = "Copyright 2020 Jane Doe\n\n"


@pytest.mark.parametrize(
    ("text", "declared", "named"),
    [
        (_APACHE_HEADER, "Apache-2.0", "Apache-2.0"),
        (_COPYRIGHT + _APACHE_HEADER, "Apache-2.0", "Apache-2.0"),
        (_COPYRIGHT.replace("\n", "\r\n") + _APACHE_HEADER, "Apache-2.0", "Apache-2.0"),
        (
            "Copyright (c) 2010-2020, Acme Inc. All rights reserved.\n"
            + _APACHE_HEADER,
            "Apache-2.0",
            "Apache-2.0",
        ),
        (_APACHE_HEADER + "\nNo commercial use.\n", None, "Apache-2.0"),
        (
            "Copyright 2020 Jane Doe. Not for commercial use.\n\n" + _APACHE_HEADER,
            None,
            "Apache-2.0",
        ),
        (
            _APACHE_HEADER + "\nCopyright (c) 2020 ACME Corp; no military use\n",
            None,
            "Apache-2.0",
        ),
        (
            "Copyright 2020 ACME Inc. Released Under GPL-2.0\n" + _APACHE_HEADER,
            None,
            "Apache-2.0",
        ),
        ("My Project\n\n" + _APACHE_HEADER, None, "Apache-2.0"),
        (_MPL_1_1_HEADER, "MPL-1.1", "MPL-1.1"),
        (_OR_LATER_NOTICE, "GPL-2.0-or-later", "GPL-2.0-or-later"),
    ],
    ids=[
        "header",
        "copyright",
        "crlf",
        "reserved",
        "restriction",
        "restriction-on-notice-line",
        "restriction-on-notice-line-after",
        "licence-on-notice-line-in-capitals",
        "title",
        "mpl-1.1",
        "gpl-2",
    ],
)
def test_rule_x_with_the_real_reader(
    text: str, declared: str | None, named: str
) -> None:
    """A notice that is the whole file declares its id, a tie at the top
    broken by the licence it names (``Apache-2.0`` with ``FSL-1.1-ALv2``,
    ``MPL-1.1`` with ``NPL-1.1``); three words added, or a title, and it
    declares none (rulings of 2026-12-05 and 2026-12-08)."""
    found = _read(text)
    assert (found.outcome, found.expression) == (NOTICE, declared)
    assert found.candidates == (named,)


_SENTENCE, _URL, _DISCLAIMER = (
    _APACHE_HEADER[: _APACHE_HEADER.index("You may obtain")],
    _APACHE_HEADER[_APACHE_HEADER.index("You may obtain") :].partition("Unless")[0],
    _APACHE_HEADER[_APACHE_HEADER.index("Unless") :],
)


@pytest.mark.parametrize(
    ("part", "declared"),
    [
        (_SENTENCE, "Apache-2.0"),
        (_SENTENCE + _URL, "Apache-2.0"),
        (_SENTENCE.splitlines(keepends=True)[0], None),
        (_DISCLAIMER, None),
        (_SENTENCE + _DISCLAIMER, None),
        (_SENTENCE + _URL + "Have a day.\n", None),
        (_SENTENCE + "Have a day.\n", "Apache-2.0"),
        (_APACHE_HEADER + "\nHave a day.\n", None),
    ],
    ids=[
        "sentence",
        "and-url",
        "line",
        "last",
        "gap",
        "url-more",
        "short-more",
        "more",
    ],
)
def test_a_part_of_a_notice_that_is_the_whole_file(
    part: str, declared: str | None
) -> None:
    """docs/licence-decision-examples.md, "Worked examples": the first sentences
    of the Apache 2.0 notice declare it as the whole does; a line under 100
    characters, a part that names no licence, a gap or three words more do
    not. In under 30 words LicenseID goes by the licence's name, and other
    words change nothing."""
    for text in (part, _COPYRIGHT + part):
        assert _read(text).expression == declared


def test_a_notice_with_a_restriction_blocks_with_the_real_reader() -> None:
    """Ruled 2026-12-07: ``MIT`` stated, the file an Apache header with a
    restriction: nothing is concluded, where a header alone differs."""
    mit = read_statement("MIT", StatementSource("project.license"))
    assert mit is not None
    restricted = conclude([mit, _read(_APACHE_HEADER + "\nNo commercial use.\n")])
    assert (restricted.expression, restricted.reason) == (None, STATEMENT_BLOCKS)
    assert restricted.blocked_by == ("LICENSE",)
    assert conclude([mit, _read(_APACHE_HEADER)]).reason == STATEMENTS_DIFFER


@pytest.mark.parametrize(
    ("tag", "outcome", "method"),
    [("", NEAR_MISS, MATCHED), ("SPDX-License-Identifier: MIT\n\n", ID, READ)],
    ids=["text", "tag"],
)
def test_a_changed_term_is_a_near_miss(tag: str, outcome: str, method: str) -> None:
    """The score stays over the gate (0.99); a tag still decides alone."""
    changed = MIT_TEXT.replace(b"shall be included", b"need not be included")
    assert changed != MIT_TEXT
    found = read_statement(tag + changed.decode(), _FILE)
    assert found is not None
    assert (found.outcome, found.method) == (outcome, method)


def test_an_offer_does_not_hide_a_changed_term() -> None:
    """LicenseID 0.10.6 answers with the licences offered and no text."""
    changed = MIT_TEXT.replace(b"shall be included", b"need not be included")
    offer = "This project is dual licensed under MIT OR ISC.\n\n"
    assert _read(offer + changed.decode()).outcome == NEAR_MISS
    assert _read(offer + changed.decode()).expression is None

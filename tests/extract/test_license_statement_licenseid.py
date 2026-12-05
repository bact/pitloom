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

from pitloom.extract._license_conclude import SOLE_STATEMENT, conclude
from pitloom.extract._license_rules import TEXT_VARIANT, VARIANT_DEFAULT
from pitloom.extract._license_statement import (
    ID,
    MATCHED,
    NOTICE,
    READ,
    SEVERAL_TEXTS,
    TIE,
    LicenseStatement,
    StatementSource,
    read_statement,
)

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
            ("BSD-3-Clause", "BSD-3-Clause-Open-MPI", "GPL-3.0-only"),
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
    many licences hold is a tie of fragments; a tag is read."""
    notice = _read(_OR_LATER_NOTICE)
    assert (notice.outcome, notice.candidates) == (NOTICE, ("GPL-2.0-or-later",))
    assert notice.variant_stated is True and notice.same_text == ("GPL-2.0-only",)
    assert notice.coverage is not None and notice.coverage < 0.8
    tie = _read(_GRANT)
    assert tie.outcome == TIE and {"MIT", "MIT-0"} <= set(tie.candidates)
    assert tie.fragments == tie.candidates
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

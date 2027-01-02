# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Values that name the licence found with words that add nothing to it, and those
with more: forms that packages of PyPI state.

See also: tests/extract/test_license_value_names.py (the names) and
tests/extract/test_license_root.py (a value beside what a project declares).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from pitloom.extract._license_many import FEW
from pitloom.extract._license_value_beside import says_more
from pitloom.extract._license_value_names import read_value, states_another_licence
from tests._root_licence import MIT_TEXT, ROUTES, Sources, said

pytestmark = pytest.mark.platform

_BSD2, _BSD3 = "BSD-2-Clause", "BSD-3-Clause"
_CHARM = (
    "Charm is released under the terms of the [GNU Lesser General Public License v3]."
)
_SEE = "See `LICENSE` file for details."

_PYTHON = "License :: OSI Approved :: Python License (CNRI Python License)"
_MANY = [f"LicenseRef-{number}" for number in range(FEW)]

#: A value, the licence found, and whether the value states another.
_CASES = [
    # a name in use, whole
    ("PSFL", "PSF-2.0", False),
    ("PSFL", "MIT", True),
    ("PSFL-like", "PSF-2.0", True),
    ("ISCL", "ISC", False),
    ("ISCL", "MIT", True),
    ("FreeBSD", _BSD2, False),
    ("FreeBSD License", "BSD-2-Clause-Views", False),
    ("FreeBSD", "BSD-2-Clause-FreeBSD", False),
    ("FreeBSD", _BSD3, True),
    ("FreeBSD and Acme", _BSD2, True),
    # words that point to a file
    ("AGPL, See also LICENSE.txt", "AGPL-3.0", False),
    ("GPL, see also COMMERCIAL.txt", "GPL-3.0", True),
    ("BSD (see source code or LICENCE.txt)", _BSD3, False),
    ("MIT code, Acme docs", "MIT", True),
    # the count of clauses, and the version
    ("BSD (three-clause)", _BSD3, False),
    ("BSD (three-clause)", _BSD2, True),
    ("BSD two clause", _BSD2, False),
    ("BSD two clause", _BSD3, True),
    ("GPL (ver 3)", "GPL-3.0", False),
    ("GPL (ver 3)", "GPL-2.0", True),
    ("Apache ver. 2.0", "Apache-2.0", False),
    ("Apache ver. 2.0", "Apache-1.1", True),
    # a copyright notice after the name
    ("The MIT License (MIT) Copyright \xa9 2017 Ann Example.", "MIT", False),
    ("BSD (see license.txt), Copyright (c) 2000-2025, Acme Inc.", _BSD3, False),
    ("MIT; copyright 2020 onwards Acme", "MIT", False),
    ("MIT (c) 2020 Acme", "MIT", False),
    ("MIT, Copyright 2020 Acme, no sale", "MIT", True),
    ("MIT, Copyright 2020 Acme, GPL", "MIT", True),
    ("(c) 2020 Acme", "MIT", True),
    # what is released under it
    (_CHARM, "LGPL-3.0", False),
    (f"{_CHARM}  {_SEE}", "LGPL-3.0", False),
    (_CHARM, "LGPL-2.1", True),
    ("charm-py is licensed under the MIT license", "MIT", False),
    ("Documentation is released under the MIT license", "MIT", True),
    ("GPL is licensed under the MIT license", "MIT", True),
    ("Charm is distributed under the MIT license, no sale", "MIT", True),
    ("Distributed under the MIT license", "MIT", False),
    ("This project is licensed under the MIT License", "MIT", False),
    ("The software is released under the MIT license", "MIT", False),
    ("This project is licensed under the GPL v3", "GPL-3.0", False),
    ("This project is licensed under the GPL v3", "GPL-2.0", True),
    ("The documentation is licensed under the MIT license", "MIT", True),
    ("The core is licensed under the MIT license", "MIT", True),
    ("Client is licensed under the MIT license", "MIT", True),
    ("MIT License, see LICENSE file in the root directory", "MIT", False),
    ("MIT (Expat)", "MIT", False),
    ("Expat (MIT)", "MIT", False),
    ("MIT (Acme)", "MIT", True),
    ("Acme (MIT)", "MIT", True),
    ("MIT (LGPL)", "MIT", True),
    ("Python Software Foundation License (PSFL)", "PSF-2.0", False),
    ("Apache Software License 2.0 (ASL 2.0)", "Apache-2.0", False),
    # words of a heading or a notice
    ("MIT (see COPYING)", "MIT", False),
    ("Free software: MIT license", "MIT", False),
    ("MIT. All rights reserved.", "MIT", False),
    ("MIT, all rights reserved for Acme", "MIT", True),
    ("MIT License Agreement", "MIT", False),
    ("GNU GENERAL PUBLIC LICENSE Version 2, June 1991", "GPL-2.0-only", False),
    ("New or Modified BSD License", _BSD3, False),
    ("not MIT", "MIT", True),
    # for some only, or with more terms
    ("MIT for one site only", "MIT", True),
    ("MIT only for open source", "MIT", True),
    ("Apache 2.0 for open source use only", "Apache-2.0", True),
    ("MIT only", "MIT", False),
    ("MIT, more terms", "MIT", True),
    ("MIT, see LICENSE for more terms", "MIT", False),
    # a comment
    ("BSD-3-Clause # comment", _BSD3, False),
    ("BSD-3-Clause # keep in sync with setup.py", _BSD3, False),
    ("MIT# keep in sync", "MIT", True),
    ("MIT # never sell it", "MIT", True),
    ("MIT # Apache", "MIT", True),
    ("MIT # not the docs", "MIT", True),
    ("MIT # plus Commons Clause", "MIT", True),
    ("MIT # limited to EU", "MIT", True),
    ("MIT # 30 days trial", "MIT", True),
    ("MIT # for students", "MIT", True),
    ("MIT # GPLv3", "MIT", True),
    ("MIT # \u975e\u5546\u7528", "MIT", True),
    ("BSD-3-Clause  # Example license", _BSD3, False),
    ("MIT # see LICENSE", "MIT", False),
    ("MIT # non-commercial", "MIT", True),
    ("MIT # or GPL", "MIT", True),
    # more than the licence, or another
    ("AGPL 3, EUPL 1.2", "AGPL-3.0", True),
    ("BSD 1", _BSD3, True),
    ("BSD-derived", _BSD3, True),
    ("FSL-1.1-Apache-2.0", "Apache-2.0", True),
    ("GPL-3 LGPL-3", "LGPL-3.0", True),
    ("MIT with Commons Clause", "MIT", True),
    ("Mostly MIT, some GPL/BSD, see LICENSE-other.txt", "MIT", True),
    ("Non-Commercial Academic License (Apache 2.0-based)", "Apache-2.0", True),
    ("apache 3.0", "Apache-2.0", True),
    ("BSD-3-Clause-NonCommercial", _BSD3, True),
]


@pytest.mark.parametrize(("stated", "found", "another"), _CASES)
def test_the_words_beside_the_name(stated: str, found: str, another: bool) -> None:
    assert states_another_licence(stated, [found], ["LICENSE"]) is another


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    ("value", "is_open"),
    [
        ("MIT License (see LICENSE)", False),
        ("This project is licensed under the MIT License", False),
        ("MIT non-commercial", True),
        # a name in use that is of another licence
        ("PSFL", True),
    ],
)
def test_a_package_that_states_more_than_its_licence_file(
    tmp_path: Path, route: str, value: str, is_open: bool
) -> None:
    sources = Sources(
        f'license = {{text = "{value}"}}\n',
        f"License: {value}\n",
        {"LICENSE": MIT_TEXT},
    )
    found = said(ROUTES[route](tmp_path, sources))
    assert found.concluded == ([] if is_open else ["MIT"])
    assert found.declared == (["MIT", value] if is_open else ["MIT"])
    assert found.conflicts == ([["MIT", value]] if is_open else [])


@pytest.mark.parametrize(
    ("value", "found", "label", "expected"),
    [
        ("MIT non-commercial", ["MIT"], "license", True),
        # a text of several lines is read as a licence file in words of its own
        ("MIT\nnon-commercial", ["MIT"], "license", True),
        ("MIT\nsee the file", ["MIT"], "license", False),
        # what a classifier says is of a fixed list
        (_PYTHON, ["PSF-2.0"], "classifiers", False),
        (_PYTHON, ["PSF-2.0"], "license", True),
        # beside many licences each word is not compared
        ("MIT non-commercial", ["MIT", *_MANY[: FEW - 1]], "license", True),
        ("MIT non-commercial", ["MIT", *_MANY[:FEW]], "license", False),
    ],
    ids="more lines two-lines classifier no-classifier few many".split(),
)
def test_a_value_that_says_more_than_its_licence(
    value: str, found: list[str], label: str, expected: bool
) -> None:
    stated = replace(read_value(value), label=label)
    assert says_more(stated, map(read_value, found)) is expected

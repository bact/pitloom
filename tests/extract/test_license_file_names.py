# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which names are those of a licence file.

See also: tests/extract/test_license_detect.py (which are picked, in what
order) and tests/assemble/test_license_files_cap.py (at most how many).
"""

from __future__ import annotations

import pytest

from pitloom.extract._license_file_name import is_licence_file_name, is_of_the_package

# Backslash paths: every system.
pytestmark = pytest.mark.platform

_LICENCE_FILES = """
LICENSE licence.txt COPYING COPYRIGHT.md LICENSES.rst LICENSE_1_0.txt
LICENSE-MIT LICENSE-APACHE LICENSE-APACHE-2.0 LICENSE-2.0 LICENSE-LGPL-2.1.txt
LICENSE.MIT LICENSE.MIT.txt LICENSE.APACHE LICENSE.APACHE2 LICENSE.Apache-2.0
LICENSE.BSD LICENSE.BSD-3-Clause LICENSE.Python COPYING.LESSER COPYING.LIB
COPYING.GPLv3 MIT-LICENSE.txt FONT-LICENSE.txt LICENSE-docs LICENSE-headerless
LICENSE.html licence.HTM LICENSE-MIT.html
RapidFuzz-3.14.5-LICENSE mit.LICENSE apache-2.0.LICENSE
pkg-1.0.dist-info/licenses/vendor/LICENSE.APACHE vendor\\sub\\LICENSE
""".split()
#: The files that state the licence of one other file (REUSE).
_SIDECARS = """
uv.lock.license logo.png.license .gitignore.license setup.py.LICENSE
demo-1.2.licence LICENSE.license LICENSE.txt.license
""".split()
_OTHERS = """
NOTICE NOTICE.txt AUTHORS CHANGELOG.md UNLICENSED LICENSE/README
licenses.json license.py check-license.pl license.ipynb license.mako licenses.db
license.mit.js license.mit-report.py LICENSE.pdf license.xhtml LICENSE.dep5
LICENSE.asc LICENSE.sig LICENSE.sha256
LICENSE.orig LICENSE.txt.rej LICENSE.BAK LICENSE~ LICENSE.txt~ LICENSE.old
LICENSE.MIT.old LICENSE.save LICENSE.swp LICENSE.new .LICENSE.swp .license
LICENSE-HEADER license_header.txt HEADERS-LICENSE license_report.md
license-list.txt check-license LICENSE.eigen
""".split()


@pytest.mark.parametrize("path", _LICENCE_FILES)
def test_the_name_of_a_licence_file(path: str) -> None:
    """Only the last part counts."""
    assert is_licence_file_name(path)


@pytest.mark.parametrize("path", ["", *_SIDECARS, *_OTHERS])
def test_the_name_of_no_licence_file(path: str) -> None:
    """``NOTICE`` is none (ruled 2026-12-08)."""
    assert not is_licence_file_name(path)


def test_a_file_listed_for_one_other_file_is_not_the_package_s() -> None:
    """A name after ``License-File`` is taken as it is listed, but for these."""
    about = ["LICENSE-HEADER", "license_report.md", "LICENSE-LIST.txt"]
    others = ["NOTICE", "AUTHORS.md", "LICENSE-third-party.txt"]
    ours = ["mit.LICENSE", "LICENSE.eigen", "EULA.pdf", "report.txt", "header.md"]
    listed = [*_SIDECARS, *about, *others, *ours]
    assert [one for one in listed if is_of_the_package(one)] == ours

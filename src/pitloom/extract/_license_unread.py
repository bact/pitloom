# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a package has a licence file that was not read: it may state another
licence than the one declared, so none is concluded.

See also: :mod:`pitloom.extract._license_outcomes` (what tells the files that
could not be read) and :mod:`pitloom.extract._license_root` (what asks).
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping
from typing import TYPE_CHECKING, Final

from pitloom.core.lfs_pointer import is_pointer_text, say_license_pointer
from pitloom.core.license_text_ref import is_plain_text
from pitloom.extract._license_file_name import holds_the_licence
from pitloom.extract._license_notice import without_copyright_lines
from pitloom.extract._license_outcomes import POINTER, Unread
from pitloom.extract._license_root_read import RootRead, read_alone
from pitloom.extract._license_statement import NO_MATCH, NOT_READ
from pitloom.extract._license_text_length import MATCH_CAPS, matching_cap
from pitloom.logging_config import details_wanted

if TYPE_CHECKING:
    from pitloom.core.project import ProjectMetadata
    from pitloom.core.stated_licence import StatedLicence


#: What stands for a byte that is no UTF-8.
_LOST: Final = "\ufffd"
#: One that stands alone, or before a year: a copyright sign in Latin-1.
_LOST_SIGN: Final = re.compile(r"(?<!\w)\ufffd(?=\s|\d)")
#: A control character that no text has, or a code that colours one.
_CONTROL: Final = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|[\x00-\x08\x0b\x0e-\x1f\x7f]")
#: A file of no words: a byte order mark of UTF-16, blank space, NULs.
_BLANK: Final = re.compile(r"\ufffd{0,2}[\s\0\ufeff]*")


def say_shipped_pointers(
    unread: Mapping[str, Unread], opening: Collection[str]
) -> None:
    """The line of each Git LFS pointer of a dependency, one of its files *unread*:
    a ``WARNING:`` for one of those *opening* its licence, which leave it with none
    concluded; an ``INFO:`` for another, with ``-v`` only."""
    for file, why in unread.items():
        is_open = file in opening
        if why == POINTER and (is_open or details_wanted()):
            say_license_pointer(file, once=file, shipped=True, licence_open=is_open)


def is_licence_file(read: RootRead) -> bool:
    """Whether *read* is a whole file, not the value of a key of one."""
    return read.statement.path is not None


def is_unread_text(read: RootRead) -> bool:
    """Whether *read* is a text too long to be matched, or a licence file of no plain
    text (a PDF, UTF-16) in which no licence was found, so that nothing tells what it
    says; not a blank one, nor text in Latin-1, or with a stray control character,
    that is short or of copyright lines alone, whose letters tell."""
    text, outcome = read.text, read.statement.outcome
    if read.over_cap in MATCH_CAPS:
        return True
    if not is_licence_file(read) or outcome not in (NO_MATCH, NOT_READ):
        return False
    if is_plain_text(text) or _BLANK.fullmatch(text):
        return False
    letters, strays = _CONTROL.subn("", text)
    letters = _LOST_SIGN.sub("\xa9", letters).replace(_LOST, "e")
    lost = text.count(_LOST) + strays
    if not is_plain_text(letters) or lost * 4 >= len(text):
        return True
    return outcome == NO_MATCH and bool(without_copyright_lines(letters).strip())


def leaves_unread(reads: Iterable[RootRead], metadata: ProjectMetadata) -> bool:
    """Whether a licence file of *metadata*'s package was not read, and so leaves
    its licence open: one of those tried
    (:attr:`~pitloom.core.stated_licence.LicenceFilesTried.is_open`), one of
    *reads*, its files and the statements of its metadata, that is no text or too
    long to be matched, or the one that ``license.file`` names."""
    tried = metadata.licence_files_tried
    return (
        (tried is not None and tried.is_open)
        or any(map(is_unread_text, reads))
        or is_unread_name(metadata.license_table_file)
    )


def is_unread_name(named: StatedLicence | None) -> bool:
    """Whether the file *named* by ``license.file`` was not read: a Git LFS
    pointer, no text, or too long to be matched."""
    if named is None or not holds_the_licence(named.source.label):
        return False
    text = str(named.text)
    if is_plain_text(text):
        return is_pointer_text(text) or matching_cap(text) is not None
    read = read_alone(named, beside_stated=False)
    return read is not None and is_unread_text(read)

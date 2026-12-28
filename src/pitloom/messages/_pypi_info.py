# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The decisions Pitloom makes when a PyPI URL leaves the release or the
file open: no version given, a yanked release, several matching files.
``INFO``, and a ``WARNING`` when every release is yanked: the SBOM is
written, from what was chosen.

See also: :mod:`pitloom.messages._pypi` (the errors) and
:mod:`pitloom.extract.remote.pypi_select` (the choice).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._surface import Twins
from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.24.0"

#: How each line below ends when a release preferred to the one read has no
#: usable file (a wheel or sdist with a valid entry and a SHA-256 digest).
_SKIPPED: Final = "; skipped %(skipped_version)s (no usable file)"


def _with_skipped(line: Line) -> Line:
    """*line* that also names the release skipped."""
    return Line(level=line.level, template=line.template + _SKIPPED, since=line.since)


#: No version in the URL: the latest stable release is read.
LATEST_LINE: Final = Line(
    level="INFO",
    template="PYPI=%(name)s VERSION=%(version)s: no version given; using the "
    "latest stable release with a usable file that is not yanked",
    since="0.26.0",
)
LATEST_SKIPPED_LINE: Final = _with_skipped(LATEST_LINE)
#: No version in the URL, and no stable release to read.
LATEST_PRERELEASE_LINE: Final = Line(
    level="INFO",
    template="PYPI=%(name)s VERSION=%(version)s: no version given and no "
    "stable release has a usable file that is not yanked; using the newest "
    "pre-release that has one",
    since="0.26.0",
)
LATEST_PRERELEASE_SKIPPED_LINE: Final = _with_skipped(LATEST_PRERELEASE_LINE)
#: No version in the URL, and every release that can be read is yanked.
LATEST_YANKED_LINE: Final = Line(
    level="WARNING",
    template="PYPI=%(name)s VERSION=%(version)s: no version given and every "
    "release with a usable file is yanked; using the newest of them (yanked: "
    "%(why)s)",
    since="0.26.0",
)
LATEST_YANKED_SKIPPED_LINE: Final = _with_skipped(LATEST_YANKED_LINE)
#: The release is yanked, and named by the URL.
YANKED_LINE: Final = Line(
    level="INFO",
    template="PYPI=%(name)s VERSION=%(version)s FILE=%(file)s: the file is "
    "yanked (%(why)s); reading it anyway",
)
#: Several wheels fit the running environment.
WHEEL_PICK_LINE: Final = Line(
    level="INFO",
    template="PYPI=%(name)s VERSION=%(version)s: %(number)s wheels match this "
    "environment; using %(file)s, the best-ranked",
)
#: The release has several sdists.
SDIST_PICK_LINE: Final = Line(
    level="INFO",
    template="PYPI=%(name)s VERSION=%(version)s: %(number)s sdists; using %(file)s",
)

#: ``loom generate`` read the wheel; ``loom project`` reads the sdist.
GENERATE_WHEEL_LINES: Final = Twins.no_hook(
    cli=Line(
        level="INFO",
        template="PYPI=%(name)s: loom generate reads the wheel; "
        "'loom project %(url)s' reads the sdist",
    ),
    # generate() read the wheel; generate_pypi_sbom() reads the sdist.
    library=Line(
        level="INFO",
        template="PYPI=%(name)s: generate() reads the wheel; "
        "generate_pypi_sbom('%(url)s', kind='sdist') reads the sdist",
    ),
)
#: A query or fragment cut from the URL given.
QUERY_LINE: Final = Line(
    level="INFO",
    template="URL=%(url)s: the query and fragment have no effect; cut",
)
#: A Git page URL's version query that names no branch, tag or commit.
VERSION_IGNORED_LINE: Final = Line(
    level="INFO",
    template="URL=%(url)s: the version names no branch, tag or commit; the "
    "default branch is read",
    since="0.25.0",
)

_UNPINNED_ADVICE: Final = (
    "Tell the user which release was read, as the line names it, and that "
    "the URL named no version; where the line names a release skipped, that "
    "PyPI holds no file of it Pitloom can read. For a repeatable result they "
    "give the version in the URL "
    "(https://pypi.org/project/<name>/<version>/). Do not "
    f"run again with another version; {ASK_FIRST}"
)
#: What the summaries below mean by a usable file and by a release skipped.
_USABLE: Final = (
    "A usable file is a wheel or sdist with a valid entry and a SHA-256 "
    "digest. When a release preferred to the one read has none, the line "
    "names it (the newest stable one, else the newest pre-release, else the "
    "newest yanked one)."
)

#: No version in the URL: the latest stable release.
RELEASE_UNPINNED: Final = Message(
    code="release-unpinned",
    condition="unpinned",
    lines=(LATEST_LINE, LATEST_SKIPPED_LINE),
    summary="The URL names a project without a version, so Pitloom chose "
    "the latest stable release with a usable file that is not yanked. " + _USABLE,
    did="Read the release the line names.",
    effect="none",
    actor="user",
    advice=_UNPINNED_ADVICE,
    subject_key="PYPI",
    since=_SINCE,
)
#: No version in the URL, no stable release.
RELEASE_UNPINNED_PRERELEASE: Final = Message(
    code="release-unpinned/prerelease",
    condition="unpinned",
    lines=(LATEST_PRERELEASE_LINE, LATEST_PRERELEASE_SKIPPED_LINE),
    summary="The URL names a project without a version and no stable "
    "release has a usable file that is not yanked, so Pitloom chose the "
    "newest pre-release that has one. " + _USABLE,
    did="Read the pre-release the line names.",
    effect="none",
    actor="user",
    advice=_UNPINNED_ADVICE,
    subject_key="PYPI",
    since=_SINCE,
)
#: No version in the URL, every release with a usable file yanked.
RELEASE_UNPINNED_YANKED: Final = Message(
    code="release-unpinned/yanked",
    condition="unpinned",
    lines=(LATEST_YANKED_LINE, LATEST_YANKED_SKIPPED_LINE),
    summary="The URL names a project without a version and every release "
    "with a usable file is yanked, so Pitloom chose the newest of them. " + _USABLE,
    did="Read the release the line names, which its maintainers withdrew.",
    effect="weaker",
    actor="user",
    advice="Tell the user every release Pitloom could read is yanked, so the "
    "newest of them was read although its maintainers withdrew it, with the "
    "reason the line gives; where the line names a release skipped, that "
    "PyPI holds no file of it Pitloom can read. Whether to rely on the SBOM "
    "is their decision. Do not read another release for them; report it only.",
    subject_key="PYPI",
    since=_SINCE,
)
#: The named release is yanked.
RELEASE_YANKED: Final = Message(
    code="release-unusable",
    condition="unusable",
    lines=(YANKED_LINE,),
    summary="The file Pitloom reads is yanked: its maintainers withdrew it, "
    "with the reason shown. Either the URL names a release whose files are "
    "yanked, or every file of the kind asked for that matches this "
    "environment is yanked (the release itself still has files that are "
    "not).",
    did="Read the yanked file: a yanked file is passed over only while one "
    "that is not yanked fits.",
    effect="none",
    actor="user",
    advice="Tell the user the file is yanked and why, as the line says, and "
    "that no file of that release fitting the request is not yanked. "
    "Whether to rely on it is their decision. Do not read another release "
    "or file for them; report it only.",
    subject_key="PYPI",
    since=_SINCE,
)
#: Several files fit; one is chosen.
FILE_AMBIGUOUS: Final = Message(
    code="file-ambiguous",
    condition="ambiguous",
    lines=(
        WHEEL_PICK_LINE,
        SDIST_PICK_LINE,
        *GENERATE_WHEEL_LINES.members,
    ),
    summary="The release has several wheels that fit the Python and platform "
    "Pitloom runs on, or several sdists, or (loom generate, generate()) both "
    "a wheel and an sdist to read; Pitloom chose one.",
    did="Read the best-ranked wheel (the tag order of the running "
    "environment), the one sdist named, or, for loom generate and "
    "generate(), the wheel.",
    effect="none",
    actor="user",
    advice="Tell the user which file was read, as the line names it, and "
    "that the choice follows the running environment. A different wheel is "
    "read by running Pitloom on that platform, or on a downloaded file; the "
    "sdist, when the line names a loom project command (or "
    "generate_pypi_sbom() call), by it. Do not run again for another file; "
    f"{ASK_FIRST}",
    subject_key="PYPI",
    since=_SINCE,
)

#: A query or fragment in a PyPI URL.
QUERY_NO_EFFECT: Final = Message(
    code="query-no-effect",
    condition="no-effect",
    lines=(QUERY_LINE, VERSION_IGNORED_LINE),
    summary="The PyPI or Git URL given holds a query or a fragment (a tab of "
    "the page) that names no project, release, branch, tag or commit; or a "
    "Git page URL's version query names none of them.",
    did="Read the URL without them; for a Git URL whose version names "
    "nothing, read the default branch.",
    effect="none",
    actor="none",
    advice="nothing to do: the project and release, or the repository and "
    "version, are read from the rest of the URL.",
    subject_key="URL",
    since=_SINCE,
)

ENTRIES: Final = (
    RELEASE_UNPINNED,
    RELEASE_UNPINNED_PRERELEASE,
    RELEASE_UNPINNED_YANKED,
    RELEASE_YANKED,
    FILE_AMBIGUOUS,
    QUERY_NO_EFFECT,
)

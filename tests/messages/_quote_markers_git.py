# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The marker texts of the Git families (``git-*``), for the drift guard on
quotes.

See also: tests/messages/_quote_markers_kit.py (joins every table).
"""

from __future__ import annotations

#: As :data:`tests.messages._quote_markers.MARKERS`, for the Git families.
GIT_MARKERS: dict[str, tuple[str, ...]] = {
    "git-filter-unusable": ("rejected the blob filter",),
    "git-link-unsafe": ("symbolic link(s) leading out of the repository",),
    "git-missing": ("git is not installed or not on PATH",),
    "git-redirect-unusable": ("could not be checked for a redirect",),
    "git-ref-not-found": ("no branch or tag ",),
    "git-repository-unusable": (
        "the server lists no branch and no tag",
        "the default branch has no commits",
        "git found no commit on the default branch",
        "; nothing fetched",
    ),
    "git-swhid-unusable": ("which a SWHID cannot hold",),
    "git-url-invalid": (
        "only http and https URLs are fetched",
        "the URL names no host",
        "names a host but no repository",
        "the port is not a number",
        "not a valid URL; nothing fetched",
        "a path part decodes to ",
    ),
}

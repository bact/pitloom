# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a typed address keeps in the SBOM: the text the run record's
``asked`` holds as ``target``, and a URL or a name with no credential in it.

One rule for every route that takes an address (PyPI, Git, Hugging Face
Hub).

See also: :mod:`pitloom.core.clone_mark` (:func:`repository_url`, how the
SBOM spells a cloned repository) and
:func:`pitloom.core.run_settings.run_record_text` (what the run record may
hold).
"""

from __future__ import annotations

from urllib.parse import quote, urlsplit, urlunsplit

from pitloom.core.clone_mark import repository_url
from pitloom.core.url_masking import find_url_credentials, masked_given_path

__all__ = [
    "asked_address",
    "asked_target",
    "asked_text",
    "masked_folder",
    "without_credentials",
]


def asked_address(text: str) -> str:
    """The URL *text* (one ``urlsplit`` reads) as the run record keeps the
    address asked for: as given, without the query and fragment (which are
    cut before the URL is read, and may hold a secret)."""
    parts = urlsplit(text.strip())
    return urlunsplit(parts._replace(query="", fragment=""))


def without_credentials(text: str) -> str:
    """*text*, a name or a value that is no URL, with each access token's
    shape in it masked; any other text is unchanged."""
    return masked_given_path(text, free_params=True)


def masked_folder(path: str) -> str:
    """:func:`without_credentials` of *path*, a folder a URL will hold
    percent-encoded: the encoded ``=`` or ``@`` beside a mask would read as
    a credential still there, so the mask takes its place (``a?key***``)."""
    masked = without_credentials(path)
    if masked == path:
        return path
    return masked.replace("***:***@", "***").replace("=***", "***")


def asked_text(text: str) -> str:
    """:func:`without_credentials` of *text*, a printable part of the address
    asked for, as the run record may hold it: masking may decode a
    percent-encoded character that is not printable, which is encoded
    again."""
    masked = without_credentials(text)
    return "".join(c if c.isprintable() else quote(c) for c in masked)


def asked_target(url: str) -> str:
    """:func:`asked_address` of *url* with no credential in it: the user
    information dropped and a secret parameter of its path written as its
    name alone (:func:`~pitloom.core.clone_mark.repository_url`), and what
    the detector still finds there (a token's shape, a percent-encoded
    parameter) masked."""
    bare = repository_url(asked_address(url))
    if find_url_credentials(bare) or find_url_credentials(bare, embedded=True):
        # Masking may decode a "?name=" of the path: cut again.
        bare = repository_url(asked_address(asked_text(bare)))
    return bare

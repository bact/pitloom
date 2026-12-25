# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read an SBOM given to embed as it is (``embed-wheel --sbom``).

See also: :mod:`pitloom._embed_generate` (the SBOM an embed generates) and
:mod:`pitloom._sbom_format` (what a given SBOM must be).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from pitloom._sbom_format import GivenSbom, read_given_sbom
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.no_effect import warn_no_effect
from pitloom.core.option_names import option_name
from pitloom.export._spdx3_credentials import check_graph_credentials
from pitloom.messages import emit
from pitloom.messages.files import AGAIN_EMBED
from pitloom.messages.text import JSON_MALFORMED_BOM

if TYPE_CHECKING:
    from pitloom._embed_build_sbom import EmbedFileCache

log = logging.getLogger(__name__)

#: Why ``allow_mismatch`` does nothing for a generated SBOM.
_MISMATCH_NO_SBOM = "without {sbom} (a generated SBOM states the wheel's own identity)"


def warn_mismatch_flag(subject: object, file_cache: EmbedFileCache | None) -> None:
    """The one ``WARNING:`` that ``allow_mismatch`` has no effect without a
    given SBOM (only that one is checked against the wheel), once per batch
    through *file_cache* when given."""
    if file_cache is None or file_cache.first_use(("allow-mismatch", "no-sbom")):
        warn_no_effect(subject, (option_name("allow_mismatch"),), _MISMATCH_NO_SBOM)


def read_embedded_sbom(
    sbom_path: Path | str,
    credentials: CredentialPolicy,
    file_cache: EmbedFileCache | None = None,
) -> str:
    """The SBOM at *sbom_path* as written
    (:func:`~pitloom._sbom_format.read_given_sbom`), so what is embedded, and
    what ``-o`` copies, is the file. A dropped UTF-8 byte order mark is said
    with one ``WARNING:``: the embedded bytes differ from the file's. Refused,
    never rewritten, when a URL field, or any other string of the document
    read as a whole URL value (it was not written by Pitloom, so its keys
    need not be the compact names), holds a credential *credentials* does not accept
    (:func:`~pitloom.export._spdx3_credentials.check_graph_credentials`):
    warned of, or refused in its ``refuse`` mode. A batch (*file_cache*) says
    what it warns of once for one text of the file.

    Raises:
        pitloom.messages.CodedValueError: ``credentials-unsafe/refused``
            (the ``refuse`` mode).
        pitloom.messages.CodedFileNotFoundError, ValueError: as
            :func:`~pitloom._sbom_format.read_given_sbom`.
    """
    given = read_given_sbom(sbom_path, again=AGAIN_EMBED)

    def check() -> None:
        _check(given, sbom_path, credentials)

    if file_cache is None:
        check()
    else:
        file_cache.once(("given-sbom", str(sbom_path), credentials, given.text), check)
    return given.text


def _check(
    given: GivenSbom, sbom_path: Path | str, credentials: CredentialPolicy
) -> None:
    """Say what :func:`read_embedded_sbom` warns of, or refuse *given*."""
    document = given.document
    graph = document.get("@graph", [document])
    # Beside the elements, what else the document holds (its @context, a
    # property next to @graph): embedded as written too.
    rest = {key: value for key, value in document.items() if key != "@graph"}
    if "@graph" in document and rest:
        graph = [*graph, rest]
    check_graph_credentials(graph, credentials, every_string=True)
    if given.dropped_bom:
        emit(log, JSON_MALFORMED_BOM, logging.WARNING, file=sbom_path)

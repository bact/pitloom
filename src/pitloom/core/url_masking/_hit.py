# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What may be a credential in a value: a :class:`Hit`.

See also: :mod:`pitloom.core.url_masking._hits` (which finds them) and
:mod:`pitloom.core.url_masking._detect` (which reports them). Standard library
only.
"""

from __future__ import annotations

from typing import Literal, NamedTuple

__all__ = ["FindingKind", "Hit"]

#: What a hit is: a user information or a parameter named like a secret
#: (``secret``), an account name (``account``), a weak name (``weak``), an
#: scp-style password (``scp``), a value nested or encoded deeper than read
#: (``nesting``), an access token's shape (``token``).
FindingKind = Literal["secret", "token", "scp", "nesting", "weak", "account"]


class Hit(NamedTuple):
    """What may be a credential, as found in a value."""

    kind: FindingKind
    #: The URL, address, token or qualifier as found (decoded, for a PURL
    #: qualifier at a depth): it holds the credential.
    view: str
    #: Told, never refused (a weak name, an accepted account name).
    weak: bool = False
    #: What a message shows when the masker cannot mask *view* itself (a
    #: qualifier encoded deeper than read).
    shown: str | None = None
    #: The URL or PURL around *view*, as it stands in the value read, when
    #: *view* is not all of it; ``""`` when the value shows none (a decode
    #: made it).
    around: str | None = None

    @property
    def url(self) -> str:
        """The URL, PURL, address or token the credential is in, as it
        stands in the value read; ``""`` for none."""
        return self.view if self.around is None else self.around

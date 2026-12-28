# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The settings every ``git`` call runs with.

See also: :mod:`pitloom.extract.remote._git_run` (which runs ``git``) and
:mod:`pitloom.extract.remote._git_credentials` (the settings of a sign-in).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

__all__ = ["SAFE_CONFIG", "no_redirect_environment", "server_url"]

_SECTION: Final = "http"
_KEY: Final = "followRedirects"
_OFF: Final = "false"

#: Settings every call runs with. A redirect is followed by hand (each hop
#: checked), and git-lfs, which would fetch from an address the repository's
#: own ``.lfsconfig`` names, is switched off.
SAFE_CONFIG: Final = (
    f"{_SECTION}.{_KEY}={_OFF}",
    "filter.lfs.smudge=",
    "filter.lfs.process=",
    "filter.lfs.required=false",
)


def server_url(args: Sequence[str]) -> str | None:
    """The URL among the arguments *args* of a call, or ``None``."""
    return next((arg for arg in args if arg.startswith(("http://", "https://"))), None)


def no_redirect_environment(url: str | None) -> dict[str, str]:
    """The variables that switch git's own redirects off for *url*, without
    user information; none without a URL. The user's configuration may switch
    them on for one URL (``http.<url>.followRedirects``), which git prefers to
    the general setting of :data:`SAFE_CONFIG`. A variable, as a ``-c`` ends
    the name at the first ``=``, which a URL may hold; git before 2.31 does
    not read it."""
    if url is None:
        return {}
    return {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": f"{_SECTION}.{url}.{_KEY}",
        "GIT_CONFIG_VALUE_0": _OFF,
    }

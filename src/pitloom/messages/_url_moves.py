# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A redirect of a request that was followed (``url-moved``), and one that
left ``https`` for ``http`` (``url-moved/downgrade``).

See also: :mod:`pitloom.extract._redirects` (which of the two is said),
:mod:`pitloom.messages._hub` (``url-moved/hub-id``),
:mod:`pitloom.messages._remote_fetch` (``url-moved/hf-endpoint``, and a
redirect refused).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

#: A redirect followed.
REDIRECT_LINE: Final = Line(
    level="INFO", template="URL=%(url)s: redirects to %(target)s; followed"
)
#: A redirect from ``https`` to ``http``, followed.
DOWNGRADE_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: redirects from https to http, %(target)s; followed "
    "without encryption, so the answer could be changed on the way",
    since="0.26.0",
)

#: A redirect, followed.
URL_MOVED: Final = Message(
    code="url-moved",
    condition="moved",
    lines=(REDIRECT_LINE,),
    summary="PyPI, or the host serving a file, redirected a request to "
    "another https URL on a host Pitloom may read it from (a renamed project, "
    "a normalised name); or a Git URL, asked before git is run, redirects to "
    "another http or https URL of a repository (a renamed or moved "
    "repository). The first redirect from https to http is "
    "url-moved/downgrade instead. The "
    "Hugging Face Hub sending a file's request to its own storage is not said.",
    did="Checked the target and followed it (for a Git URL, git is run on the target).",
    effect="none",
    actor="none",
    advice="nothing to do: the line names where the answer came from.",
    subject_key="URL",
    since="0.24.0",
)
#: A redirect from https to http, followed.
URL_DOWNGRADED: Final = Message(
    code="url-moved/downgrade",
    condition="moved",
    lines=(DOWNGRADE_LINE,),
    summary="An https URL redirected to an http one, whose answer crossed the "
    "network without encryption and could have been changed on the way. Said "
    "for a Git URL, a Croissant document's URL, the PyPI record of a "
    "dependency and the Hugging Face API, once for each fetch, also when a "
    "later redirect returns to https. A PyPI URL's download, a Hugging Face "
    "file and a dependency's authors file never follow such a redirect "
    "(url-unsafe).",
    did="Followed the redirect, without the credentials the https URL holds.",
    effect="weaker",
    actor="user",
    advice="Tell the user the https URL led to the http one the line names, so "
    "what was read could have been changed on the way; the SBOM does not say "
    "so. They give an https URL that does not lead to http, or ask the "
    "server's owner to redirect to https. Where Pitloom chose the "
    "URL (a PyPI record, the Hugging Face Hub), there is no other to give: the "
    "network or a proxy may have sent the redirect. Do not change the URL for "
    f"them; {ASK_FIRST}",
    subject_key="URL",
    since="0.26.0",
)

ENTRIES: Final = (URL_MOVED, URL_DOWNGRADED)

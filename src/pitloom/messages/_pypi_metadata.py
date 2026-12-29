# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PyPI gave no answer about a run's dependencies
(``download-network-failed/pypi-metadata``).

See also: :mod:`pitloom.messages._remote_fetch` (``download-network-failed``),
:mod:`pitloom.assemble.spdx3.deps_pypi` (which says it).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

#: PyPI is asked no more in this run.
PYPI_NO_ANSWER_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: no answer to %(limit)s requests; stopped "
    "asking, %(number)s dependencies without PyPI metadata; use --offline, or "
    "run again later",
)

PYPI_NO_ANSWER: Final = Message(
    code="download-network-failed/pypi-metadata",
    condition="network-failed",
    lines=(PYPI_NO_ANSWER_LINE,),
    summary="PyPI gave no answer to 8 requests in a row, or to 40 in all, for the "
    "metadata of a project's, a wheel's or an environment's dependencies: each "
    "timed out, its connection was refused or dropped, the name of the host did not "
    "resolve, or the proxy or the certificate failed. An HTTP error status of "
    "PyPI is an answer. The network of the machine (a firewall, a missing "
    "proxy) or an outage is the usual cause. Fewer requests without an answer "
    "are not said.",
    did="Asked PyPI nothing more, so the run does not wait for each "
    "dependency. The number counts the dependencies PyPI gave no answer about "
    "and those not asked about: each is in the SBOM with what the project, "
    "its lock file and the installed packages state of it. The SBOM is written.",
    effect="thinner",
    actor="user",
    advice="Tell the user how many dependencies have no licence, author or hash "
    "from PyPI. They check the network, or the proxy, and generate again. Where "
    "PyPI cannot be reached, they give --offline (offline = true under "
    "[tool.pitloom]), so that no request is made. Do not retry in a loop; "
    f"{ASK_FIRST}",
    subject_key="URL",
    since="0.26.0",
)

ENTRIES: Final = (PYPI_NO_ANSWER,)

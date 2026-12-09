# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a loopback run of the remote-route sweep (``--remote``) is given
and what is made equal between two sweeps.

The environment (:func:`loopback_env`): the network guard lets
``127.0.0.1`` through and nothing else, ``HF_ENDPOINT`` names the sweep's
server, no token is sent and no proxy is asked. A run the guard refused a
connection of fails the sweep (:func:`require_loopback_only`).

Made equal between two sweeps, and nothing else (:func:`masks`): the
two ports, beside the paths of the machine every mode replaces
(``_cs_run.py``: the tree, the checkout, the folder of the run). The
creation time is not replaced: every run is given a fixed one
(``SOURCE_DATE_EPOCH``), and a run that writes another fails the sweep.

See also: ``_cs_remote_fake.py`` (the servers), ``_cs_run.py`` (the runs).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from _cs_remote_driver import BASE_ENV
from _sweep_corpus import SweepError

__all__ = [
    "Servers",
    "loopback_env",
    "masks",
    "require_loopback_only",
]

#: The one host a run may connect to.
LOOPBACK = "127.0.0.1"
#: The words a port is replaced by.
PORT_WORD = "<port>"
GIT_PORT_WORD = "<git-port>"
#: The guard's variables (``scripts/licence_sweep/_netguard``).
GUARD_ALLOW_ENV = "LICENCE_SWEEP_NETGUARD_ALLOW"
#: Variables of the blocked environment a loopback run must not keep, and
#: the ones that would sign a request in.
_DROPPED = (
    "HF_HUB_OFFLINE",
    "HF_TOKEN",
    "HF_TOKEN_PATH",
    "HUGGING_FACE_HUB_TOKEN",
    "HUGGINGFACE_CO_STAGING",
)


class Servers(NamedTuple):
    """The base URLs of the running servers (``http://127.0.0.1:<port>``);
    *git* is ``""`` where Git cannot serve. *git_config*: an empty file a
    run's ``git`` reads as its global configuration (``""``: the null
    device, which this module's tests use)."""

    base: str
    git: str
    git_config: str = ""


def loopback_env(env: Mapping[str, str], servers: Servers) -> dict[str, str]:
    """The environment of a loopback run: *env* (the blocked one of a run)
    with the guard letting ``127.0.0.1`` through, the Hub named by
    ``HF_ENDPOINT``, the Hub's offline switch and every token dropped, no
    stored login read, no proxy asked for any host, and no Git
    configuration of the user's or the system's read (an empty file, which
    every OS's ``git`` reads alike; Pitloom passes the settings its fetch
    needs with ``-c``)."""
    out = {
        name: value
        for name, value in env.items()
        if name not in _DROPPED and not name.lower().endswith("_proxy")
    }
    out.update(
        {
            GUARD_ALLOW_ENV: LOOPBACK,
            "HF_ENDPOINT": servers.base,
            BASE_ENV: servers.base,
            "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",  # nosec B105
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "GIT_CONFIG_GLOBAL": servers.git_config or os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "no_proxy": "*",
            "NO_PROXY": "*",
        }
    )
    return out


def _port(base: str) -> str:
    return base.rsplit(":", 1)[1]


def masks(servers: Servers) -> list[tuple[str, str]]:
    """What is replaced in every saved file: each server's
    ``127.0.0.1:<port>``, plain and percent-encoded, by its word."""
    pairs = [(servers.base, PORT_WORD)]
    if servers.git:
        pairs.append((servers.git, GIT_PORT_WORD))
    out = []
    for base, word in pairs:
        port = _port(base)
        out.append((f"{LOOPBACK}:{port}", f"{LOOPBACK}:{word}"))
        out.append((f"{LOOPBACK}%3A{port}", f"{LOOPBACK}%3A{word}"))
    return out


def require_loopback_only(run: str, netlog: Path) -> None:
    """Fail when the guard refused a connection of *run*: *netlog* (the
    file the guard notes each refusal in) names one.

    Raises:
        SweepError: the run tried to connect off ``127.0.0.1``.
    """
    if not netlog.is_file():
        return
    refused = sorted(set(netlog.read_bytes().decode("ascii", "replace").splitlines()))
    if refused:
        raise SweepError(
            f"{run}: tried to connect off {LOOPBACK}: {'; '.join(refused)}"
        )

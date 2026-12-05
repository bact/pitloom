# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The network guard of the licence sweep.

Its folder is on the ``PYTHONPATH`` of every sweep worker
(``_sweep_run.child_env``), so the interpreter imports it at start-up in
the worker and in every Python process the worker starts that keeps the
environment. With ``LICENCE_SWEEP_NETGUARD`` set it makes every
connection attempt fail (``connect``, ``connect_ex``,
``create_connection``, ``getaddrinfo``; a Unix-domain socket is let
through) and writes one line for each to stderr and to the file
``LICENCE_SWEEP_NETGUARD`` names.

Not covered: a program that is not Python, and a Python started without
the environment or in isolated mode (``-I``, ``-E``, ``-S``).
"""

import os
import socket
import sys
from typing import Any

MARK = "NETGUARD: blocked"
_LOG = os.environ.get("LICENCE_SWEEP_NETGUARD", "")


def _note(name: str) -> None:
    sys.stderr.write(f"{MARK} {name}\n")
    try:
        with open(_LOG, "a", encoding="ascii") as log:
            log.write(f"{name}\n")
    except OSError:
        pass


def _blocked(name: str) -> Any:
    def guard(*_args: object, **_kwargs: object) -> None:
        _note(name)
        raise OSError("NETGUARD: network access blocked")

    return guard


def _method(name: str) -> Any:
    real = getattr(socket.socket, name)

    def guard(self: socket.socket, *args: Any, **kwargs: Any) -> Any:
        if self.family == getattr(socket, "AF_UNIX", None):
            return real(self, *args, **kwargs)
        return _blocked(name)()

    return guard


def install() -> None:
    """Block the network in this process."""
    socket.socket.connect = _method("connect")  # type: ignore[method-assign]
    socket.socket.connect_ex = _method("connect_ex")  # type: ignore[method-assign]
    socket.create_connection = _blocked("create_connection")
    socket.getaddrinfo = _blocked("getaddrinfo")
    setattr(socket, "licence_sweep_netguard", True)  # noqa: B010


if _LOG:
    install()

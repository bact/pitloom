# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a scenario's ``stand_in`` sets in the process of a run: a condition no
input can make.

- ``missing``, ``broken``: a library that is not there, or fails to import;
- ``environment``: the folder of the only packages ``loom env`` finds;
- ``unreadable``: a file the operating system refuses to open;
- ``unlistable``: a directory it refuses to list;
- ``clone``: the folder to read as the clone of a Git URL;
- ``validator``: what ``spdx3-validate`` gets for the files it downloads.
  ``no-network`` (no host is found), ``offline-copy`` (the test suite's copy of
  the SPDX model), or a fault and the files it hits, as ``html context`` or
  ``cut schema``: a server on 127.0.0.1 answers for spdx.org, and those files
  are a page of HTML with status 200 (a captive portal) or end too early.

See also: ``_mr_driver.py`` (the run).
"""

from __future__ import annotations

import builtins
import datetime
import errno
import functools
import http.client
import importlib.abc
import importlib.machinery
import io
import os
import socket
import subprocess  # nosec B404
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

__all__ = ["FAULTS", "FILES", "move_clock", "stand_in"]

_MODEL = Path(__file__).resolve().parents[2] / "tests/fixtures/spdx-model"
#: The files the validator downloads, by the end of their URL.
FILES = {
    "context": "spdx-context.jsonld",
    "schema": "spdx-json-schema.json",
    "shapes": "spdx-model.ttl",
}
TYPES = {
    "context": "application/ld+json",
    "schema": "application/json",
    "shapes": "text/turtle",
}
FAULTS = ("html", "cut")
_PAGE = b"<!DOCTYPE html><html><body>Sign in to this network</body></html>"


class _Broken(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Makes the import of one library fail as a broken install does."""

    def __init__(self, name: str) -> None:
        self.name = name

    def find_spec(self, fullname: str, _path: Any, _target: Any = None) -> Any:
        """A spec for the library alone."""
        if fullname != self.name:
            return None
        return importlib.machinery.ModuleSpec(fullname, self)

    def exec_module(self, module: Any) -> None:
        """Fail."""
        raise ImportError(f"stand-in: {self.name} is broken")


class _Handler(BaseHTTPRequestHandler):
    """Answers for spdx.org, with *fault* for the files *hit*."""

    fault = ""
    hit: tuple[str, ...] = ()

    # pylint: disable-next=invalid-name
    def do_GET(self) -> None:
        """One of the three files, whole, as HTML, or cut."""
        name = next((k for k, end in FILES.items() if self.path.endswith(end)), "")
        if not name:
            self.send_error(404)
            return
        body = (_MODEL / "v3.0.1" / FILES[name]).read_bytes()
        size = len(body)
        if name in self.hit:
            body = _PAGE if self.fault == "html" else body[: size // 2]
            size = len(body) if self.fault == "html" else size
        page = name in self.hit and self.fault == "html"
        self.send_response(200)
        self.send_header("Content-Type", "text/html" if page else TYPES[name])
        self.send_header("Content-Length", str(size))
        self.end_headers()
        self.wfile.write(body)

    # pylint: disable-next=redefined-builtin
    def log_message(self, format: str, *args: Any) -> None:
        """Say nothing: the run's own lines are what is read."""


class _ToServer(urllib.request.HTTPSHandler):
    """Sends every https request to the server at *port* instead."""

    def __init__(self, port: int) -> None:
        super().__init__()
        self.port = port

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        """The server's answer, read as any HTTP answer is."""

        def connect(_host: str, **_options: Any) -> http.client.HTTPConnection:
            return http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)

        return self.do_open(connect, req)


def _no_network(*_args: Any, **_kwargs: Any) -> Any:
    raise socket.gaierror("Name or service not known")


def _validator(state: str) -> None:
    if state == "no-network":
        socket.create_connection = _no_network
        return
    if state == "offline-copy":
        # pylint: disable-next=import-outside-toplevel
        import spdx3_validate

        core: Any = spdx3_validate.core
        for owner, name in (
            (core, "load_validation_data"),
            (core.Document, "from_text"),
        ):
            whole = getattr(owner, name)
            setattr(owner, name, functools.partial(whole, model_dir=str(_MODEL)))
        return
    fault, *hit = state.split()
    made = type("Handler", (_Handler,), {"fault": fault, "hit": tuple(hit)})
    server = ThreadingHTTPServer(("127.0.0.1", 0), made)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    urllib.request.install_opener(
        urllib.request.build_opener(_ToServer(server.server_address[1]))
    )


def _environment(folder: str) -> None:
    """Let pipdeptree list the packages in *folder* alone, and Pitloom read
    their metadata there."""
    site = str(Path(folder).resolve())
    sys.path.insert(0, site)
    # What a program started here looks in, too.
    os.environ["PYTHONPATH"] = os.pathsep.join(
        filter(None, (site, os.environ.get("PYTHONPATH")))
    )
    whole = subprocess.run

    def run(command: Any, *args: Any, **kwargs: Any) -> Any:
        if "pipdeptree" in command:
            command = [*command, "--path", site]
        # pylint: disable-next=subprocess-run-check
        return whole(command, *args, **kwargs)

    subprocess.run = run  # type: ignore[assignment]


def _unreadable(name: str) -> None:
    """Refuse to open the file *name*, as a missing read permission does."""
    refused = str(Path(name).resolve())

    def guard(whole: Any) -> Any:
        def opened(path: Any, *args: Any, **kwargs: Any) -> Any:
            if not isinstance(path, int) and os.path.realpath(path) == refused:
                raise PermissionError(errno.EACCES, "Permission denied", str(path))
            return whole(path, *args, **kwargs)

        return opened

    builtins.open = io.open = guard(open)
    os.open = guard(os.open)


#: What must live as long as the process.
_HELD: list[object] = []


def _unlistable(name: str) -> None:
    """Refuse to list the directory *name*, telling an audit hook first, as
    the real call does."""
    refused = str(Path(name).resolve())
    whole = os.scandir

    def listed(path: Any = ".") -> Any:
        if not isinstance(path, int) and os.path.realpath(path) == refused:
            sys.audit("os.scandir", path)
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return whole(path)

    os.scandir = listed  # type: ignore[assignment]


class _Moved(type(datetime.datetime)):  # type: ignore[misc]
    """Takes every datetime for one of the class it stands for."""

    def __instancecheck__(self, instance: Any) -> bool:
        return isinstance(instance, _DATETIME)


_DATETIME = datetime.datetime


def move_clock(seconds: int) -> None:
    """Move the clock of this process by *seconds*. Called before Pitloom is
    imported, so that no module holds the class it replaces."""
    whole = time.time

    # pylint: disable-next=missing-class-docstring,invalid-metaclass
    class Later(datetime.datetime, metaclass=_Moved):
        @classmethod
        def now(cls, tz: Any = None) -> Any:
            """The moved time, a plain datetime."""
            return _DATETIME.fromtimestamp(time.time(), tz)

        @classmethod
        def utcnow(cls) -> Any:
            """The same, with no zone."""
            return cls.now(datetime.timezone.utc).replace(tzinfo=None)

    time.time = lambda: whole() + seconds
    datetime.datetime = Later  # type: ignore[misc]


def stand_in(given: dict[str, str]) -> None:
    """Set each condition of *given* in this process."""
    if "missing" in given:
        sys.modules[given["missing"]] = None  # type: ignore[assignment]
    if "broken" in given:
        sys.meta_path.insert(0, _Broken(given["broken"]))
    if "validator" in given:
        _validator(given["validator"])
    if "environment" in given:
        _environment(given["environment"])
    if "unreadable" in given:
        _unreadable(given["unreadable"])
    if "unlistable" in given:
        _unlistable(given["unlistable"])
    if "clone" in given:
        # pylint: disable-next=import-outside-toplevel
        from pitloom.core.clone_mark import reading_remote_clone

        clone = reading_remote_clone(str(Path(given["clone"]).resolve()))
        clone.__enter__()  # pylint: disable=unnecessary-dunder-call
        _HELD.append(clone)  # one that is collected ends

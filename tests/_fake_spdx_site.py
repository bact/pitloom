# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A server on this machine that answers for ``spdx.org`` with the vendored
files, one of them replaced or missing."""

from __future__ import annotations

import contextlib
import http.client
import http.server
import threading
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from typing import IO

import pytest

from tests._loopback_server import ThreadingLoopbackHTTPServer
from tests._spdx3_validate import SPDX_MODEL_DIR

FILES = {
    "context": ("spdx-context.jsonld", "application/ld+json"),
    "schema": ("spdx-json-schema.json", "application/json"),
    "shapes": ("spdx-model.ttl", "text/turtle"),
}
_PAGE = b"<!DOCTYPE html><html><body>Sign in to this network</body></html>"
#: What comes in place of a file: its body, and its type when not the file's.
FAULTS: dict[str, Callable[[bytes], tuple[bytes, str | None]]] = {
    "page": lambda _: (_PAGE, "text/html"),
    "page-typed-as-the-file": lambda _: (_PAGE, None),
    "empty": lambda _: (b"", None),
    "other-json": lambda _: (b'{"error": "sign in"}', None),
    "list": lambda _: (b"[]", None),
    "import": lambda _: (b'{"@context": {"@import": "x"}}', None),
    # rdflib and jsonschema fail with an AttributeError or a TypeError.
    "query": lambda _: (b"<a>?</a>", None),
    "odd-schema": lambda _: (b'{"$schema": 5}', None),
    "cut": lambda whole: (whole[: len(whole) // 2], None),
}


class Site:  # pylint: disable=too-few-public-methods
    """What the server returns, and the files it was asked for."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        #: What is wrong with a file: a name of :data:`FAULTS`, or "gone"
        #: (404); as a list, with its first, second... answer (``""``: nothing).
        self.faults: dict[str, str | list[str]] = {}
        #: The errors raised for a 404, closed at the end.
        self.errors: list[urllib.error.HTTPError] = []

    def answer(self, path: str) -> tuple[bytes, str]:
        name = next(k for k, (end, _) in FILES.items() if path.endswith(end))
        self.asked.append(name)
        end, kind = FILES[name]
        body = (SPDX_MODEL_DIR / "v3.0.1" / end).read_bytes()
        fault = self.faults.get(name, "")
        if isinstance(fault, list):
            fault = (fault + [""] * 9)[self.asked.count(name) - 1]
        if fault == "gone":
            return b"", ""
        if fault:
            body, other = FAULTS[fault](body)
            kind = other or kind
        return body, kind


@contextlib.contextmanager
def serving(monkeypatch: pytest.MonkeyPatch) -> Iterator[Site]:
    """The server that answers every ``https`` request of ``urllib``."""
    made = Site()

    class Handler(http.server.BaseHTTPRequestHandler):
        """Answers from *made*."""

        def do_GET(self) -> None:  # pylint: disable=invalid-name
            """One of the three files."""
            body, kind = made.answer(self.path)
            if not kind:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        # pylint: disable-next=redefined-builtin
        def log_message(self, format: str, *args: object) -> None:
            """Say nothing."""

    server = ThreadingLoopbackHTTPServer(("127.0.0.1", 0), Handler)

    class ToServer(urllib.request.HTTPSHandler):
        """Sends every request to *server*."""

        def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
            """Its answer."""

            def connect(_host: str, **_: object) -> http.client.HTTPConnection:
                port = server.server_address[1]
                return http.client.HTTPConnection("127.0.0.1", port, timeout=30)

            return self.do_open(connect, req)

    class Kept(urllib.request.HTTPDefaultErrorHandler):
        """Keeps each error raised, so that its socket is closed."""

        # pylint: disable-next=too-many-arguments,too-many-positional-arguments
        def http_error_default(
            self,
            req: urllib.request.Request,
            fp: IO[bytes],
            code: int,
            msg: str,
            hdrs: http.client.HTTPMessage,
        ) -> urllib.error.HTTPError:
            """Raise it."""
            error = urllib.error.HTTPError(req.full_url, code, msg, hdrs, fp)
            made.errors.append(error)
            raise error

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), ToServer(), Kept()
    )
    monkeypatch.setattr(urllib.request, "_opener", opener)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield made
    finally:
        for error in made.errors:
            error.close()
        server.shutdown()
        server.server_close()
        thread.join(30)

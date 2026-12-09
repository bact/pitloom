# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An authors file whose answer ended before the length it declared is a
failed fetch (``download-network-failed``), never a ``read`` text.

``http.client.HTTPResponse.read(amt)`` raises nothing for a body cut
short: it returns the bytes that came and leaves ``length`` over 0. The
loopback case serves a real short answer; the unit cases give the
declared length by hand.

See also: test_deps_attribution_text.py (the claim and the outcome).
"""

from __future__ import annotations

import http.server
import threading
import urllib.request
from collections.abc import Iterator
from unittest.mock import MagicMock, patch

import pytest

from pitloom.assemble.spdx3 import _deps_authors_file as authors_file
from pitloom.assemble.spdx3._deps_authors_file import (
    AUTHORS_FILE_CAP,
    resolve_remote_authors_file,
)
from pitloom.core import claim as cm
from tests._loopback_server import ThreadingLoopbackHTTPServer

_REPO = "https://github.com/o/r"


@pytest.fixture(autouse=True)
def _fresh_cache() -> Iterator[None]:
    resolve_remote_authors_file.cache_clear()
    yield
    resolve_remote_authors_file.cache_clear()


def _resolve() -> authors_file.AuthorsFile:
    return resolve_remote_authors_file(_REPO, "AUTHORS", False, "auto")


def _opened(body: bytes, left: object) -> MagicMock:
    response = MagicMock(spec=urllib.request.urlopen)
    answer = response.return_value.__enter__.return_value
    answer.read.side_effect = lambda size=-1: body[:size]
    answer.length = left
    return response


@pytest.mark.parametrize(
    ("body", "left", "failure"),
    [
        (b"Jane Doe\n", 991, cm.REASON_DOWNLOAD_NETWORK_FAILED),
        (b"Jane Doe\n", 0, None),
        (b"Jane Doe\n", None, None),
        (b"a" * (AUTHORS_FILE_CAP + 1), 10, None),
    ],
    ids=["short", "complete", "no-length", "over-the-cap"],
)
def test_declared_length_only_detects_a_short_body(
    body: bytes, left: object, failure: str | None
) -> None:
    """Short of its declared length within the cap: failed, no text. A
    body over the cap is cut, whatever length is left: the declared length
    never sets what is read."""
    with patch.object(urllib.request, "urlopen", _opened(body, left)) as opened:
        found = _resolve()
    assert opened.return_value.__enter__.return_value.read.call_args.args == (
        AUTHORS_FILE_CAP + 1,
    )
    assert found.failure == failure
    assert (found.text is None) is (failure is not None)


class _ShortHandler(http.server.BaseHTTPRequestHandler):
    """Declares 1,000 bytes, sends 9 and closes the connection."""

    def do_GET(self) -> None:  # pylint: disable=invalid-name
        self.send_response(200)
        self.send_header("Content-Length", "1000")
        self.end_headers()
        self.wfile.write(b"Jane Doe\n")
        self.wfile.flush()
        self.close_connection = True

    # pylint: disable-next=redefined-builtin
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        """Keep the test output quiet."""


@pytest.mark.loopback
def test_loopback_short_body_is_a_failed_fetch() -> None:
    """A real server that closes early: the fetch is failed, not read."""
    server = ThreadingLoopbackHTTPServer(("127.0.0.1", 0), _ShortHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/AUTHORS"
    try:
        with patch.object(authors_file, "_host_urls", return_value=("loc", url)):
            found = _resolve()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=10)
    assert found.text is None
    assert found.failure == cm.REASON_DOWNLOAD_NETWORK_FAILED

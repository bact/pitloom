# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The hardened HTTP client's opener, replaced: no socket is opened, and
every request made is recorded.

For a test of what a caller does with an answer or a failure; a test of the
client itself, or of its redirects, uses a ``loopback`` server.

See also: :mod:`pitloom.extract.remote._http_watch` (the real opener).
"""

from __future__ import annotations

import http.client
import io
import urllib.error
import urllib.request
from collections.abc import Callable
from email.message import Message
from typing import Any
from unittest.mock import create_autospec

import pytest

from pitloom.extract.remote import _http_fetch

__all__ = ["Answer", "FakeOpener", "answer", "fake_opener", "http_error"]

Answer = Callable[[str], http.client.HTTPResponse]


def _headers(headers: dict[str, str]) -> Message:
    message = Message()
    for name, value in headers.items():
        message[name] = value
    return message


def answer(body: bytes, **headers: str) -> http.client.HTTPResponse:
    """An HTTP 200 answer of *body*, the header ``Content_Type`` written
    ``Content-Type``."""
    stream = io.BytesIO(body)
    response: Any = create_autospec(http.client.HTTPResponse, instance=True)
    response.read1.side_effect = stream.read1
    response.headers = _headers({k.replace("_", "-"): v for k, v in headers.items()})
    response.__enter__.return_value = response
    # A MagicMock would swallow what the block raises.
    response.__exit__.return_value = None
    typed: http.client.HTTPResponse = response
    return typed


def http_error(code: int, **headers: str) -> urllib.error.HTTPError:
    """An answer of the status *code*, as the opener raises it."""
    named = _headers({k.replace("_", "-"): v for k, v in headers.items()})
    return urllib.error.HTTPError(
        "https://host.example/", code, "status", named, io.BytesIO(b"")
    )


# pylint: disable-next=too-few-public-methods
class FakeOpener:
    """Answers each URL with *handler*, which returns or raises; *urls*
    are those requested, in order."""

    def __init__(self, handler: Answer) -> None:
        self.handler = handler
        self.urls: list[str] = []

    def open(
        self, request: urllib.request.Request, timeout: float
    ) -> http.client.HTTPResponse:
        """The answer to *request*."""
        assert timeout > 0
        self.urls.append(request.full_url)
        return self.handler(request.full_url)


def fake_opener(monkeypatch: pytest.MonkeyPatch, handler: Answer) -> FakeOpener:
    """Install a :class:`FakeOpener` of *handler* in the client."""
    opener = FakeOpener(handler)
    monkeypatch.setattr(_http_fetch, "opener", lambda _watch: opener)
    return opener

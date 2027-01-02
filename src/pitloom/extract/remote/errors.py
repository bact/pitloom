# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The error every remote source raises, with a stable code.

No Pitloom imports.
"""

from __future__ import annotations

__all__ = ["RemoteSourceError"]


class RemoteSourceError(Exception):
    """A remote source could not be read.

    ``code`` names the failure for a caller that maps it to its own
    vocabulary (``git.clone-failed``, ``git.timeout``, ``git.not-found``,
    ``git.offline``, ``git.url-invalid``, ``git.ref-not-found``,
    ``git.path-not-found``, ``git.too-many-redirects``,
    ``git.output-too-large``, ``git.too-large``, ``git.no-project``; for a
    PyPI URL ``pypi.offline``, ``pypi.url-refused``,
    ``pypi.too-many-redirects``, ``pypi.project-not-found``,
    ``pypi.release-not-found``, ``pypi.no-wheel``,
    ``pypi.no-compatible-wheel``, ``pypi.no-sdist``,
    ``pypi.response-invalid``, ``pypi.digest-mismatch``, ``pypi.too-large``,
    ``pypi.save-failed``,
    ``pypi.access-denied``, ``pypi.download-failed``,
    ``pypi.download-timeout``; for a Hugging Face
    model ``huggingface.offline``, ``huggingface.repository-not-found``
    (``input-not-found/hub``: the Hub knows no such model),
    ``huggingface.target-unconfirmed`` (the same code: the target reads as a
    path, and the Hub gave no usable answer) and, for one of its files,
    ``huggingface.access-denied``, ``huggingface.download-failed``,
    ``huggingface.download-timeout``,
    ``huggingface.too-large``, ``huggingface.url-refused``,
    ``huggingface.too-many-redirects``, ``huggingface.save-failed``; for a
    dependency's authors file, never raised to a caller,
    ``authors-file.access-denied``, ``authors-file.download-failed``,
    ``authors-file.download-timeout``,
    ``authors-file.url-refused``, ``authors-file.too-many-redirects``; and any
    code a caller's own URL check raises through :class:`RemoteSourceError`);
    the message is for the user. *pitloom_code* is the catalogued code of
    the condition when it has one, shared by the routes: ``over-cap`` for
    ``git.too-large``, ``git.output-too-large`` and ``<route>.too-large``;
    ``offline-unusable`` for each ``.offline``; ``download-timeout`` for
    ``git.timeout``; ``download-network-failed`` for a ``git.clone-failed``
    whose cause is the network, ``git-repository-unusable`` for any other
    (``git-repository-unusable/empty`` for one with no commit to read); every
    ``pypi.*``, ``huggingface.*`` and ``git.*`` code has one. It is read by
    :func:`pitloom.messages.code_of`.
    """

    def __init__(
        self, code: str, message: str, *, pitloom_code: str | None = None
    ) -> None:
        super().__init__(message)
        self.code = code
        #: The catalogued code of the condition, or ``None``.
        self.pitloom_code = pitloom_code
        #: The catalogue entry and the values its line was written from,
        #: when the error is one: a caller that goes on without the input
        #: says it again as that entry's ``WARNING:`` line.
        self.said: tuple[object, dict[str, object]] | None = None
        #: Of a download that timed out: whether the time for all of it had
        #: passed, not the time for one socket operation.
        self.past_deadline = False

    def __reduce__(
        self,
    ) -> tuple[type[RemoteSourceError], tuple[str, str], dict[str, object]]:
        """Copied and pickled by its code and message, and every attribute
        set on it: ``args`` holds the message only, so the default would call
        ``__init__`` without the code."""
        return (type(self), (self.code, str(self)), dict(self.__dict__))

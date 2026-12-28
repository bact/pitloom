# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Parse a script for the usage scan on a stack sized to its text.

Turning a long left-recursive chain (``a.b.b...``, ``f()()...``,
``a[0][0]...``, ``"a" + "a" + ...``) into a tree recurses once per link in
C. Python 3.10 checks no depth there and overflows the stack: the process
dies with no message, at about 40,000 links on a 2 MiB stack (the main thread
on Windows) and 130,000 on 8 MiB. Python 3.11 to 3.13 raise
``RecursionError`` on a stack of 2 MiB or more, but still crash on a thread
of 512 KiB. So the parse runs in a thread of its own, with a stack of 8 MiB.
On Python 3.10 that stack grows with the text: a link takes two characters
or more and about 64 bytes of stack (CPython 3.10 on Linux), so
:data:`_PARSE_STACK_PER_CHAR` leaves a fourfold margin for the 1 MiB the
usage scan reads. Later versions keep 8 MiB, the depth they refuse on the
main thread of Linux (3.14 measures its stack, and would read deeper chains
on a larger one).

See also: :mod:`pitloom.extract._usage_ast` (the walk of the tree) and
:mod:`pitloom.extract._usage_attach` (what a parse failure says).
"""

from __future__ import annotations

import ast
import io
import logging
import re
import sys
import warnings
from _thread import LockType, allocate_lock, start_new_thread
from codecs import BOM_UTF8, getincrementaldecoder
from collections import deque
from collections.abc import Callable
from functools import partial
from itertools import islice
from operator import methodcaller
from sys import setprofile, settrace
from threading import Lock, getprofile, gettrace, stack_size
from time import sleep
from tokenize import detect_encoding
from typing import Final, TypeVar

from pitloom.core.internal_error import reraise_internal
from pitloom.core.warning_capture import WARNINGS_LOCK

__all__ = [
    "CHECKS_DEPTH",
    "PARSE_ERRORS",
    "decode_python",
    "decode_text",
    "fits_a_stack",
    "on_stack_for",
    "parse_python",
    "python_encoding",
    "python_version",
    "stack_bytes",
]

log = logging.getLogger("pitloom.extract.scanner")

#: What parsing a file can raise besides a mistake in it: a null byte
#: (``ValueError`` before Python 3.12), a tree too deep for the parser
#: (``MemoryError``) or the compiler (``RecursionError``). A file can also
#: fail only on this Python: syntax it is too old to know.
PARSE_ERRORS: Final = (SyntaxError, ValueError, MemoryError, RecursionError)

_MIB: Final = 1024 * 1024
#: Stack per character of text, and the bounds of the parse thread's stack:
#: 8 MiB is the default main-thread stack on Linux; Windows refuses a thread
#: stack of 256 MiB or more. Whole MiB fit every page size (4 to 64 KiB).
_PARSE_STACK_PER_CHAR: Final = 128
_PARSE_STACK_FLOOR: Final = 8 * _MIB
_PARSE_STACK_CEILING: Final = 255 * _MIB
#: Whether this Python checks the depth of the tree it builds (3.11 or later).
CHECKS_DEPTH: Final = sys.version_info >= (3, 11)
#: ``threading.stack_size`` is process-wide: one caller sets it at a time.
_STACK_SIZE_LOCK: Final = Lock()
_CALL: Final = methodcaller("__call__")
#: Seconds the parse thread waits before each new try to install the hooks
#: of :mod:`threading` and begin its work: on Python 3.10 and 3.11 an install
#: fails while another thread is installing one, until that one is done.
_HOOK_RETRY_WAITS: Final = (0.001, 0.004, 0.016)

#: What :func:`tokenize.detect_encoding` calls UTF-8, without and with a
#: byte-order mark.
_UTF_8: Final = "utf-8"
_UTF_8_NAMES: Final = frozenset({_UTF_8, "utf-8-sig"})
#: Each byte of 0x80 or over as ``?``, a character no codec name holds.
_ASCII_MASK: Final = bytes(range(128)) + b"?" * 128
#: One line of a script and what ends it, as the interpreter splits lines.
_LINE: Final = re.compile(rb"([^\r\n]*)(\r\n|\r|\n|\Z)")

_T = TypeVar("_T")


def python_version() -> str:
    """The running interpreter as ``3.10``: the grammar a file was read as."""
    return f"{sys.version_info.major}.{sys.version_info.minor}"


def _parse(source: str) -> ast.Module:
    """*source* as a module tree, its warnings dropped. The filters are
    process-wide: :data:`pitloom.core.warning_capture.WARNINGS_LOCK` keeps
    Pitloom's other blocks that change them out meanwhile."""
    with WARNINGS_LOCK, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ast.parse(source)


def stack_bytes(chars: int, *, checks_depth: bool = CHECKS_DEPTH) -> int:
    """The parse thread's stack for a text of *chars* characters, in whole
    MiB between the floor and the ceiling; the floor on a Python that
    *checks_depth*."""
    if checks_depth:
        return _PARSE_STACK_FLOOR
    wanted = -(-chars * _PARSE_STACK_PER_CHAR // _MIB) * _MIB
    return min(max(wanted, _PARSE_STACK_FLOOR), _PARSE_STACK_CEILING)


def fits_a_stack(chars: int) -> bool:
    """Whether a thread can have the stack :func:`stack_bytes` wants for a text
    of *chars* characters on a Python that checks no depth."""
    return chars * _PARSE_STACK_PER_CHAR <= _PARSE_STACK_CEILING


def _in_order(*calls: Callable[[], object]) -> Callable[[], object]:
    """One call, good once, that makes *calls* in turn from C (``map`` over
    them): the interpreter switches threads only between bytecodes, so no
    other Python thread runs between two calls of C functions that run no
    Python code themselves."""
    return partial(deque, map(_CALL, calls), 0)


def _hooked_call(call: Callable[[], _T], begun: Callable[[], bool]) -> _T:
    """*call* in this thread under the trace and profile hooks of
    :mod:`threading` (coverage, profilers), installed as
    :class:`threading.Thread` does when one is set; *call* begins at most
    once.

    A try fails when an install raises or when a hook raises at *call*'s
    first event, which aborts the call before its first statement (CPython
    then unsets that hook). On Python 3.10 and 3.11 both happen while
    another thread installs a hook: the flag is process-wide, an audit hook
    written in Python lets threads switch in between, and coverage installs
    its tracer from within its trace function. A failed try is made again
    after each of :data:`_HOOK_RETRY_WAITS`, then *call* runs with both
    hooks unset (said at DEBUG: the thread is only unseen by a coverage
    tool or profiler). Once *begun* says true, an exception propagates.
    *begun* must be a C callable: a Python one would be a call a hook can
    abort."""
    trace, profile = gettrace(), getprofile()
    failures: list[Exception] = []
    for wait in _HOOK_RETRY_WAITS:
        try:
            if trace is not None:
                settrace(trace)
            if profile is not None:
                setprofile(profile)
            return call()
        # pylint: disable-next=broad-exception-caught
        except Exception as exc:  # tried again, else run without the hooks
            if begun():
                raise
            failures[:] = [exc]
        sleep(wait)
    # Unset before the log: logging is a call a hook can abort.
    for unset in (settrace, setprofile):
        try:
            unset(None)
        # pylint: disable-next=broad-exception-caught
        except Exception as exc:  # a hook left set: the call runs under it
            failures.append(exc)
    log.debug(
        "Usage scan: parse thread runs without hooks%s: %s",
        ", but one may stay set" if len(failures) > 1 else "",
        failures[-1],
    )
    return call()


def _hooked_outcome(
    call: Callable[[], _T],
    begun: Callable[[], bool],
    outcome: list[_T | BaseException],
    done: LockType,
) -> None:
    """The parse thread's first frame: :func:`_hooked_call` of *call*, its
    result or exception put in *outcome*, then *done* released. The frame
    is entered before any hook is installed, and a trace hook, or a hook
    at an earlier event, cannot stop it short of the release, whatever it
    does in the frames below. A profile hook that raises at the very C
    call that releases *done* still can (a ``c_call`` event fires in this
    frame, and a raise there skips the call; CPython then unsets the
    hook): that needs a deliberately hostile hook, and no known tool does
    it. Coverage uses a trace function only."""
    try:
        outcome.append(_hooked_call(call, begun))
    # pylint: disable-next=broad-exception-caught
    except BaseException as exc:  # raised again in the caller's thread
        outcome.append(exc)
    finally:
        done.release()


def _start_with_stack(work: Callable[[], None], size: int) -> bool:
    """Run *work* on a new thread with a stack of *size* bytes; ``False``
    when the size or the thread is refused (it is then not started). The
    thread starts with no trace or profile hook, so *work*'s own frame
    sees none: it can install them (see :func:`_hooked_call`).

    ``threading.stack_size`` is process-wide, so the size is set, the thread
    started and the size put back in one :func:`_in_order` call.
    ``_thread.start_new_thread`` returns once the thread exists, without
    waiting for it to run as ``threading.Thread.start`` does (that wait lets
    other threads run and start theirs with this size). On Python 3.10 and
    3.11 no other Python thread, the host's included, runs while the size is
    set. From 3.12 ``_thread.start_new_thread`` raises an audit event, so a
    Python audit hook (the host's, or the one
    :mod:`pitloom.core._models_wheel_unlistable` installs) runs in between,
    and other threads with it; they can then see, and start a thread with,
    only the floor, since every size above it is Python 3.10's.
    """
    with _STACK_SIZE_LOCK:
        previous = stack_size()
        start = _in_order(
            partial(stack_size, size),
            partial(start_new_thread, work, ()),
            partial(stack_size, previous),
        )
        try:
            start()
        except (ValueError, RuntimeError) as exc:
            reraise_internal(exc)
            log.debug("Usage scan: no parse thread with a %d-byte stack: %s", size, exc)
            return False
        finally:
            stack_size(previous)
    return True


def _masked_head(raw: bytes) -> bytes:
    r"""The first two lines of *raw*, where a coding cookie is, each ended
    by a line feed whichever of ``\r\n``, ``\r`` and ``\n`` ends it in *raw*
    (the interpreter ends a line at each; :func:`tokenize.detect_encoding`
    at a line feed only), and each byte of 0x80 or over masked after a UTF-8
    byte-order mark: Python 3.10 to 3.13's detection refuses a line that is
    not UTF-8 before it looks for the cookie, and the interpreter does not
    (``# Auteur: Jos\xe9`` above a latin-1 cookie)."""
    head = b"".join(
        match[1] + (b"\n" if match[2] else b"")
        for match in islice(_LINE.finditer(raw), 2)
    )
    bom = BOM_UTF8 if head.startswith(BOM_UTF8) else b""
    return bom + head[len(bom) :].translate(_ASCII_MASK)


def _declared_encoding(head: bytes) -> str:
    """The encoding *head* (of :func:`_masked_head`) declares by a coding
    cookie or a UTF-8 byte-order mark, else UTF-8; UTF-8 too when the cookie
    names no codec, or one the detection refuses (which differs by Python
    version, so :func:`_reads_ascii` asks again)."""
    try:
        return detect_encoding(io.BytesIO(head).readline)[0]
    except (SyntaxError, LookupError, UnicodeError):
        return _UTF_8


def _reads_ascii(encoding: str, head: bytes) -> bool:
    """Whether *encoding* reads the ASCII text *head* as ASCII does: a
    cookie can be read only in such an encoding. False for a codec that is
    no text encoding (``hex``, ``rot13``), that refuses every text
    (``undefined``) or that reads ASCII as other text (``utf-16``)."""
    try:
        return head.decode(encoding) == head.decode("ascii")
    except (LookupError, UnicodeError):
        return False


def python_encoding(raw: bytes) -> str:
    """The encoding Python reads *raw*, a script's bytes (or their head), in:
    the one its coding cookie names, else UTF-8 (a byte-order mark too). A
    cookie that names no usable codec (none of that name, or one
    :func:`_reads_ascii` refuses) is ignored."""
    head = _masked_head(raw)
    if b"coding" in head:
        with WARNINGS_LOCK, warnings.catch_warnings():
            warnings.simplefilter("ignore")
            encoding = _declared_encoding(head)
            if encoding not in _UTF_8_NAMES and _reads_ascii(encoding, head):
                return encoding
    return _UTF_8


def decode_text(raw: bytes, encoding: str, *, final: bool = True) -> str:
    """*raw* decoded as *encoding*, what the codec warns of (an invalid
    escape under ``unicode_escape``) dropped, as :func:`_parse` drops the
    parser's. Not *final*: *raw* is cut from a longer text, and a character
    its last bytes only begin is left out rather than refused.

    Raises:
        UnicodeDecodeError: *raw* is not text of *encoding*.
    """
    decode = getincrementaldecoder(encoding)().decode
    if encoding == _UTF_8:
        return decode(raw, final=final)
    with WARNINGS_LOCK, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return decode(raw, final=final)


def decode_python(raw: bytes) -> str:
    """*raw*, a script's bytes, decoded as Python reads them: in
    :func:`python_encoding`, by :func:`decode_text`. A byte-order mark
    stays, as the first character.

    Raises:
        UnicodeDecodeError: *raw* is not text of its encoding (its
            ``encoding`` is other than ``utf-8`` only for one a cookie
            named).
    """
    return decode_text(raw, python_encoding(raw))


def on_stack_for(call: Callable[[], _T], chars: int) -> _T:
    """What *call*, which parses a text of *chars* characters, returns or
    raises, made on a stack sized to that text (see the module docstring).
    When the stack or the thread is refused, a text that wants more than the
    floor (Python 3.10) is tried on a thread with the floor's stack and else
    refused as too deep, since the caller's own stack could overflow; any
    other call is made on the caller's stack.

    Raises:
        MemoryError: The text wants a larger stack than any thread could be
            started with.
    """
    outcome: list[_T | BaseException] = []
    done = allocate_lock()
    done.acquire()
    begun: list[None] = []

    def made() -> _T:
        begun.append(None)  # first: a hook can abort the call before it
        return call()

    work = partial(_hooked_outcome, made, partial(bool, begun), outcome, done)
    size = stack_bytes(chars)
    # More than the floor only on Python 3.10, which would crash, not raise,
    # on a stack too small for the text.
    beyond_floor = size > _PARSE_STACK_FLOOR
    started = _start_with_stack(work, size) or (
        beyond_floor and _start_with_stack(work, _PARSE_STACK_FLOOR)
    )
    if not started:
        if beyond_floor:
            raise MemoryError
        return call()
    done.acquire()
    result = outcome.pop()
    if isinstance(result, BaseException):
        raise result
    return result


def parse_python(text: str) -> ast.Module:
    """*text* as a module tree, parsed on a stack sized to it
    (:func:`on_stack_for`). A leading byte-order mark is dropped. An invalid
    escape (``"data\\model.ftz"``) only warns on the way, whatever the user's
    warning filters say, so the warning is dropped.

    Raises:
        SyntaxError: Not Python of this interpreter's grammar (or, after
            3.12, a null byte).
        ValueError: A null byte (before Python 3.12).
        MemoryError: The source nests too deeply for the parser, or wants a
            larger stack than any thread could be started with.
        RecursionError: The source nests too deeply for the compiler.
    """
    source = text.removeprefix("\ufeff")
    return on_stack_for(partial(_parse, source), len(source))

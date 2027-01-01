# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Clean up after a build-and-read, or another activity holding
temporary directories, before SIGTERM/SIGHUP/SIGBREAK ends the process.

The build runs as a child process tree in its own POSIX session, and its
result lives in a temporary directory until the SBOM no longer needs it.
Under ``SIG_DFL`` a signal would end Pitloom with neither the tree killed
nor the directories removed.

Contract of :class:`TerminationGuard`:

- The outermost guard in a thread owns the handling; a nested guard
  yields to it and does nothing on its own exit. Every entry point that
  holds a build-and-read result enters one, so the outermost sets the
  protected lifetime.
- Nothing is installed until :meth:`~TerminationGuard.hold` is first
  entered (e.g. a build starts); the handlers then stay until the owner
  exits.
- Each hold names its :class:`GuardedActivity`; the ``WARNING:`` a
  signal logs (``interrupted``, after the activity's frame) names the
  innermost hold running, else the latest one left ("during" and "after"
  it), since the owner is an entry point that does not know what runs
  inside it.
- Inside a hold (e.g. creating the temp directories, running the build)
  the handler only records the signal; the build's wait loop polls
  :meth:`~TerminationGuard.raise_if_pending`, kills and reaps the tree,
  and the process ends when the hold is left.
- Outside a hold (extraction, hashing, scanning) the handler itself runs
  the :meth:`~TerminationGuard.add_cleanup` callbacks, newest first, and
  ends the process at once; a removal it cut short is repeated.
- Ending: handlers reset to ``SIG_DFL`` and the signal is re-raised, so
  the exit status reads "killed by SIGTERM"; ``finally`` blocks up the
  stack don't run. If the re-raise returns (PID 1), ``SystemExit(128 +
  signum)`` is raised from the handler instead. If an interrupt cuts the
  callbacks short, the owner's exit finishes the termination.
- Callbacks also run when the owner's block ends by an exception, and are
  dropped on a normal exit (the owner released or handed on the resource).
- The owner's exit resets the guard; entering it while entered raises
  :class:`~pitloom.core.internal_error.InternalError`.

See also: :mod:`pitloom.core._models_wheel_build_subprocess` (the wait
loop) and :mod:`pitloom.core._models_wheel_build_and_read` (registers the
temp directories).
"""

from __future__ import annotations

import contextlib
import logging
import signal
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from types import FrameType, TracebackType
from typing import Final

from pitloom.core.internal_error import InternalError
from pitloom.messages import (
    BUILD_FRAME,
    FILE_LIST_FRAME,
    GIT_FRAME,
    PDM_FRAME,
    SCAN_FRAME,
    Frame,
    emit,
)
from pitloom.messages.build import (
    ACTIVITIES,
    INTERRUPTED,
    TEMP_DIR_UNWRITABLE,
    TERMINATION_SIGNALS,
    interrupted_line,
    require_codes,
)

log = logging.getLogger(__name__)

# Looked up with getattr: SIGHUP is POSIX-only, SIGBREAK (Ctrl-Break)
# Windows-only.
_TERMINATION_SIGNAL_NAMES: Final = TERMINATION_SIGNALS

# Per thread: signal handlers run in the main thread only, and a library
# call from another thread must never join the main thread's guard.
_thread_state = threading.local()


@dataclass(frozen=True)
class GuardedActivity:
    """What a :meth:`TerminationGuard.hold` protects, as its log messages
    name it.

    Raises:
        pitloom.core.internal_error.InternalError: *name* is not one of
            :data:`~pitloom.messages.build.ACTIVITIES`, or *frame* does not
            allow the ``interrupted`` and ``temp-dir-unwritable`` lines:
            checked here, since the handler that says them would lose the
            error.
    """

    #: What comes before each of its messages (``Build: ``); ``None``:
    #: nothing.
    frame: Frame | None
    #: Noun phrase after "during"/"after", e.g. ``"the build"``.
    name: str

    def __post_init__(self) -> None:
        """Check the activity against the lines that name it."""
        if self.name not in ACTIVITIES:
            raise InternalError(f"not an activity the lines name: {self.name!r}")
        require_codes(self.frame, INTERRUPTED.code, TEMP_DIR_UNWRITABLE.code)

    @property
    def prefix(self) -> str:
        """Its frame's text, for a ``DEBUG`` line."""
        return "" if self.frame is None else self.frame.render({})


BUILD_ACTIVITY: Final = GuardedActivity(BUILD_FRAME, "the build")
"""The ``--allow-build`` build-and-read."""

MODEL_SCAN_ACTIVITY: Final = GuardedActivity(SCAN_FRAME, "the AI model file copy")
"""Copying one AI model file out of a wheel. A signal waits for the copy to
end. While a reader parses the copy no hold is active, so a signal acts as
usual, which for a native parser (libhdf5, protobuf, fastText) means not
until it returns to Python; see ``working-docs/design/model-metadata-readers.md``."""

FILE_LIST_ACTIVITY: Final = GuardedActivity(FILE_LIST_FRAME, "the file discovery")
"""The process that lists a project's files, on the command line."""

GIT_FETCH_ACTIVITY: Final = GuardedActivity(GIT_FRAME, "the Git fetch")
"""Making the directory a Git URL is fetched into, on the command line."""

PDM_DISCOVERY_ACTIVITY: Final = GuardedActivity(PDM_FRAME, "a guarded activity")
"""Making the PDM file discovery's temporary build directory."""

# Before the first hold. Handlers install only in a hold, so no
# termination message names it; generic rather than claiming a build.
_NO_ACTIVITY: Final = GuardedActivity(None, "a guarded activity")


def say_termination(
    signum: signal.Signals, activity: GuardedActivity, in_hold: bool
) -> None:
    """Say the ``interrupted`` line for ending the process by *signum*,
    received inside a hold of *activity* (*in_hold*) or after it, after
    the activity's frame (checked when the activity was made)."""
    emit(
        log,
        INTERRUPTED,
        logging.WARNING,
        line=interrupted_line(in_hold=in_hold),
        frame=activity.frame,
        signal=signum.name,
        activity=activity.name,
    )


class TerminationSignal(BaseException):
    """A termination signal recorded by a :class:`TerminationGuard`, raised
    by :meth:`TerminationGuard.raise_if_pending`.

    A :class:`BaseException`, like :class:`KeyboardInterrupt`: a broad
    ``except Exception`` fallback must not turn a request to terminate
    into "carry on with static discovery".
    """

    def __init__(self, signum: int) -> None:
        super().__init__(f"received {signal.Signals(signum).name}")
        self.signum: int = signum


class TerminationGuard:
    """Context manager owning SIGTERM/SIGHUP/SIGBREAK handling while a
    held activity (a build-and-read) is running or its result is in use
    (see the module docstring for the full contract).

    Handles a signal only on the main thread and only while its handler
    is ``SIG_DFL`` -- the process would die from it anyway, without
    cleanup. A host application's own handler, or ``SIG_IGN``
    (``nohup``), is left untouched, and the guard then never records
    anything. Not entered, it records nothing either: a plain
    ``TerminationGuard()`` is the "no signal handling" value.

    As PID 1 in a container (no ``--init``) the kernel drops a
    ``SIG_DFL`` signal the process sends itself, so there the
    ``SystemExit(128 + signum)`` fallback is what ends the process
    (``docker stop`` reports 143). The same applies to a signal blocked
    in this thread.

    Windows: SIGTERM is never delivered from outside (``taskkill /F`` is
    ``TerminateProcess``, which cannot be intercepted); Ctrl-Break
    (SIGBREAK) also reaches the build directly, as it shares Pitloom's
    console.
    """

    def __init__(self) -> None:
        self.pending: signal.Signals | None = None
        self._owner: TerminationGuard | None = None
        # Handlers installed and not yet restored: only then does _handle act.
        self._armed = False
        self._pending_in_hold = False
        # The latest hold's activity, named by the messages.
        self._activity = _NO_ACTIVITY
        self._terminated = False
        self._holds = 0
        self._cleanups: list[Callable[[], None]] = []
        self._installed: list[signal.Signals] = []
        # One bound method, so "is it still ours" is an identity check.
        self._handler: Callable[[int, FrameType | None], None] = self._handle

    def raise_if_pending(self) -> None:
        """Raise :class:`TerminationSignal` once a signal was recorded."""
        if self.pending is not None:
            raise TerminationSignal(self.pending)

    def add_cleanup(self, callback: Callable[[], None]) -> None:
        """Run *callback* should the process be terminated by a signal, or
        the owner's block end by an exception, before the resource's owner
        released it. Must be idempotent and must not raise: it may run
        again after the owner's own call, or from the signal handler while
        an earlier run was cut short."""
        self._cleanups.append(callback)

    @contextlib.contextmanager
    def hold(self, activity: GuardedActivity) -> Iterator[TerminationGuard]:
        """Hold a signal until the block is left, then end the process.

        For code that must not be cut short (creating the temporary
        directories and registering their removal, starting and killing
        the build tree); it may poll :meth:`raise_if_pending` to stop
        early. The first hold on an owning guard installs the handlers.
        *activity* names what runs, in the messages of this hold and of a
        signal after it.
        """
        outer = self._activity
        self._holds += 1
        try:
            # After the count: a signal in between is recorded in this
            # hold and logged at its exit, with this name set by then.
            self._activity = activity
            self._arm()
            yield self
        finally:
            # Decrement first: a signal after it sees no hold and acts in
            # the handler; one before it is pending for the check below.
            self._holds -= 1
            if self._holds:
                # Nested: the enclosing hold is what runs again.
                self._activity = outer
            if self.pending is not None and not self._holds:
                self._terminate(self.pending)

    def __enter__(self) -> TerminationGuard:
        if self._owner is not None:
            raise InternalError("TerminationGuard is already entered")
        owner: TerminationGuard | None = getattr(_thread_state, "owner", None)
        if owner is None:
            _thread_state.owner = owner = self
        self._owner = owner
        return owner

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        owner, self._owner = self._owner, None
        if owner is not self:
            return  # Nested: the owner's exit acts.
        try:
            if self.pending is not None and not self._terminated:
                # A termination an interrupt cut short, or a recorded
                # signal nothing acted on: the first signal still ends it.
                self._terminate(self.pending)
            elif exc is not None and not self._terminated:
                # The block failed before its owner released the resources.
                self._run_cleanups()
        finally:
            self._restore()
            self.pending = None
            self._pending_in_hold = False
            self._activity = _NO_ACTIVITY
            self._terminated = False
            self._cleanups.clear()
            _thread_state.owner = None

    def _handle(self, signum: int, frame: FrameType | None) -> None:
        del frame
        if not self._armed:
            # Installed although the guard no longer is (a failed restore,
            # or other code put it back): never swallow the signal, behave
            # as SIG_DFL would.
            signal.signal(signum, signal.SIG_DFL)
            signal.raise_signal(signum)
            return
        # The first signal wins; a repeat must not change the exit status
        # nor restart a termination under way.
        if self.pending is not None:
            return
        self.pending = signal.Signals(signum)
        self._pending_in_hold = self._holds > 0
        if not self._holds:
            self._terminate(self.pending)

    def _terminate(self, signum: signal.Signals) -> None:
        """Run the cleanups, then end the process by *signum*."""
        try:
            self._run_cleanups()
        finally:
            # Also when an interrupt cuts the cleanups short: a handler left
            # installed would swallow every later signal. The owner's exit
            # then finishes the termination (_terminated still unset).
            self._restore()
        self._terminated = True
        # Best effort: running in the handler, this may interrupt a write
        # to the same stream, which then raises instead of writing.
        with contextlib.suppress(Exception):
            say_termination(signum, self._activity, self._pending_in_hold)
        signal.raise_signal(signum)
        raise SystemExit(128 + signum)

    def _arm(self) -> None:
        if self._owner is not self or self._armed:
            return
        self._armed = True
        for name in _TERMINATION_SIGNAL_NAMES:
            signum: signal.Signals | None = getattr(signal, name, None)
            if signum is None or signal.getsignal(signum) != signal.SIG_DFL:
                continue
            # Listed first, so an interrupt right after signal.signal()
            # cannot leave an unlisted handler behind.
            self._installed.append(signum)
            try:
                signal.signal(signum, self._handler)
            # ValueError: not the main thread (of the main interpreter).
            except (OSError, ValueError) as exc:
                self._installed.pop()
                log.debug("%scannot handle %s: %s", self._activity.prefix, name, exc)

    def _restore(self) -> None:
        while self._installed:
            signum = self._installed.pop()
            try:
                # Only while still ours: a handler other code installed
                # meanwhile replaced ours on purpose, and stays.
                if signal.getsignal(signum) is self._handler:
                    signal.signal(signum, signal.SIG_DFL)
            except (OSError, ValueError) as exc:
                log.debug(
                    "%scannot restore %s: %s",
                    self._activity.prefix,
                    signum.name,
                    exc,
                )
        # Last: a signal while restoring is still handled, not swallowed.
        self._armed = False

    def _run_cleanups(self) -> None:
        # Newest first, and kept rather than popped: when the handler cuts
        # this loop short, its own run repeats the interrupted callback.
        for cleanup in reversed(self._cleanups):
            # Must not raise; if one does anyway (e.g. its WARNING: hit a
            # write the handler interrupted), the rest still run.
            with contextlib.suppress(Exception):
                cleanup()

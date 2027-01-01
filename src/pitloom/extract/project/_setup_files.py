# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``setup.cfg`` and ``setup.py`` beside a ``pyproject.toml`` with a
``[project]`` table, whose ``dynamic`` fields setuptools fills from them.

See also: :mod:`pitloom.extract.project._setuptools_dynamic` (the
requirements), :mod:`pitloom.extract.project._setuptools_dynamic_fields` (the
other fields) and :mod:`pitloom.extract.project._version_beside` (the version).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Collection
from pathlib import Path

from pitloom.core.internal_error import reraise_internal
from pitloom.core.project_file import say_over_cap
from pitloom.extract.project._setuptools_options import (
    SetupOptions,
    merge_setup_options,
    unread_extras,
)
from pitloom.extract.project.setuptools_cfg import read_setup_cfg_options
from pitloom.extract.project.setuptools_py import read_setup_py_options
from pitloom.messages.metadata import relay_coded_warning

__all__ = ["SetupFiles"]

log = logging.getLogger(__name__)


class SetupFiles:
    """The two files in *project_dir*, read for the options *wanted* only; one
    that cannot be read is left out with one ``WARNING:`` relaying why
    (:func:`~pitloom.messages.metadata.relay_coded_warning`), none when
    *quiet* but for one over its cap
    (:func:`~pitloom.core.project_file.say_over_cap`), and none again when it
    is read for another field."""

    def __init__(
        self, project_dir: Path, wanted: Collection[str], *, quiet: bool = False
    ) -> None:
        self._project_dir = project_dir
        self._wanted = wanted
        self._quiet = quiet
        self._cfg_quiet = quiet
        self._py: SetupOptions | None = None

    def cfg(self, wanted: Collection[str], *, raw: bool = False) -> SetupOptions:
        """The options *wanted* of ``setup.cfg``, each as written with *raw*
        (:func:`~pitloom.extract.project.setuptools_cfg.read_setup_cfg_options`)."""

        def read() -> SetupOptions:
            return read_setup_cfg_options(
                self._project_dir, read_config=False, raw=raw, wanted=wanted
            )[0]

        quiet, self._cfg_quiet = self._cfg_quiet, True
        return _read(read, self._project_dir / "setup.cfg", quiet)

    def py(self) -> SetupOptions:
        """The options of ``setup.py``, read once."""
        if self._py is None:
            self._py = _read(
                lambda: read_setup_py_options(
                    self._project_dir, quiet=self._quiet, wanted=self._wanted
                ),
                self._project_dir / "setup.py",
                self._quiet,
            )
        return self._py

    def merged(self) -> SetupOptions:
        """The options of both files as setuptools merges them."""
        return merge_setup_options(self.cfg(self._wanted), self.py())


def _read(reader: Callable[[], SetupOptions], path: Path, quiet: bool) -> SetupOptions:
    try:
        return reader()
    except FileNotFoundError:
        return {}
    except ValueError as exc:
        reraise_internal(exc)
        # The fields left unfilled are the entry's `did`.
        if not say_over_cap(exc, path):
            relay_coded_warning(log, exc, quiet=quiet)
        return unread_extras()

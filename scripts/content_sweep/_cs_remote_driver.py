# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A remote route of the remote-route sweep, run in the tree's own process.

Run as a script by ``_cs_run.py`` with the tree's ``src`` on
``PYTHONPATH``: it points the tree's ``pitloom`` at the sweep's loopback
server and then runs the tree's own command line
(``pitloom.__main__.main``) with the provenance settings in a
``config.toml``, the SBOM written as ``sbom.json``.

What it changes in the tree's modules, as the tests' own stand-ins do
(``tests/_fake_hub.point_hub_at``, ``tests/_fake_pypi_server.point_at``),
because Pitloom has no setting for it:

- plain ``http`` is followed (Pitloom fetches over https only);
- the index's JSON API and file host are the server's (two constants of
  ``pitloom.extract.remote.pypi_url``);
- with the variable ``CONTENT_SWEEP_HUB_TIMEOUT``: the socket time limit
  of the Hub requests is that many seconds (a constant, 30 s).

The Hub itself is named the supported way, by ``HF_ENDPOINT`` in the
environment the sweep gives the run.

Usage: ``_cs_remote_driver.py CORPUS_ROOT COMMAND TARGET [FLAG ...] FORMAT
DETAIL EPOCH``.

See also: ``_cs_remote_corpus.py`` (the cases), ``_cs_project_hook_driver.py``.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from urllib.parse import urlsplit

#: The variables the sweep gives a run: the server's base URL, and a Hub
#: API time limit in seconds. Defined here alone: the sweep's modules
#: import them (this module imports nothing of the sweep).
BASE_ENV = "CONTENT_SWEEP_REMOTE_BASE"
TIMEOUT_ENV = "CONTENT_SWEEP_HUB_TIMEOUT"
_TIMEOUT_NAME = "SOCKET_TIMEOUT_SECONDS"
_SBOM = "sbom.json"
_CONFIG = "config.toml"


def point_at(base: str, timeout: str) -> None:
    """Make the tree's ``pitloom`` follow plain http and ask the server at
    *base* for the index; with *timeout* (seconds, ``""``: none) every
    module of the remote readers gets that socket time limit."""
    # pylint: disable=import-outside-toplevel
    from pitloom.extract.remote import (
        _http_fetch,
        huggingface_dataset,
        huggingface_fetch,
        pypi_url,
    )

    # pylint: enable=import-outside-toplevel
    _http_fetch.ALLOWED_SCHEMES = frozenset({"http", "https"})
    pypi_url.API_BASE = base + "/pypi/"
    pypi_url.FILE_HOSTS = frozenset({urlsplit(base).netloc})
    if timeout:
        # Where a tree holds the limit: the remote modules, or the one value
        # of the run settings that every request reads.
        modules: list[ModuleType] = [
            _http_fetch,
            huggingface_fetch,
            huggingface_dataset,
        ]
        if importlib.util.find_spec("pitloom.core.run_settings"):  # not in 0.25.2
            modules.append(importlib.import_module("pitloom.core.run_settings"))
        for module in modules:
            if hasattr(module, _TIMEOUT_NAME):
                setattr(module, _TIMEOUT_NAME, float(timeout))


def main(argv: list[str]) -> int:
    """Point the tree at the server, run its command line; return the exit
    status."""
    command, target, flags = argv[1], argv[2], argv[3:-3]
    fmt, detail, epoch = argv[-3:]
    os.environ["SOURCE_DATE_EPOCH"] = epoch
    Path(_CONFIG).write_bytes(
        f'[tool.pitloom.provenance]\nformat = "{fmt}"\ndetail = "{detail}"\n'.encode(
            "ascii"
        )
    )
    point_at(os.environ[BASE_ENV], os.environ.get(TIMEOUT_ENV, ""))
    # pylint: disable-next=import-outside-toplevel
    from pitloom.__main__ import main as loom

    sys.argv = ["loom", command, "--config", _CONFIG, "-o", _SBOM, *flags, target]
    return int(loom())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The environment a run of the Model Provenance Kit gets: a short
allow-list of the caller's variables, never a copy of them all.

Passed when set: the search path and home (``PATH``, ``HOME``; on Windows
also ``USERPROFILE``, ``SYSTEMROOT``, ``SYSTEMDRIVE``, ``WINDIR``,
``PATHEXT``, ``APPDATA``, ``LOCALAPPDATA``), the locale, the proxy and CA
variables an HTTP client honours, the Hugging Face cache location
(``HF_HOME``, ``HF_HUB_CACHE``, ``HUGGINGFACE_HUB_CACHE``,
``XDG_CACHE_HOME``), ``huggingface_hub``'s and ``transformers``' own
offline switches and implicit-token switch, the Hub it asks
(``HF_ENDPOINT``), and the kit's own database root
(``PROVENANCEKIT_DB_ROOT``). Each as it is set, a blank value too, but the
database root: that one as an absolute path (the kit runs in a working
directory of its own, where a relative one would name another directory
than the one Pitloom identifies the reference set from), and not at all
when blank (:func:`._kit_reference.db_root`). The cache as Pitloom worked
it out (:func:`._kit_cache.kit_cache_variables`): ``HF_HUB_CACHE`` the
expanded, rooted directory Pitloom looked a base model up in, and
``HF_HOME`` expanded, so a variable set for Pitloom only names the same
directory in the kit. Every other ``PROVENANCEKIT_*`` variable
(``PROVENANCEKIT_TRUST_REMOTE_CODE`` among them), ``PYTHONPATH``,
``PYTHONSTARTUP`` and anything else is not.

Set: no colour, UTF-8 output, no telemetry, the kit's remote code and
developer mode off, and the run's own temporary directory.

The Hub, as Pitloom's own Hub route decides it
(:func:`pitloom.extract.remote.endpoint_refusal`, the check
behind :func:`~pitloom.extract.remote._hub_files.hub_base`): with
``HF_ENDPOINT`` unset, the default Hub; set, the Hub it names when that
check accepts it (an https URL with a host and no user information, query
or fragment). That route sends the Hugging Face token to the origin of the
Hub it accepts, the default or the one ``HF_ENDPOINT`` names, as
``huggingface_hub`` itself does, and to no Hub it refuses. The kit's rule is
the same: ``HF_TOKEN`` is passed, and a stored login left to the caller's
``HF_HUB_DISABLE_IMPLICIT_TOKEN``, only when not offline and the Hub is
accepted. An ``HF_ENDPOINT`` the check refuses (:func:`refused_endpoint`)
is not passed on, and the run is offline for the kit. Offline, the kit gets
``HF_HUB_OFFLINE=1``, ``TRANSFORMERS_OFFLINE=1``, no token and no implicit
one.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Final, NamedTuple

from pitloom.enrich.provenance_kit._kit_cache import kit_cache_variables
from pitloom.enrich.provenance_kit._kit_reference import DB_ROOT_VARIABLE, db_root

__all__ = ["RefusedEndpoint", "kit_environment", "refused_endpoint"]

#: The variable that names another Hugging Face Hub.
HUB_ENDPOINT_VARIABLE: Final = "HF_ENDPOINT"
#: The token ``huggingface_hub`` sends when none is given.
_TOKEN: Final = "HF_TOKEN"

#: The caller's variables passed on, when set.
_PASSED: Final = (
    "PATH",
    "HOME",
    "USERPROFILE",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "WINDIR",
    "PATHEXT",
    "APPDATA",
    "LOCALAPPDATA",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "no_proxy",
    "all_proxy",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "REQUESTS_CA_BUNDLE",
    "CURL_CA_BUNDLE",
    "HF_HOME",
    "HF_HUB_CACHE",
    "HUGGINGFACE_HUB_CACHE",
    "XDG_CACHE_HOME",
    "HF_HUB_OFFLINE",
    "TRANSFORMERS_OFFLINE",
    "HF_HUB_DISABLE_IMPLICIT_TOKEN",
    HUB_ENDPOINT_VARIABLE,
)

#: Set on every run, whatever the caller's environment says.
_FIXED: Final[Mapping[str, str]] = {
    "NO_COLOR": "1",
    "PYTHONIOENCODING": "utf-8",
    "PYTHONDONTWRITEBYTECODE": "1",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "DO_NOT_TRACK": "1",
    "PROVENANCEKIT_TRUST_REMOTE_CODE": "false",
    "PROVENANCEKIT_DEV_MODE": "false",
}

#: Set on an offline run: no token a stored login holds either (a switch,
#: not a secret: built so a scanner does not read ``"1"`` as a password).
_OFFLINE: Final[Mapping[str, str]] = dict.fromkeys(
    ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_IMPLICIT_TOKEN"), "1"
)


class RefusedEndpoint(NamedTuple):
    """An ``HF_ENDPOINT`` Pitloom's own Hub route does not use: its value
    and why (:func:`~pitloom.extract.remote.endpoint_refusal`)."""

    url: str
    why: str


def refused_endpoint(source: Mapping[str, str] | None = None) -> RefusedEndpoint | None:
    """The ``HF_ENDPOINT`` of *source* (default: this process's environment)
    when Pitloom's own Hub check refuses it; ``None`` when it is unset or
    accepted."""
    given = os.environ if source is None else source
    url = given.get(HUB_ENDPOINT_VARIABLE)
    if url is None:
        return None
    # Imported here: pitloom.extract.remote loads
    # pitloom.extract.dataset.card, which imports pitloom.enrich (a
    # top-level import fails both orders); only a run with HF_ENDPOINT set
    # loads it.
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.remote import endpoint_refusal

    why = endpoint_refusal(url)
    return None if why is None else RefusedEndpoint(url, why)


def kit_environment(
    temp: str, *, offline: bool, source: Mapping[str, str] | None = None
) -> dict[str, str]:
    """The environment of one run: the variables of *source* (default:
    this process's) the module docstring lists (the database root as an
    absolute path, when not blank), the fixed ones, *temp* as
    its temporary directory, and the offline switches when *offline* or
    when its ``HF_ENDPOINT`` is refused (:func:`refused_endpoint`; then not
    passed on). The token only for an accepted Hub, never offline."""
    given = os.environ if source is None else source
    env = {
        name: given[name]
        for name in _PASSED
        # One variable on Windows, whose names are of no letter case.
        if name in given and not (os.name == "nt" and name.islower())
    }
    env.update(kit_cache_variables(given))
    database = db_root(given)
    if database is not None:
        env[DB_ROOT_VARIABLE] = database
    env.update(_FIXED)
    for name in ("TMPDIR", "TEMP", "TMP"):
        env[name] = temp
    if refused_endpoint(given) is not None:
        env.pop(HUB_ENDPOINT_VARIABLE, None)
        offline = True
    if offline:
        env.update(_OFFLINE)
    elif _TOKEN in given:
        env[_TOKEN] = given[_TOKEN]
    return env

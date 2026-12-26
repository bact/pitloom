# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which release of which package a package of a merge says it is.

Two packages that state other versions (compared as an ID registry compares
them, :func:`pitloom.id_registry.package_version_key`), or package URLs of
another type, namespace or name, are two releases. What a package does not
state tells nothing.

See also: :mod:`pitloom.assemble.spdx3._fragments_package_groups` (which
packages are one).
"""

from __future__ import annotations

from typing import Final, NamedTuple
from urllib.parse import unquote

from packaging.utils import canonicalize_name
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.id_registry import package_version_key

__all__ = ["Release", "release_of"]

#: The types whose names are one in any case.
_CASELESS: Final = frozenset({"bitbucket", "github", "huggingface"})


class Release(NamedTuple):
    """What a package says it is a release of: ``None`` where it does not."""

    #: Its version, else that of its package URL.
    version: str | None
    #: The type, the namespace and the name of its package URL, and its version.
    purl: tuple[str, str, str] | None
    purl_version: str | None

    def differs(self, other: Release) -> bool:
        """Whether both state one of these, and not the same."""
        return any(
            mine is not None and theirs is not None and mine != theirs
            for mine, theirs in zip(self, other, strict=True)
        )


def _split_purl(purl: str) -> tuple[tuple[str, str, str] | None, str | None]:
    """The type, namespace and name of *purl*, and its version; ``None`` for
    what is not a package URL."""
    scheme, _, rest = purl.partition("#")[0].partition("?")[0].partition(":")
    kind, _, path = rest.strip("/").partition("/")
    before, at, version = path.rpartition("@")
    if not at or not before or before.endswith("/"):  # an npm "@scope/name"
        before, version = path, ""
    namespace, _, name = before.strip("/").rpartition("/")
    if scheme.lower() != "pkg" or not name:
        return None, None
    kind, name = kind.lower(), unquote(name)
    namespace = unquote(namespace)
    if kind == "pypi":
        name = str(canonicalize_name(name))
    elif kind in _CASELESS:
        namespace, name = namespace.lower(), name.lower()
    return (kind, namespace, name), package_version_key(unquote(version))


def release_of(package: spdx3.software_Package) -> Release:
    """What *package* says it is a release of."""
    purl, purl_version = _split_purl(str(package.software_packageUrl or ""))
    stated = package.software_packageVersion
    version = package_version_key(None if stated is None else str(stated))
    return Release(version or purl_version, purl, purl_version)

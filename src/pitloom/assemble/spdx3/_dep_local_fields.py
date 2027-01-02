# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which dependencies PyPI need not be asked about: the lock has the hash and
the installed metadata states an author and a licence.

It is a look ahead, before the packages are built, so it reads only what is
stated and says nothing. A package whose stated values give no originator or no
licence after all is looked up when it is built
(:func:`pitloom.assemble.spdx3.deps._enrich_from_pypi`).

See also: :mod:`pitloom.assemble.spdx3.deps_pypi` (the lookups).
"""

from __future__ import annotations

import email
from importlib.metadata import PackageNotFoundError

from pitloom.assemble.spdx3._dep_groups import DependencyGroup
from pitloom.assemble.spdx3._dep_hashes import trusted_lock_hash
from pitloom.core.core_metadata_text import distribution_metadata_text
from pitloom.core.installed_packages import installed_distribution
from pitloom.core.locked_hash import LockedHash
from pitloom.extract._extract_utils import pkg_meta_get
from pitloom.extract._license_classify import is_weak_licence
from pitloom.extract.authors import stated_text
from pitloom.extract.lock.common import is_same_version

_AUTHOR_HEADERS = ("Author", "Author-email", "Maintainer", "Maintainer-email")
_LICENCE_HEADERS = ("License-Expression", "License")


def seems_filled_locally(
    group: DependencyGroup,
    locked_hashes: dict[str, LockedHash],
    locked_versions: dict[str, str] | None,
) -> bool:
    """Whether the lock and the installed copy of *group*'s package state all
    that PyPI is asked for; *locked_versions* as
    :func:`~pitloom.assemble.spdx3._dep_hashes.trusted_lock_hash` has it."""
    name, version = group.name, group.version
    if trusted_lock_hash(name, version, locked_hashes, locked_versions) is None:
        return False
    try:
        text = distribution_metadata_text(installed_distribution(name)).text
    except PackageNotFoundError:
        return False
    stated = email.message_from_string(text)
    if not is_same_version(pkg_meta_get(stated, "Version"), version):
        return False
    if not any(stated_text(pkg_meta_get(stated, key)) for key in _AUTHOR_HEADERS):
        return False
    licences = [pkg_meta_get(stated, key) for key in _LICENCE_HEADERS]
    return any(one.strip() and not is_weak_licence(one) for one in licences) or any(
        one.startswith("License ::") for one in stated.get_all("Classifier") or []
    )

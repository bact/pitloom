# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which base model an ``ai_AIPackage`` is, read from what it carries: the
one rule by which a base model stated of a model finds its package in a
document (:mod:`pitloom.assemble.spdx3._ai_base_model`), and a fragment's
stub the package it stands for in a merge
(:mod:`pitloom.assemble.spdx3._fragments_base_stubs`).

See also: :mod:`pitloom.core.base_model_display` (the identity).
"""

from __future__ import annotations

from collections.abc import Sequence

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.base_model_display import (
    BaseDetail,
    BaseIdentity,
    base_identity,
    without_written,
)
from pitloom.core.base_model_key import (
    base_model_identity,
    base_model_key,
    package_key,
)
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT

__all__ = ["name_key", "names_base", "stub_identity"]


def name_key(package: spdx3.ai_AIPackage) -> str:
    """What *package*'s name is compared by
    (:func:`~pitloom.core.base_model_key.package_key`: a Hub
    repository id in any letter case is one model, ``Org-A/Llama`` is
    ``org-a/llama``; any other name is itself)."""
    return package_key(str(package.name))


def _locators(package: spdx3.ai_AIPackage) -> list[str]:
    """The locators the stub *package* points at its base model by; none
    for a package that is no stub."""
    return [
        str(locator)
        for ref in package.externalRef
        if isinstance(ref, spdx3.ExternalRef) and ref.comment == BASE_MODEL_REF_COMMENT
        for locator in ref.locator
    ]


def _stated_identity(package: spdx3.ai_AIPackage) -> frozenset[str]:
    """The keys the base model each locator of the stub *package* names
    is compared by
    (:func:`~pitloom.core.base_model_key.base_model_identity`):
    a locator keeps a URL parameter's value that its name leaves out
    (``?model_key=llama``); none for a package that is no stub."""
    return frozenset().union(*map(base_model_identity, _locators(package)))


def names_base(
    package: spdx3.ai_AIPackage, names: frozenset[str], identity: BaseIdentity
) -> bool:
    """Whether *package*, one the document describes, is the base model of
    *identity* (whose name compares as *names*): by its name, and when the
    identity holds more than the name (a URL parameter's value the name
    leaves out), only when its locator names the same model."""
    if name_key(package) not in names:
        return False
    plain = without_written(identity.keys)
    return plain == names or bool(_stated_identity(package) & plain)


def stub_identity(
    stub: spdx3.ai_AIPackage, organizations: Sequence[str]
) -> BaseIdentity:
    """The identity of the base model the *stub* stands for, as it was
    stated: its locator's when that names it, else that of a display name
    at that locator; with its version and the first of *organizations*
    (the names of its ``originatedBy``)."""
    name = str(stub.name)
    url = next(iter(_locators(stub)), None)
    display = url is None or base_model_key(url)[0] != name
    detail = BaseDetail(
        display,
        version=str(stub.software_packageVersion or "") or None,
        organization=next(iter(organizations), None),
        url=url if display else None,
    )
    return base_identity(name if url is None or display else url, detail)

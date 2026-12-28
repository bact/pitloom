# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's originators and supplier as SPDX 3 ``originatedBy`` and
``suppliedBy`` Agents.

One helper for every surface that builds an ``ai_AIPackage``
(:func:`pitloom.assemble.spdx3.ai.add_ai_models` and
:func:`pitloom.assemble.spdx3.document.build_model`), and one mapping of an
originator's name to its Agent (:func:`originator_agents`), which a base
model's stub shares (a GGUF entry's ``organization``).

See also: :mod:`pitloom.core.model_originators` (the names a reader keeps).
"""

from __future__ import annotations

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._agents import (
    Doc,
    add_originated_by,
    generic_agent,
)
from pitloom.assemble.spdx3._ai_package import warn_related_name_cut
from pitloom.assemble.spdx3._display_text import MODEL_ORIGINATOR, MODEL_SUPPLIER
from pitloom.core.ai_metadata import (
    AiModelMetadata,
)
from pitloom.core.model_name_cap import (
    cap_model_name,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter


def _capped(raw: object) -> tuple[str, bool] | None:
    """*raw* stripped and cut as a model's own name is, and whether it was
    cut; ``None`` for a blank name or one that is not a ``str``."""
    stripped = raw.strip() if isinstance(raw, str) else ""
    if not stripped:
        return None
    name = cap_model_name(stripped)
    return name, name != stripped


def originator_agents(
    names: list[str], doc: Doc, exporter: Spdx3JsonExporter
) -> tuple[list[str], list[tuple[str, spdx3.Element]], bool]:
    """The ids of the generic ``Agent`` of each name of *names*, in order,
    each once, cut as a model's own name is (a blank name or one that is
    not a ``str`` skipped); the Agents created, labelled
    :data:`~pitloom.assemble.spdx3._display_text.MODEL_ORIGINATOR`; and
    whether a name was cut (the caller says so)."""
    created: list[tuple[str, spdx3.Element]] = []
    ids: list[str] = []
    cut = False
    for raw in names:
        capped = _capped(raw)
        if capped is None:
            continue
        spdx_id, agent = generic_agent(capped[0], doc, exporter)
        if agent is not None:
            created.append((MODEL_ORIGINATOR, agent))
        cut = cut or capped[1]
        ids.append(spdx_id)
    return list(dict.fromkeys(ids)), created, cut


def add_model_originators(
    ai_pkg: spdx3.ai_AIPackage,
    ai_model: AiModelMetadata,
    doc: Doc,
    exporter: Spdx3JsonExporter,
) -> list[tuple[str, spdx3.Element]]:
    """Set *ai_pkg*'s ``originatedBy`` to one generic ``Agent`` per name in
    *ai_model*'s ``originators``, in source order, then its ``suppliedBy``
    to the Agent of its ``supplier``; return the Agents created, labelled
    for :func:`~pitloom.assemble.spdx3._ai_package.finish_ai_package`.

    *doc* is the creation info, document name and uuid. A name is cut as
    the model's own name is, all cuts said in one ``WARNING:``; a blank name
    or one that is not a ``str`` is skipped. An Agent of the same name
    already in *exporter* (an originator, another model's) is reused, so a
    supplier that is also an originator is one element. Only a source that
    states a supplier (a hub repository owner) gives a ``suppliedBy``.
    """
    ids, created, originator_cut = originator_agents(
        ai_model.originators, doc, exporter
    )
    cut = [f"{MODEL_ORIGINATOR} name"] if originator_cut else []
    add_originated_by(ai_pkg, ids)
    supplier = _capped(ai_model.supplier)
    if supplier is not None:
        spdx_id, agent = generic_agent(supplier[0], doc, exporter)
        if agent is not None:
            created.append((MODEL_SUPPLIER, agent))
        if supplier[1] and spdx_id not in ids:
            cut.append(f"{MODEL_SUPPLIER} name")
        ai_pkg.suppliedBy = spdx_id
    if cut:
        warn_related_name_cut(", ".join(cut), ai_model)
    return created

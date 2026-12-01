# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The datasets of a base model in SPDX 3.0.1: the datasets its own card
states
(:attr:`~pitloom.core.base_model.BaseModelReference.datasets`) are
relationships from the **base model's** package (a stub, or the document's
own model it is) to dataset packages, never from the model that names it
(the fine-tune was not trained on them directly). A relationship is the
base reference's dataset role (``trainedOn``), mapped as a model's own
(:data:`pitloom.assemble.spdx3.dataset.ROLE_TO_RELATIONSHIP_V3_0_1`).

One dataset is one package for the whole document: a dataset a model of the
document builds a package of is that package
(:class:`~pitloom.assemble.spdx3._dataset_registry.DatasetRegistry`), and a
relationship the base package has to it already (its own model card, when the
base is a model of the document) is not written twice. A base model is drawn
once, whatever number of models name it. Every assembler draws through
:func:`add_base_datasets`, after the models' own datasets, so the model's own
package is the one a shared dataset keeps.

See also: :mod:`pitloom.assemble.spdx3._ai_lineage` (the base model's
package and edge) and :mod:`pitloom.extract.remote.huggingface_base` (where
the datasets are read).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model import BaseModelReference

if TYPE_CHECKING:
    from pitloom.assemble.spdx3._ai_lineage import LineageContext

__all__ = ["PendingDatasets", "add_base_datasets", "note_base_datasets"]


@dataclass(frozen=True)
class PendingDatasets:
    """The datasets of a base model package, noted for
    :func:`add_base_datasets`."""

    #: The package of the model that names the base: its display-text
    #: warnings are said with that model's.
    from_id: str
    #: The base model's package.
    base_id: str
    reference: BaseModelReference
    ai_model: AiModelMetadata
    #: The creation info of the elements: the enrichment run's that read
    #: the datasets, else the document's.
    creation_info: spdx3.CreationInfo


def note_base_datasets(
    ctx: LineageContext,
    ends: tuple[str, str],
    reference: BaseModelReference,
    ai_model: AiModelMetadata,
    creation_info: spdx3.CreationInfo,
) -> None:
    """Note the datasets *reference* holds for :func:`add_base_datasets`,
    of the base model's package ``ends[1]`` named by the model's package
    ``ends[0]``: the first model to name a base gives its text warnings.
    Nothing when *reference* holds none, the base is noted already, or it
    is the model itself."""
    from_id, base_id = ends
    if not reference.datasets or from_id == base_id or base_id in ctx.noted:
        return
    ctx.noted.add(base_id)
    ctx.pending.append(
        PendingDatasets(from_id, base_id, reference, ai_model, creation_info)
    )


def add_base_datasets(
    ctx: LineageContext,
) -> dict[str, list[tuple[str, spdx3.Element]]]:
    """Draw the datasets noted so far (then forget them), after every model's
    own: each base model's relationships to dataset packages, a dataset the
    document has a package of reusing it. Return the elements created,
    labelled, by the package of the model that named the base, to be settled
    with the rest of that model's text
    (:func:`~pitloom.assemble.spdx3._ai_package.finish_ai_package`)."""
    # Late import: dataset.py imports the assembler's text module, which
    # this one is imported beside.
    # pylint: disable-next=import-outside-toplevel
    from pitloom.assemble.spdx3.dataset import add_datasets_for_model

    pending = list(ctx.pending)
    ctx.pending.clear()
    created: dict[str, list[tuple[str, spdx3.Element]]] = {}
    for item in pending:
        created.setdefault(item.from_id, []).extend(
            add_datasets_for_model(
                item.base_id,
                item.reference.datasets or [],
                item.creation_info,
                ctx.doc_name,
                ctx.doc_uuid,
                ctx.exporter,
                ai_model=item.ai_model,
                provenance_config=ctx.provenance_config,
                encoder=ctx.encoder,
                registry=ctx.datasets,
                reuse=True,
            )
        )
    return created

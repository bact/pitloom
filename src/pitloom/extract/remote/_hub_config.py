# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The JSON config files of a Hugging Face Hub model (``config.json`` and
the like).

See also: :mod:`pitloom.extract.remote.huggingface_fetch` (its other files),
:mod:`pitloom.extract._model_sidecars` (the same files beside a local model).
"""

from __future__ import annotations

import json
import logging
from typing import Any

from pitloom.core import claim as cm
from pitloom.core.internal_error import reraise_internal
from pitloom.core.json_encoding import failed_as_utf8
from pitloom.extract._json_io import said_json_failure
from pitloom.extract._model_sidecars import CONFIG_USE
from pitloom.extract.remote._hub_files import HUB_JSON_CAP, FileKind, HubFiles
from pitloom.messages import emit
from pitloom.messages.files import warn_file_unreadable
from pitloom.messages.text import JSON_MALFORMED

log = logging.getLogger(__name__)

__all__ = ["load_hub_config"]


def load_hub_config(
    hub: HubFiles, model_id: str, filename: str, revision: str | None = None
) -> dict[str, Any] | None:
    """Download *filename* from *model_id* (within :data:`HUB_JSON_CAP`)
    and return the JSON object it holds, or ``None``: silently when the
    repository does not hold it (a model without ``generation_config.json``),
    with one ``WARNING:`` when the download fails or is over the cap
    (:meth:`HubFiles.read`), or when it is not UTF-8
    (``file-unreadable/not-utf8``) or no JSON object (``json-malformed``),
    each as beside a local model and kept as a source outcome."""
    kind = FileKind(HUB_JSON_CAP, f"{filename} not read", cm.KIND_REPOSITORY)
    local_path = hub.read(model_id, filename, revision=revision, kind=kind)
    if local_path is None:
        return None
    said: dict[str, Any] = {"file": f"{model_id}/{filename}", "use": CONFIG_USE}
    try:
        # Bytes, not text: a UTF-8 BOM is accepted, as the format allows.
        data = json.loads(local_path.read_bytes())
    except OSError as exc:
        warn_file_unreadable(log, exc, **said)
        return None
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        if failed_as_utf8(exc):
            warn_file_unreadable(log, exc, **said)
        else:
            emit(
                log,
                JSON_MALFORMED,
                logging.WARNING,
                failure=said_json_failure(exc),
                **said,
            )
    else:
        if isinstance(data, dict):
            return data
        emit(log, JSON_MALFORMED, logging.WARNING, **said)
    hub.outcomes.keep_malformed(
        ("model", model_id), cm.SourceRef(label=filename, kind=cm.KIND_REPOSITORY)
    )
    return None

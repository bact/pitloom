# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The values only the Model Provenance Kit report lines name: the report's
subject, the kit's reference model, a declared base model, the key a report
holds of the wrong shape, a model's config contradictions and the kit
versions Pitloom was tested with.

See also: :mod:`pitloom.messages._fields` (every field, these included) and
:mod:`pitloom.messages._provenance_report` (the lines).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from pitloom.messages._field_type import Field
from pitloom.messages._field_writers import free_name_text, plain_text

#: One step of a report key path: a known key, an index after it.
_STEP: Final = r"[a-z][a-z0-9_]*(?:\[[0-9]+\])?"

#: The Model Provenance Kit lines' fields.
PROVENANCE_FIELDS: Final[Mapping[str, Field]] = MappingProxyType(
    {
        "subject": Field(
            r".+",
            free_name_text,
            "<subject>",
            "the model a Model Provenance Kit report names as its subject (a "
            "local path or a Hugging Face model id), as the report states it, "
            "cut short; escaped when it holds a control character",
            free=True,
        ),
        "kit_model": Field(
            r".+",
            free_name_text,
            "<kit-model>",
            "the model the Model Provenance Kit compared with (a name of its "
            "database, `gpt2`, or a Hugging Face model id), as the report "
            "states it, cut short; escaped when it holds a control character",
            free=True,
        ),
        "base": Field(
            r".+",
            free_name_text,
            "<base>",
            "a base model the model declares (its card or its file), as "
            "stated, cut short; escaped when it holds a control character",
            free=True,
        ),
        "report_key": Field(
            rf"top level|{_STEP}(?:\.{_STEP})*",
            plain_text,
            "<key>",
            "the key of the report that is missing or of the wrong type, "
            "as a path of known keys (`matches[3].scores.eas`), or `top level`",
        ),
        "inconsistencies": Field(
            r".+",
            free_name_text,
            "<inconsistencies>",
            "each config field the weights contradict, with the value "
            "declared and the values observed (`num_hidden_layers declared 12 "
            "observed 6`), comma-separated, cut short; escaped when it holds "
            "a control character",
            free=True,
        ),
        "kit_versions": Field(
            r"[<>=!~][<>=!~0-9A-Za-z.*+, ]*",
            plain_text,
            "<kit-versions>",
            "the Model Provenance Kit versions Pitloom was tested with, as a "
            "PEP 440 version specifier (`==1.2.*`)",
        ),
    }
)

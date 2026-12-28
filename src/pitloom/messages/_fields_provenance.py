# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The values the Model Provenance Kit and base model lines name: the
kit's reference model, a declared base model (and, of two spellings of
one, the one kept and where each was stated), the key a run's report
holds of the wrong shape, a model's config contradictions and the kit
versions Pitloom was tested with.

See also: :mod:`pitloom.messages._fields` (every field, these included),
:mod:`pitloom.messages._provenance_scan` and
:mod:`pitloom.messages._provenance_match` (the lines).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from pitloom.messages._field_type import Field
from pitloom.messages._field_writers import (
    file_text,
    free_name_text,
    plain_text,
    url_name_text,
    url_names_text,
)

#: One step of a report key path: a known key, an index after it.
_STEP: Final = r"[a-z][a-z0-9_]*(?:\[[0-9]+\])?"

#: The Model Provenance Kit lines' fields.
PROVENANCE_FIELDS: Final[Mapping[str, Field]] = MappingProxyType(
    {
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
            url_name_text,
            "<base>",
            "a base model the model declares (its card, its file or the "
            "Hub), as stated, credentials masked, cut short; escaped when it "
            "holds a control character",
            free=True,
        ),
        "kept_base": Field(
            r".+",
            url_name_text,
            "<kept-base>",
            "the earlier spelling of a base model, as `<base>` names one",
            free=True,
        ),
        "kept_bases": Field(
            r".+",
            url_names_text,
            "<kept-bases>",
            "the base models one statement names alike, each as `<base>` "
            "names one, with the version and organisation stated of it, "
            "comma-separated",
            free=True,
        ),
        "base_source": Field(
            r".+",
            url_name_text,
            "<base-source>",
            "the file that states a base model, as its claim names it "
            "(`README.md`), else the model's own; cut short, escaped when it "
            "holds a control character",
            free=True,
        ),
        "kept_source": Field(
            r".+",
            url_name_text,
            "<kept-source>",
            "the file that states the earlier spelling, as `<base-source>` names one",
            free=True,
        ),
        "broken_rules": Field(
            r"[a-z][a-z-]*(?:, [a-z][a-z-]*)*",
            plain_text,
            "<broken-rules>",
            "each rule of a conflict record, claim or source outcome that one "
            "breaks, by its code "
            "(`source-missing`), sorted, comma-separated",
        ),
        "claim_field": Field(
            r".+",
            free_name_text,
            "<claim-field>",
            "the field a claim is about, as the claim names it "
            "(`base_model`, `hyperparameter.lr`); escaped when it holds a "
            "control character",
            free=True,
        ),
        "run": Field(
            r".+",
            file_text,
            "<run>",
            "a run of the Model Provenance Kit: `provenancekit`, its subcommand "
            "and its operands (a model directory, then a base model for a "
            "compare), URL credentials masked; in quotes, escaped, when it "
            "holds a control character",
            free=True,
        ),
        "report_key": Field(
            rf"top level|{_STEP}(?:\.{_STEP})*",
            plain_text,
            "<key>",
            "the key of a run's report that is missing or of the wrong type, "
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

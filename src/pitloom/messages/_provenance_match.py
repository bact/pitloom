# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What Pitloom says of what a run of the Model Provenance Kit
(``--provenance-scan``) reported: ``provenance-report-malformed`` (output
that is no report of the kit), ``base-model-conflict`` (the weights and the
card disagree), ``base-model-ambiguous`` (a match that cannot be tied to
the declared base model, or named), ``model-config-conflict`` (config
values the weights contradict) and the count of candidates the weights do
not confirm.

See also: :mod:`pitloom.enrich.provenance_kit._enricher` (their caller),
:mod:`pitloom.messages._provenance_match_say` (saying them) and
:mod:`pitloom.messages._provenance_scan` (the lines of a run).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._summary import Summary
from pitloom.messages._types import ASK_FIRST, Line, Message

#: The release that first prints these lines.
_SINCE: Final = "0.26.0"
#: The page of the reference that lists them.
TOPIC: Final = "provenance-match"

#: Output that is not JSON.
REPORT_NOT_JSON_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: output could not be parsed as JSON; %(failure)s; "
    "nothing read",
)
#: Output whose top level is no JSON object.
REPORT_NOT_OBJECT_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: output holds no JSON object at its top level; "
    "nothing read",
)
#: Output nested deeper than a report of the kit is.
REPORT_TOO_DEEP_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: output nests objects and lists deeper than "
    "%(number)s levels; nothing read",
)
#: Output whose shape is not the kit's.
NOT_A_REPORT_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: output is not a provenancekit compare or scan "
    "report; %(report_key)s is missing or of the wrong type; nothing read",
)
PROVENANCE_REPORT_MALFORMED: Final = Message(
    code="provenance-report-malformed",
    condition="malformed",
    lines=(
        REPORT_NOT_JSON_LINE,
        REPORT_TOO_DEEP_LINE,
        REPORT_NOT_OBJECT_LINE,
        NOT_A_REPORT_LINE,
    ),
    summary="A run of the Model Provenance Kit (--provenance-scan) exited 0 "
    "and its standard output is not a report of the kit's scan --json or "
    "compare --json: it is not JSON (NaN or Infinity where a number goes is "
    "not), it nests objects and lists deeper than 16 levels (a report of "
    "the kit nests four), its top level is not an object, or a key the "
    "report must hold is missing or holds a value of the wrong type (top "
    "level: neither model_info and matches, nor model_a, model_b and "
    "scores; a score that is a number no float holds, as 1e999, is of the "
    "wrong type). The line names the run: provenancekit, its subcommand and "
    "its operands.",
    did="Read nothing of that run, never half of it; the model is still "
    "listed, with what any other run found, and the SBOM records the run as "
    "a source that failed, beside any claim (source outcome failed, reason "
    "tool-incompatible). "
    "The exit status does not change.",
    effect="thinner",
    actor="user",
    advice="Tell the user which run of the kit wrote no report Pitloom can "
    "read, and what the line names. A kit of a version Pitloom does not "
    "support (provenance-kit-unsupported, earlier in the run) is the likely "
    "cause: they install a supported version in its own environment and "
    "generate again. Do not install, upgrade or downgrade the kit for them; "
    f"{ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: A confirmed match that is not the declared base model.
UNDECLARED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model %(name)s shares weights with %(kit_model)s, "
    "none of its declared base models; both kept, %(base)s first",
)
#: A compare against the declared base model the weights rule out.
NOT_MATCHED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model %(name)s does not share weights with "
    "declared base model %(base)s; declared base model kept",
)
BASE_MODEL_CONFLICT: Final = Message(
    code="base-model-conflict",
    condition="conflict",
    lines=(UNDECLARED_LINE, NOT_MATCHED_LINE),
    summary="A run of the Model Provenance Kit disagrees with the base model "
    "the model's card declares: the weights confirm a model of the kit's "
    "reference set that is none of them, or a compare against the declared "
    "base model is Not Matched. The line names the model's file and a "
    "declared base model.",
    did="Kept the declared descendantOf as stated. A confirmed match is "
    "recorded too: a claim under base_model_match, an other relationship "
    "(comment weight match: sharesWeightsWith) to the reference model, and a conflict "
    "record of the field base_model, that base model first. A Not Matched "
    "compare is said by this line only: it writes no conflict record, and "
    "when no run confirms a match the model's source outcome is "
    "inconclusive, reason no-match. The exit status does not change.",
    effect="weaker",
    actor="user",
    advice="Tell the user the model's declared lineage and the kit's weight "
    "comparison disagree, as the line says: the card may name the wrong base "
    "model, or the model may not be what it claims. They check the model's "
    "origin. Do not edit the card or drop either record for them; "
    f"{ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: A kit reference whose short name cannot be told from the declared base.
SHORT_NAME_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: cannot tell from the report whether %(kit_model)s is "
    "declared base model %(base)s; recorded as a weight match",
)
#: A confirmed match the kit names by no Hugging Face model id.
UNNAMED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model %(name)s matches a model the kit names by "
    "no Hugging Face model id; match not recorded",
)
#: A confirmed match named as the scanned model is.
OWN_NAME_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: model %(name)s matches %(kit_model)s of the "
    "kit's reference set, the name it has itself; match not recorded",
)
#: A run of a folder holding several weights the kit loads, not tied to
#: the file it is of.
UNATTRIBUTED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: cannot tell that provenancekit loaded this file "
    "of its directory, not other weights beside it: %(why)s; that run's "
    "findings not recorded",
)
BASE_MODEL_AMBIGUOUS: Final = Message(
    code="base-model-ambiguous",
    condition="ambiguous",
    lines=(SHORT_NAME_LINE, UNNAMED_LINE, OWN_NAME_LINE, UNATTRIBUTED_LINE),
    summary="A confirmed Model Provenance Kit match cannot be tied to a "
    "model: the kit names its reference model by a short name of its "
    "database (gpt2) whose namespace, in the family id, does not spell the "
    "declared base model's owner; or it names it by a text that is no "
    "Hugging Face model id, which the SBOM does not take as a model's name; "
    "or (the INFO: line) it names it as the scanned model is named (the "
    "name its files state, else its file's name without the suffix, "
    "compared as Hugging Face model ids are), so a relationship would link "
    "the model to itself: the match may be the model's own entry of the "
    "reference set, or another model of that name. Or a run of a directory "
    "holding several weights the kit loads (model.safetensors and "
    "pytorch_model.bin) cannot be tied to the file it is of: the kit goes "
    "on to the next weights without saying so when the first fails to "
    "load, and its own record of what it loaded (kept in the run's private "
    "cache directory) is missing, of a kit version Pitloom was not tested "
    "with, says it streamed the weights, or names other weights. The line "
    "names the model's file.",
    did="For a short name, recorded the match (a claim under "
    "base_model_match and an other relationship, comment "
    "weight match: sharesWeightsWith, to the reference model), neither as "
    "agreeing with the card nor as a conflict. For a name that is no model id, or the "
    "model's own name, recorded nothing of the match, and no source outcome "
    "saying the runs matched nothing either (a run that gave no report is "
    "still recorded as failed). For a run not tied to the file, recorded "
    "nothing of that run, and no source outcome for it. The exit status "
    "does not change.",
    effect="weaker",
    actor="user",
    advice="Tell the user the kit's match could not be tied to the declared "
    "base model, or to a model's name, as the line says. Pitloom compares "
    "with a declared base model that is a Hugging Face model id when it "
    "is in the local Hugging Face cache (and HF_ENDPOINT is not refused), "
    "which names it exactly. For the INFO: line there is nothing "
    "to do: the kit found the model under its own name. For a run not "
    "tied to the file, they put the model alone in a directory, as "
    "model.safetensors. Do not run the kit for them; "
    f"{ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: Config fields the weights contradict.
CONFIG_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model %(name)s states config values its weights "
    "contradict: %(inconsistencies)s; declared values kept",
)
MODEL_CONFIG_CONFLICT: Final = Message(
    code="model-config-conflict",
    condition="conflict",
    lines=(CONFIG_LINE,),
    summary="A run of the Model Provenance Kit lists config_inconsistent "
    "entries: fields of the model's config.json (num_hidden_layers, "
    "vocab_size) whose declared value the weights contradict. The line "
    "names the model's file.",
    did="Kept what the model's own files state; the contradiction is said "
    "here and is not written to the SBOM. The exit status does not change.",
    effect="weaker",
    actor="user",
    advice="Tell the user the model's config does not describe its weights, as "
    "the line says: an edited config, or weights replaced after the config was "
    "written. They check where the model came from. Do not edit the config "
    f"for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: The candidates of a scan the weights do not confirm.
UNCONFIRMED_SUMMARY: Final = Summary(
    template="FILE=%(file)s: %(number)s candidate(s) not confirmed by the "
    "weights for model %(name)s; none recorded",
    meaning="How many of the candidates a Model Provenance Kit scan lists "
    "for a model (its nearest reference models, matched or not) are not a "
    "Confirmed Match with weights_agree: none of them is recorded.",
    topic=TOPIC,
)

ENTRIES: Final = (
    PROVENANCE_REPORT_MALFORMED,
    BASE_MODEL_CONFLICT,
    BASE_MODEL_AMBIGUOUS,
    MODEL_CONFIG_CONFLICT,
)
SUMMARIES: Final = (UNCONFIRMED_SUMMARY,)

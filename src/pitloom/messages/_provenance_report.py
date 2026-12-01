# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Model Provenance Kit report (``provenancekit compare|scan --json``)
given to Pitloom says, and where it cannot be used:
``provenance-report-malformed``, ``provenance-report-no-effect``,
``base-model-conflict``, ``base-model-ambiguous``,
``model-config-conflict``, and the summary of the candidates the weights do
not confirm. A report that is missing, cannot be read or is no JSON object
is ``input-not-found``, ``file-unreadable`` or ``json-malformed``, said
``for the provenance report``; one over its cap is ``over-cap``.

See also: :mod:`pitloom.enrich.provenance_kit` (the reader and the
enricher) and :mod:`pitloom.messages._provenance_report_say` (saying them).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._summary import Summary
from pitloom.messages._types import ASK_FIRST, Line, Message, warning_twins

#: The release that first prints these lines.
_SINCE: Final = "0.26.0"
#: The page of the reference that lists them.
TOPIC: Final = "provenance-kit"

#: A report whose shape is not the kit's.
NOT_A_REPORT_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: not a provenancekit compare or scan report; "
    "%(report_key)s is missing or of the wrong type",
)
PROVENANCE_REPORT_MALFORMED: Final = Message(
    code="provenance-report-malformed",
    condition="malformed",
    lines=warning_twins((NOT_A_REPORT_LINE,)),
    summary="A file given as a Model Provenance Kit report (--provenance-report, "
    "the provenance_report argument or the [tool.pitloom] provenance-report "
    "key) is JSON but not a report of the kit's compare or scan --json: a "
    "key the report must hold is missing, or a value is of the wrong type "
    "(top level: neither model_info and matches, nor model_a, model_b and "
    "scores). As a WARNING, the same of the output of a run of the kit "
    "(--provenance-scan), named by the run (provenancekit, its subcommand "
    "and operands).",
    did="Read nothing of the report and wrote no SBOM: the call raises "
    "ValueError carrying the code, and a command exits 1. As a WARNING, read "
    "nothing of that run; the SBOM is written, the model listed.",
    effect="not-written",
    actor="user",
    advice="Tell the user which report is not a Model Provenance Kit report "
    "and which key the line names. They give the file the kit wrote with "
    "--json (standard output only; its standard error is not part of it), "
    "or leave the report out, and run again. Do not edit, regenerate or "
    f"replace the report for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: A report whose subject is no model the SBOM describes.
NO_MODEL_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: names no model of this SBOM as its subject: "
    "%(subject)s; report not applied",
)
PROVENANCE_REPORT_NO_EFFECT: Final = Message(
    code="provenance-report-no-effect",
    condition="no-effect",
    lines=(NO_MODEL_LINE,),
    summary="A Model Provenance Kit report names as its subject (a scan's "
    "model_path, either side of a compare) neither the Hugging Face model id "
    "of a model the SBOM describes nor the directory of its file (a relative "
    "path resolves "
    "against the current directory).",
    did="Recorded nothing of the report; the exit status does not change.",
    effect="thinner",
    actor="user",
    advice="Tell the user the report names another model than the SBOM "
    "describes, as the line says. They run the kit on the model's own directory "
    "or Hub id, or name the report for the SBOM of that model, and generate "
    f"again. Do not run the kit or generate again for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: A confirmed match that is no declared base model, while bases are
#: declared.
UNDECLARED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model %(name)s shares weights with %(kit_model)s, "
    "which is not a declared base model; both kept",
)
#: A compare against a declared base model the weights rule out.
NOT_MATCHED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model %(name)s does not share weights with "
    "declared base model %(base)s; both kept",
)
BASE_MODEL_CONFLICT: Final = Message(
    code="base-model-conflict",
    condition="conflict",
    lines=(UNDECLARED_LINE, NOT_MATCHED_LINE),
    summary="A Model Provenance Kit report disagrees with the base models the "
    "model declares (its card or its file): the weights confirm a model that "
    "is not one of them, or a compare against a declared base model is Not "
    "Matched.",
    did="Kept both records: the declared descendantOf as stated, and the "
    "kit's finding (a confirmed match as an other relationship, comment "
    "shares-weights-with, to the reference model; a Not Matched compare in "
    "the kit's annotation on the model). The exit status does not change.",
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

#: A kit reference whose short name cannot be told from a declared base.
SHORT_NAME_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: cannot tell from the report whether %(kit_model)s is "
    "declared base model %(base)s; recorded as shares-weights-with",
)
#: A compare whose other model is a local path.
LOCAL_OTHER_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model %(name)s was compared with a model named "
    "by a local path; no relationship recorded",
)
BASE_MODEL_AMBIGUOUS: Final = Message(
    code="base-model-ambiguous",
    condition="ambiguous",
    lines=(SHORT_NAME_LINE, LOCAL_OTHER_LINE),
    summary="A confirmed Model Provenance Kit match cannot be compared with "
    "the declared base models: the kit names its reference model by a short "
    "name of its database (gpt2) whose namespace, in the family id, does not "
    "spell the declared base model's owner; or a compare names the other "
    "model by a local path, which the SBOM never holds.",
    did="For a short name, recorded the match as an other relationship, "
    "comment shares-weights-with, to the reference model, neither as "
    "corroboration nor as a conflict. For a local path, recorded no "
    "relationship; the finding stays in the kit's annotation. The exit "
    "status does not change.",
    effect="weaker",
    actor="user",
    advice="Tell the user the kit's match could not be tied to a declared "
    "base model, as the line says. They can run the kit's compare against "
    "the declared base model's Hub id, which names it exactly, and generate "
    f"again. Do not run the kit for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: Config fields the weights contradict.
CONFIG_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model %(name)s states config values its weights "
    "contradict: %(inconsistencies)s; recorded in an annotation",
)
MODEL_CONFIG_CONFLICT: Final = Message(
    code="model-config-conflict",
    condition="conflict",
    lines=(CONFIG_LINE,),
    summary="A Model Provenance Kit report lists config_inconsistent entries: "
    "fields of the model's config.json (num_hidden_layers, vocab_size) whose "
    "declared value the weights contradict.",
    did="Kept the declared values as the model states them and recorded each "
    "contradiction, declared and observed, in the kit's annotation on the "
    "model package. The exit status does not change.",
    effect="weaker",
    actor="user",
    advice="Tell the user the model's config does not describe its weights, as "
    "the line says: an edited config, or weights replaced after the config was "
    "written. They check where the model came from. Do not edit the config "
    f"for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: The candidates of a report the weights do not confirm.
UNCONFIRMED_SUMMARY: Final = Summary(
    template="FILE=%(file)s: %(number)s candidate(s) not confirmed by the "
    "weights for model %(name)s; no relationship recorded",
    meaning="How many of a Model Provenance Kit report's candidates for a model "
    "(a scan lists its nearest reference models, matched or not) are not a "
    "Confirmed Match with weights_agree: none of them becomes a relationship.",
    topic=TOPIC,
)

ENTRIES: Final = (
    PROVENANCE_REPORT_MALFORMED,
    PROVENANCE_REPORT_NO_EFFECT,
    BASE_MODEL_CONFLICT,
    BASE_MODEL_AMBIGUOUS,
    MODEL_CONFIG_CONFLICT,
)
SUMMARIES: Final = (UNCONFIRMED_SUMMARY,)

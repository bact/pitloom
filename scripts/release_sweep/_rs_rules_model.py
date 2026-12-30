# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of what an SBOM says of models and datasets, and of merges.

See also: ``_rs_rules.py``, ``_rs_rules_content.py``.
"""

from __future__ import annotations

from _rs_rule import Rule

__all__ = ["MODELS"]

MODEL = "AI models and datasets"
MERGE = "Merge and loom"

MODELS: tuple[Rule, ...] = (
    Rule(
        MODEL,
        "`config.json` and tokenizer files give the type and "
        "hyperparameters a model file lacks, and are files of the model",
        (759, 809),
        "Those files are files the model `contains`",
        (
            "message INFO [[]field-not-recordable] added",
            "element File added",
            "relationship AIPackage contains File added",
            "relationship AIPackage hasMetadata File added",
            "property AIPackage ai_hyperparameter[[][*]] added",
            "property AIPackage ai_typeOfModel added",
            "metadata AIPackage * added",
            "metadata AIPackage value_type.* added",
            "provenance AIPackage property.* added",
        ),
        runs=(
            "cli-enrich-merge/*",
            "cli-generate-model-folder/*",
            "cli-model-folder-enriched/*",
            "cli-model-registry/*",
        ),
    ),
    Rule(
        MODEL,
        "`ai_typeOfModel` only when observed; of an ONNX graph of one linear, SVM "
        "or tree model it is new (`linear model`)",
        (726,),
        "is written only when observed",
        (
            "property AIPackage ai_typeOfModel added",
            "property AIPackage ai_typeOfModel gone",
            "provenance AIPackage type_of_model gone",
            "provenance AIPackage type_of_model added",
        ),
        lost="the type `numpy array` of a NumPy file and `neural network` of an "
        "ONNX graph (neither was read from the file)",
        lost_in=("property * gone",),
        instead="the entry went with the value; of a Hub model, only from the comment",
        runs=("model-numpy-*", "model-onnx-*", "r-hub-*"),
    ),
    Rule(
        MODEL,
        "A model's comment states its format and format version",
        (766,),
        "A model's `comment` states its format",
        (
            "property AIPackage comment *",
            "provenance AIPackage model_format added",
            "provenance AIPackage format_version added",
        ),
    ),
    Rule(
        MODEL,
        "JSON keys `input`, `output` in `ai_informationAboutApplication`",
        (717,),
        "`ai_informationAboutApplication` JSON keys are `input`",
        ("property AIPackage ai_informationAboutApplication changed",),
        instead="the same values under the new keys",
    ),
    Rule(
        MODEL,
        "No `framework` entry, nor one for a framework version",
        (717,),
        "no model `framework`",
        (
            "provenance AIPackage framework gone",
            "provenance AIPackage framework_version gone",
        ),
        lost="where a model's framework (22 runs) and its framework version (6) "
        "were read; the version itself was in no SBOM of 0.25.2 here either",
    ),
    Rule(
        MODEL,
        "CRFsuite and fastText names: `attribute_count`, `feature_count`, `loss_name`",
        (879,),
        "CRFsuite `attribute_count`",
        (
            "provenance AIPackage property.* added",
            "provenance AIPackage property.* gone",
        ),
        instead="the entries under the new names",
    ),
    Rule(
        MODEL,
        "A dataset's creator is its `originatedBy`, not a `publishedBy` relationship",
        (954,),
        "A dataset's creator is its `originatedBy`",
        (
            "property DatasetPackage originatedBy added",
            "provenance DatasetPackage originated_by added",
            "provenance DatasetPackage creator gone",
            "relationship DatasetPackage publishedBy Agent gone",
        ),
        instead="the same agent, with its entry `originated_by`",
        runs=("cli-loom-script/*", "r-hub-*"),
    ),
    Rule(
        MODEL,
        "Hugging Face Hub provenance is written as claims, a source for "
        "each file; an entry for each `hf.*` value",
        (715, 945),
        "Hugging Face Hub and PyPI URL provenance is written as claims",
        (
            "provenance AIPackage extra_*",
            "provenance AIPackage *_model_relation *",
            "provenance DatasetPackage [cdnv]*",
            "provenance AIPackage architecture *",
            "provenance AIPackage author *",
            "provenance AIPackage base_model *",
            "provenance AIPackage dataset *",
            "provenance AIPackage description *",
            "provenance AIPackage doi *",
            "provenance AIPackage domain *",
            "provenance AIPackage hyperparameter.[*] *",
            "provenance AIPackage release_time *",
            "provenance AIPackage supplier *",
            "provenance AIPackage version *",
        ),
        instead="one entry for each list (`extra_list.<name>`) and for each value "
        "of `extra_data` (`extra_data.hf.model_id`), not one for all; that of "
        "`hf.url` is once in the run record",
        runs=("r-hub-*", "cli-enrich-merge/*", "cli-model-folder-enriched/*"),
    ),
    Rule(
        MODEL,
        "Model readers write claims with a location in the file",
        (717,),
        "AI model readers write provenance as claims",
        (
            "provenance AIPackage name *",
            "provenance AIPackage parameter_count *",
            "provenance AIPackage property.* changed",
            "provenance AIPackage type_of_model changed",
        ),
    ),
    Rule(
        MODEL,
        "A model file not read in full records why",
        (705, 728),
        "its reader not run or its read failed records why as a source outcome",
        ("outcome AIPackage added",),
    ),
    Rule(
        MODEL,
        "A local card's base model gets a `descendantOf`; its relation is read",
        (758, 762),
        "gets its own `descendantOf`",
        (
            "element AIPackage added",
            "enrichment AIPackage * added",
            "relationship AIPackage descendantOf AIPackage added",
        ),
    ),
    Rule(
        MODEL,
        "A base-model edge's comment is `derivation: <word>`; "
        "`hf.base_model` is the card's list",
        (776,),
        "A base-model edge's comment is `derivation: <word>`",
        (
            "property AIPackage descendantOf AIPackage comment changed",
            "metadata AIPackage metadata.hf.base_model changed",
            "conflict AIPackage base_model_relation added",
            "statement AIPackage conflict added",
        ),
        instead="the same values in the new form",
        runs=("r-hub*",),
    ),
    Rule(
        MODEL,
        "A dataset's role is a comment of its relationship",
        (762, 767),
        "with a comment `dataset role: <role>[, ...]`",
        (
            "property AIPackage trainedOn DatasetPackage comment added",
            "provenance DatasetPackage relationship_type added",
        ),
    ),
    Rule(
        MODEL,
        "Preserved model metadata is `artifact-metadata/1`",
        (862,),
        "Preserved model metadata is `artifact-metadata/1`",
        ("statement AIPackage artifact-metadata changed",),
    ),
    Rule(
        MODEL,
        "The ids of a model file's own SBOM take in its SHA-256",
        (915,),
        "The ids of a model file's own SBOM",
        (
            "ids AIPackage changed",
            "ids Agent changed",
            "ids DatasetPackage changed",
            "ids Sbom changed",
            "ids SoftwareAgent changed",
            "ids SpdxDocument changed",
            "ids Tool changed",
            "property SpdxDocument import changed",
        ),
        instead="the document an enrichment names has its new id",
        runs=(
            "model-*",
            "cli-model-*",
            "cli-generate-model-folder/*",
            "cli-enrich-merge/*",
            "r-git-model-file/*",
        ),
    ),
    Rule(
        MERGE,
        "The record of an enrichment run is a map of claims",
        (840,),
        "The record of what an enrichment run added holds a `field` map",
        ("statement AIPackage enrichment changed",),
    ),
    Rule(
        MERGE,
        "The key `fragments` of a merge's unification record is `fragment`",
        (703,),
        "In a merge's unification record the key `fragments` is now `fragment`",
        (
            "statement * unification changed",
            "statement-key * unification.fragment*",
        ),
    ),
    Rule(
        MERGE,
        "`loom merge` keeps two `other` relationships that say nothing, and "
        "says so (`[relationship-conflict]`)",
        (912,),
        "`loom merge` keeps two `other` relationships",
        (
            "message INFO [[]relationship-conflict] added",
            "relationship Package other Package changed",
        ),
        runs=("cli-merge-conflict/*",),
    ),
    Rule(
        MERGE,
        "A merge keeps apart two relationships of one id that are of other types "
        "(or, of some types, ends)",
        (936,),
        "or two relationship types; they became one",
        (
            "message WARNING [[]fragment-id-conflict] gone",
            "relationship AIPackage trainedOn File gone",
        ),
        instead="the dataset `contains` that file: 0.25.2 folded the two "
        "relationships into one `trainedOn`",
        runs=("cli-merge-old-*",),
    ),
    Rule(
        MERGE,
        "A merge records each field two files state differently",
        (873,),
        "A merge records each field two files state differently",
        (
            "conflict * added",
            "statement * conflict added",
        ),
        runs=("cli-merge-*",),
    ),
    Rule(
        MERGE,
        "A merge unifies a file also by a digest it got in the same merge",
        (876,),
        "`loom merge` unifies a file with an earlier copy also by a digest",
        (
            "element DatasetPackage gone",
            "relationship AIPackage trainedOn DatasetPackage gone",
            "statement DatasetPackage unification added",
            "statement-key DatasetPackage unification.*",
        ),
        instead="the two datasets are one",
        runs=("cli-merge-*",),
    ),
    Rule(
        MERGE,
        "Each hash the `loom` SDK measures has a `verified_using` entry",
        (683, 891),
        "Each hash the `loom` SDK measures has a `verified_using` entry",
        ("provenance * verified_using added",),
        runs=("cli-loom-*", "loom-*"),
    ),
    Rule(
        MERGE,
        "Each size the `loom` SDK measures of a dataset has a `byte_size` entry",
        (891,),
        "each dataset size a `byte_size` one",
        ("provenance DatasetPackage byte_size added",),
        runs=("cli-loom-*", "loom-*"),
    ),
)

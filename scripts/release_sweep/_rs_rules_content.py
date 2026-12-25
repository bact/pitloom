# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of what an SBOM says: projects, licences, models and merges.

See also: ``_rs_rules.py``, ``_rs_rules_surface.py``.
"""

from __future__ import annotations

from _rs_rule import Rule

__all__ = ["CONTENT"]

PROJECT = "Projects and dependencies"
LICENCE = "Licences"
MODEL = "AI models and datasets"
MERGE = "Merge and loom"

CONTENT: tuple[Rule, ...] = (
    # --- projects and dependencies ------------------------------------------
    Rule(
        PROJECT,
        "No entry for the readme, keywords and Python requirement",
        (707,),
        "readme, keywords and Python requirement get no entry",
        ("provenance Package readme gone", "provenance Package keywords gone")
        + ("provenance Package requires_python gone",),
        "where the readme, keywords and Python requirement were read (no SPDX "
        "property holds these values, so only the entry is gone)",
    ),
    Rule(
        PROJECT,
        "Project metadata is written as claims, one per URL label; stand-in values "
        "under `stand_in`",
        (707, 717),
        "Project-metadata provenance is written as claims",
        ("provenance Package name *", "provenance Package description *")
        + ("provenance Package author *", "provenance Package project_url*")
        + ("stand-in Package *",),
        instead="one entry for each URL label (`project_url.<label>`); the root of "
        "`loom env` has stand-ins in place of claims",
    ),
    Rule(
        PROJECT,
        "No `software_packageVersion` where none was found (was `unknown`)",
        (707, 721),
        "no version where none was found",
        ("property Package software_packageVersion gone",),
        instead="`unknown` was a placeholder",
    ),
    Rule(
        PROJECT,
        "Dependency provenance is written as claims; no `declared_constraint`; a "
        "skipped lock entry is a `partial` outcome; no `package` note",
        (721,),
        "Dependency provenance is written as claims",
        ("provenance Package version *", "provenance Package dependency *")
        + ("provenance Package package gone", "provenance Package primary_purpose *")
        + ("provenance Package declared_constraint gone",)
        + ("outcome Package added", "statement Package fields gone"),
        "the requirement as the project writes it (`>=2.0`) for each dependency: "
        "only the `declared_constraint` entry held it",
    ),
    Rule(
        PROJECT,
        "The authors note `Fetched from AUTHORS` only where it was fetched",
        (739,),
        'no longer says "Fetched from AUTHORS" unless fetched',
        ("provenance Package attribution_text gone",),
        instead="nothing was fetched, so the note was false",
    ),
    Rule(
        PROJECT,
        "No Merkle root for a project with a Git LFS pointer among its files",
        (823,),
        "writes no Merkle root for a project with a Git LFS pointer",
        ("property Package verifiedUsing[[]sha256] gone",),
        "the Merkle root of a project that holds a Git LFS pointer",
    ),
    Rule(
        PROJECT,
        "A `verified_using` claim for a package's SHA-256",
        (823,),
        "A package's SHA-256 has a `verified_using` claim",
        ("provenance Package verified_using added",),
    ),
    Rule(
        PROJECT,
        "A package locked at several versions has a `conflict/2` record",
        (731, 878),
        "a package locked at several versions gets one of `locked_dependency`",
        (
            "conflict Package locked_dependency added",
            "statement Package conflict added",
        ),
    ),
    Rule(
        PROJECT,
        "A library with an ABI version is a package, an `.abi3.so` module is not",
        (909,),
        "A bundled library with an ABI version",
        ("element Package *", "relationship Package contains File *")
        + ("relationship Package dependsOn Package added",),
        instead="the module is a file of the project, as before",
    ),
    Rule(
        PROJECT,
        "A bundled library told by its suffix alone is `contains`",
        (817,),
        "A bundled library told by its suffix alone",
        ("relationship Package contains Package added",)
        + ("relationship Package dependsOn Package gone",),
        instead="the edge is `contains`",
    ),
    # --- licences ------------------------------------------------------------
    Rule(
        LICENCE,
        "Each dependency gets a concluded licence",
        (846, 864),
        "Each dependency gets a concluded licence by the same rules",
        ("relationship Package hasConcludedLicense LicenseExpression added",)
        + ("provenance Package license_concluded added",)
        + ("provenance Package license_concluded changed",)
        + ("provenance LicenseExpression license changed",)
        + ("provenance Package hasDeclaredLicense LicenseExpression license *",)
        + ("statement Package hasDeclaredLicense LicenseExpression fields gone",),
        instead="a dependency's licence that a classifier names is not detected from "
        "its licence file, so has no detection entry",
    ),
    Rule(
        LICENCE,
        "None concluded where the project's statements disagree: all are declared",
        (846,),
        "unless they disagree: then all are declared, with a conflict",
        ("relationship Package hasConcludedLicense LicenseExpression gone",)
        + ("provenance Package license_concluded gone",)
        + ("provenance Package license added",),
        "the licence concluded from the licence file of a project whose metadata "
        "states another (it is declared now)",
    ),
    Rule(
        LICENCE,
        "A stated family (`BSD License`) is no conflict with a licence of it",
        (819, 858),
        "A stated family (`BSD License`) is no conflict",
        ("conflict Package license gone", "statement Package conflict gone"),
        instead="the two statements agree, or one names no licence",
    ),
    Rule(
        LICENCE,
        "Which texts a dependency declares: `Expat license` or `Public domain` "
        "beside a licence is passed over; classifiers are each declared",
        (864, 867),
        "`Expat license` or `Public domain` beside a licence is passed over",
        ("element LicenseExpression *", "element SimpleLicensingText *")
        + ("relationship Package hasDeclaredLicense LicenseExpression *",),
        "the words `Expat license`, `PSFL`, `Public domain` as licence texts of a "
        "dependency (an `INFO:` line says each)",
    ),
    Rule(
        LICENCE,
        "`software_copyrightText` is read from `LICENSE-MIT` and the like too "
        "(was `NOASSERTION`), with a `copyright_text` entry",
        (910,),
        "",
        ("property Package software_copyrightText changed",)
        + ("provenance Package copyright_text added",)
        + ("property SpdxDocument profileConformance changed",),
        instead="`NOASSERTION` gives way to the text",
    ),
    # --- AI models and datasets ----------------------------------------------
    Rule(
        MODEL,
        "`config.json` and tokenizer files give the type and hyperparameters a "
        "model file lacks, and are files of the model",
        (759, 809),
        "Those files are files the model `contains`",
        ("element File added", "relationship AIPackage contains File added")
        + ("relationship AIPackage hasMetadata File added",)
        + ("property AIPackage ai_hyperparameter[[][*]] added",)
        + ("property AIPackage ai_typeOfModel added",)
        + ("metadata AIPackage metadata.* added",)
        + ("metadata AIPackage value_type.* added",)
        + ("provenance AIPackage property.* added",),
    ),
    Rule(
        MODEL,
        "`ai_typeOfModel` only when observed",
        (726,),
        "is written only when observed",
        ("property AIPackage ai_typeOfModel gone",)
        + ("provenance AIPackage type_of_model gone",)
        + ("provenance AIPackage type_of_model added",),
        "the type `numpy array` of a NumPy file and `neural network` of an ONNX "
        "graph (neither was read from the file)",
    ),
    Rule(
        MODEL,
        "A model's comment states its format and format version",
        (766,),
        "A model's `comment` states its format",
        ("property AIPackage comment *", "provenance AIPackage model_format added")
        + ("provenance AIPackage format_version added",),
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
        "No `framework` entry; a framework version has none either",
        (717,),
        "no model `framework`",
        ("provenance AIPackage framework gone",)
        + ("provenance AIPackage framework_version gone",),
        "where a model's framework version (Keras `2.15.0`) was read; the version "
        "stays in the preserved metadata",
    ),
    Rule(
        MODEL,
        "CRFsuite and fastText names: `attribute_count`, `feature_count`",
        (879,),
        "CRFsuite `attribute_count`",
        ("provenance AIPackage property.* gone",),
        instead="the entries under the new names",
    ),
    Rule(
        MODEL,
        "Hugging Face Hub provenance is written as claims, a source for each file; "
        "an entry for each `hf.*` value",
        (715,),
        "Hugging Face Hub and PyPI URL provenance is written as claims",
        ("provenance AIPackage extra_*", "provenance AIPackage *_model_relation *")
        + ("provenance DatasetPackage [cdnv]*", "outcome DatasetPackage added")
        + tuple(
            f"provenance AIPackage {name} *"
            for name in (
                "architecture",
                "author",
                "base_model",
                "dataset",
                "description",
                "doi",
                "domain",
                "hyperparameter.[*]",
                "release_time",
                "supplier",
                "version",
            )
        ),
        instead="one entry for each list (`extra_list.<name>`), not one for all",
    ),
    Rule(
        MODEL,
        "Model readers write claims with a location in the file",
        (717,),
        "AI model readers write provenance as claims",
        ("provenance AIPackage name *", "provenance AIPackage parameter_count *")
        + ("provenance AIPackage property.* changed",)
        + ("provenance AIPackage type_of_model changed",),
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
        ("element AIPackage added", "enrichment AIPackage *")
        + ("relationship AIPackage descendantOf AIPackage added",),
    ),
    Rule(
        MODEL,
        "A base-model edge's comment is `derivation: <word>`; `hf.base_model` is "
        "the card's list",
        (776,),
        "A base-model edge's comment is `derivation: <word>`",
        ("property AIPackage descendantOf AIPackage comment changed",)
        + ("metadata AIPackage metadata.* changed",)
        + ("conflict AIPackage base_model_relation added",),
        instead="the same values in the new form",
    ),
    Rule(
        MODEL,
        "A dataset's role is a comment of its relationship",
        (762, 767),
        "with a comment `dataset role: <role>[, ...]`",
        ("property AIPackage trainedOn DatasetPackage comment added",)
        + ("provenance DatasetPackage relationship_type added",),
    ),
    Rule(
        MODEL,
        "Preserved model metadata is `artifact-metadata/3`",
        (862,),
        "Preserved model metadata is `artifact-metadata/3`",
        ("statement AIPackage artifact-metadata changed",),
    ),
    # --- merge and loom ------------------------------------------------------
    Rule(
        MERGE,
        "The record of an enrichment run is `enrichment/2`",
        (840,),
        "is `enrichment/2`",
        ("statement AIPackage enrichment changed",),
    ),
    Rule(
        MERGE,
        "A merge's unification record is `unification/2`",
        (703,),
        "A merge's unification record is `unification/2`",
        ("statement * unification changed", "statement-key * unification.fragment*"),
    ),
    Rule(
        MERGE,
        "A merge records each field two files state differently",
        (873,),
        "A merge records each field two files state differently",
        ("conflict *", "statement AIPackage*conflict added"),
    ),
    Rule(
        MERGE,
        "A merge unifies a file also by a digest it got in the same merge",
        (876,),
        "`loom merge` unifies a file with an earlier copy also by a digest",
        ("element DatasetPackage gone",)
        + ("relationship AIPackage trainedOn DatasetPackage gone",)
        + ("statement DatasetPackage unification added",)
        + ("statement-key DatasetPackage unification.*",),
        instead="the two datasets are one",
    ),
    Rule(
        MERGE,
        "Each hash the `loom` SDK measures has a `verified_using` entry, a stated "
        "size a `byte_size` one",
        (683, 891),
        "Each hash the `loom` SDK measures has a `verified_using` entry",
        ("provenance * verified_using added", "provenance DatasetPackage byte_size *"),
    ),
)

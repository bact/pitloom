# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of what an SBOM says: projects and licences.

See also: ``_rs_rules.py``, ``_rs_rules_model.py``, ``_rs_rules_surface.py``.
"""

from __future__ import annotations

from _rs_rule import Rule

__all__ = ["CONTENT"]

PROJECT = "Projects and dependencies"
LICENCE = "Licences"

#: The runs with a licence file or value that names no licence.
OUTCOME_RUNS = (
    "cli-licence-*",
    "p-env/*",
    "p-locks-pylock-abi3audit-*",
    "p-locks-pylock-pdfly-*",
    "p-sdist-setuptools-flake8-*",
    "p-sdist-setuptools-sniffio-*",
)

CONTENT: tuple[Rule, ...] = (
    Rule(
        LICENCE,
        "A licence file that gave no licence, and a stated value passed over, "
        "leave a source outcome (in the runs of pdfly, a skipped lock entry too, "
        "#721)",
        (932,),
        "a stated value passed over leave a source outcome",
        ("outcome Package added",),
        runs=OUTCOME_RUNS,
    ),
    Rule(
        PROJECT,
        "A local project's own code runs only with `--allow-build`: "
        "`[config-unsafe/project-code]` names the build code left out, "
        "`[dynamic-field-needs-build]` a version from it; a plugin's metadata hook "
        "is left out with no line. File listing no longer fails by it: in 6 "
        "runs (projects without their package folder) no line now says that the "
        "SBOM has no file; in 4 it fails for another reason",
        (1006,),
        "runs only with `--allow-build`; a `WARNING:` names what is",
        (
            "message WARNING [[]config-unsafe/project-code] added",
            "message WARNING [[]file-discovery-unusable] gone",
            "message WARNING [[]file-discovery-unusable] reworded",
            "message untagged the project's code runs gone",
        ),
        runs=(
            "cli-project-code-*",
            "p-extras-hatchling-service-identity-*",
            "p-extras-setuptools-dulwich-*",
            "p-extras-setuptools-resolvelib-*",
            "p-locks-pylock-pipenv-*",
            "p-locks-pylock-pylock-attestations-*",
        ),
    ),
    Rule(
        PROJECT,
        "A version that only a build gives is said: `[dynamic-field-needs-build]`",
        (971,),
        "A dynamic version only a build gives",
        ("message WARNING [[]dynamic-field-needs-build] added",),
        runs=("p-*", "cli-project-code-attr/*"),
    ),
    Rule(
        PROJECT,
        "No entry for the readme, keywords and Python requirement",
        (707,),
        "readme, keywords and Python requirement get no entry",
        (
            "provenance Package readme gone",
            "provenance Package keywords gone",
            "provenance Package requires_python gone",
        ),
        lost="where the readme, keywords and Python requirement were read (no "
        "SPDX property holds these values, so only the entry is gone)",
    ),
    Rule(
        PROJECT,
        "Project metadata is written as claims, one per URL label "
        "used (`Homepage`, `Source`); stand-in values under `stand_in`",
        (707, 717),
        "Project-metadata provenance is written as claims",
        (
            "provenance Package name *",
            "provenance Package description *",
            "provenance Package author *",
            "provenance Package project_url*",
            "stand-in Package *",
        ),
        lost="where the project's URLs of other labels were read (10 of these runs "
        "have no URL entry left; no SPDX property holds these URLs)",
        lost_in=("provenance Package project_url gone",),
        instead="the root of `loom env` has stand-ins in place of claims",
    ),
    Rule(
        PROJECT,
        "No `software_packageVersion` where none was found (was `unknown`)",
        (707, 721),
        "no version where none was found",
        ("property Package software_packageVersion gone",),
        instead="`unknown` was a placeholder",
        was=("unknown",),
    ),
    Rule(
        PROJECT,
        "The version `0.0.0` of the root of `loom env` is marked a stand-in",
        (707, 717),
        "Project-metadata provenance is written as claims",
        ("provenance Package version gone",),
        instead="its entry is `stand-in-root`, under `stand_in`",
        runs=("p-env/*",),
    ),
    Rule(
        PROJECT,
        "Dependency provenance is written as claims; no "
        "`declared_constraint`; a skipped lock entry is a `partial` "
        "outcome; no `package` note",
        (721,),
        "Dependency provenance is written as claims",
        (
            "provenance Package version added",
            "provenance Package version changed",
            "provenance Package dependency *",
            "provenance Package package gone",
            "provenance Package primary_purpose *",
            "provenance Package declared_constraint gone",
            "outcome Package added",
            "statement Package fields gone",
            "property Package comment gone",
        ),
        lost="the requirement of each dependency (`>=2.0`, its marker): only "
        "the `declared_constraint` entry held it (the names of extras "
        "stay, in the relationship's comment)",
        lost_in=(
            "provenance Package declared_constraint gone",
            "comment-line Package declared_constraint gone",
        ),
        instead="the other notes gone are that a package was `pipdeptree (deployed "
        "environment)`'s (`version` says it) or was bundled (the entries of a "
        "bundled library's `name` and `primary_purpose` do)",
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
        lost="the Merkle root of a project that holds a Git LFS pointer",
        runs=("project-lfs-pointer/*",),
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
        "A package locked at several versions, or whose installed version is "
        "outside its range, has a `conflict/1` record",
        (731, 878, 960, 975),
        "a package locked at several versions gets one of `locked_dependency`",
        (
            "conflict Package locked_dependency added",
            "statement Package conflict added",
        ),
        runs=("p-*",),
    ),
    Rule(
        PROJECT,
        "A library with an ABI version is a package, an `.abi3.so` module is not",
        (909,),
        "A bundled library with an ABI version",
        (
            "element Package *",
            "relationship Package contains File *",
            "relationship Package dependsOn Package added",
        ),
        instead="the module is a file of the project, as before",
        runs=("cli-libraries/*",),
    ),
    Rule(
        PROJECT,
        "A bundled library told by its suffix alone is `contains`",
        (817,),
        "A bundled library told by its suffix alone",
        (
            "relationship Package contains Package added",
            "relationship Package dependsOn Package gone",
        ),
        instead="the edge is `contains`",
        runs=("cli-libraries/*",),
    ),
    Rule(
        PROJECT,
        "A dependency stated twice is one relationship",
        (777, 806),
        "A relationship stated twice",
        ("relationship Package dependsOn Package changed",),
        instead="the two said the same",
        runs=("p-env/*",),
        was=("* ; *",),
    ),
    Rule(
        PROJECT,
        "An optional dependency's relationship, and one of `loom env`, is a "
        "`LifecycleScopedRelationship`",
        (936,),
        "are always `LifecycleScopedRelationship`",
        (
            "relationship Package hasOptionalDependency Package changed",
            "relationship Package dependsOn Package changed",
        ),
        instead="the relationship is the same, of the more precise class",
    ),
    Rule(
        LICENCE,
        "A `loom enrich` fragment declares the licence the card adds",
        (958,),
        "A `loom enrich` fragment declares the licences the card adds",
        (
            "element LicenseExpression added",
            "relationship AIPackage hasDeclaredLicense LicenseExpression added",
            "property SpdxDocument profileConformance changed",
        ),
        instead="`simpleLicensing` is added",
        runs=("cli-enrich-merge/*",),
    ),
    Rule(
        LICENCE,
        "Each dependency, and each project whose licence file agrees, gets "
        "a concluded licence",
        (846, 864),
        "Each dependency gets a concluded licence by the same rules",
        ("relationship Package hasConcludedLicense LicenseExpression added",),
    ),
    Rule(
        LICENCE,
        "A licence claim does not say by which rule a licence file was read, nor "
        "the value as written if only its case or order changed",
        (918,),
        "no longer says by which rule a licence file was read",
        (
            "provenance LicenseExpression license gone",
            "provenance Package license_concluded gone",
        ),
        lost="by which rule a licence file was read (`single-text`, "
        "`text-variant`, `stated-in-file`: 95 runs); a licence "
        "expression as written, where only case or order changed (`cc-by-4.0`, "
        "`MPL-2.0 AND MIT`: 33 runs; the claim has `change: form`); the text "
        "in a dependency's `License` field, and in its claim the file that has "
        "it (pip-api, pyshacl, fickling, html5rdf: 2 runs). Of the other runs "
        "counted here the same entries moved to the package",
    ),
    Rule(
        LICENCE,
        "The licences of a project or dependency are claims in one field, "
        "`license`, on the package (the concluded one names its rule); none on the "
        "licence element, no `license_concluded`",
        (846, 864, 918),
        "are claims in one provenance field, `license`, on the package",
        (
            "provenance Package license added",
            "provenance Package license changed",
            "provenance * hasDeclaredLicense LicenseExpression license gone",
            "provenance SimpleLicensingText license gone",
            "statement * hasDeclaredLicense LicenseExpression fields gone",
            "statement LicenseExpression fields gone",
            "statement SimpleLicensingText fields gone",
        ),
        instead="the claims on the package (of a model or dataset, on it) name the "
        "other sources, a file that agrees too; the file `license.file` names is "
        "told by that key of `pyproject.toml`",
    ),
    Rule(
        LICENCE,
        "The licence of a model, a dataset or a source file is a claim on it, at "
        "each level of detail; a copyright text has one for each licence file",
        (923,),
        "The licence of a model, a dataset or a source file is a claim on it",
        (
            "provenance AIPackage license *",
            "provenance DatasetPackage license *",
            "provenance File license added",
            "provenance Package copyright_text *",
        ),
        instead="the source is the card's file in its repository, not `Hugging Face "
        "Hub`, and names the sdist a licence file is in",
    ),
    Rule(
        LICENCE,
        "None concluded where the project's statements disagree: all are declared",
        (846,),
        "unless they disagree: then all are declared, with a conflict",
        ("relationship Package hasConcludedLicense LicenseExpression gone",),
        lost="the licence concluded from the licence file of a project whose "
        "metadata states another (it is declared now)",
        runs=(
            "cli-licence-conflict/*",
            "cli-licence-family/*",
        ),
    ),
    Rule(
        LICENCE,
        "A stated family (`BSD License`), or words that name no licence, "
        "is no conflict with a licence",
        (819, 858, 864),
        "A stated family (`BSD License`) is no conflict",
        (
            "conflict Package license gone",
            "statement Package conflict gone",
        ),
        instead="the two statements agree, or one names no licence",
    ),
    Rule(
        LICENCE,
        "Which licences and texts a package declares: `Expat license` or "
        "`Public domain` beside a licence is passed over; classifiers are "
        "each declared; more licence files are read",
        (864, 867, 910),
        "`Expat license` or `Public domain` beside a licence is passed over",
        (
            "element LicenseExpression *",
            "element SimpleLicensingText *",
            "relationship Package hasDeclaredLicense LicenseExpression *",
        ),
        lost="the words `Expat license`, `PSFL`, `Public domain` of a "
        "dependency (an `INFO:` line says each), and `BSD` of nodeenv and "
        "semantic-version, whose `BSD License` is declared; two classifiers "
        "joined, `ISC AND MIT`, each declared now; the text in the `License` "
        "field of numpydoc, which is read as BSD-2-Clause; the `-or-later` "
        "of fickling's declared licence (its concluded one has it)",
        lost_in=(
            "element *",
            "relationship Package hasDeclaredLicense LicenseExpression gone",
        ),
        runs=(
            "cli-licence-*",
            "p-env/*",
            "p-extras-setuptools-dinglehopper-*",
            "p-locks-poetry-cleo-*",
            "p-locks-pylock-abi3audit-*",
            "p-locks-pylock-flask-*",
            "p-locks-pylock-pdfly-*",
            "p-locks-pylock-snowflake-*",
            "p-locks-requirements-home-assistant-*",
            "p-locks-uv-fastapi-cli-*",
            "p-locks-uv-flask-*",
            "p-sdist-hatchling-black-*",
            "p-sdist-pdm-typer-*",
            "p-sdist-setuptools-flake8-*",
            "p-sdist-setuptools-numpydoc-*",
            "p-sdist-setuptools-sniffio-*",
            "p-sdist-uv_build-rendercv-*",
        ),
    ),
    Rule(
        LICENCE,
        "Licence files of several licences are a `conflict/1` record that lists "
        "each file",
        (916,),
        "that of a licence lists every source, its files' too",
        (
            "conflict Package license added",
            "statement Package conflict added",
        ),
        runs=("cli-licence-two-files/*",),
    ),
    Rule(
        LICENCE,
        "`LICENSE-MIT` and the like are read: a licence, "
        "`software_copyrightText` (was `NOASSERTION`), "
        "`[license-ambiguous/several-texts]`",
        (910, 939),
        "`LICENSE-MIT`, `COPYING.LESSER` and the like are read as licence files",
        (
            "property Package software_copyrightText changed",
            "property SpdxDocument profileConformance changed",
            "message WARNING [[]license-ambiguous/several-texts] added",
        ),
        instead="`NOASSERTION` gives way to the text",
    ),
)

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

CONTENT: tuple[Rule, ...] = (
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
        "Project metadata is written as claims, one per URL label; "
        "stand-in values under `stand_in`",
        (707, 717),
        "Project-metadata provenance is written as claims",
        (
            "provenance Package name *",
            "provenance Package description *",
            "provenance Package author *",
            "provenance Package project_url*",
            "stand-in Package *",
        ),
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
        was=("unknown",),
    ),
    Rule(
        PROJECT,
        "The root of `loom env` has no entry for a version (it has none)",
        (707, 721),
        "no version where none was found",
        ("provenance Package version gone",),
        instead="`Pitloom generator` told of the placeholder `unknown`",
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
        "A package locked at several versions has a `conflict/2` record",
        (731, 878),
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
    ),
    Rule(
        LICENCE,
        "Each dependency, and each project whose licence file agrees, gets "
        "a concluded licence",
        (846, 864),
        "Each dependency gets a concluded licence by the same rules",
        (
            "relationship Package hasConcludedLicense LicenseExpression added",
            "provenance Package license_concluded added",
            "provenance Package hasDeclaredLicense LicenseExpression license *",
            "statement Package hasDeclaredLicense LicenseExpression fields gone",
        ),
        instead="a dependency's licence that a classifier names is not detected "
        "from its licence file, so has no detection entry",
    ),
    Rule(
        LICENCE,
        "The entry of a licence concluded names the rule that concluded it "
        "(`sole-statement`, `statements-agree`), not the licence file, and "
        "a licence read from a file has no `Rule`",
        (846, 864),
        "",
        (
            "provenance LicenseExpression license changed",
            "provenance Package license_concluded changed",
            "entry LicenseExpression license:* *",
            "entry Package license:rule gone",
        ),
        lost="which file a project's concluded licence was read from, by which "
        "rule and LicenseID version, where the metadata states a licence too",
        lost_in=("* Package license_concluded changed",),
        instead="a licence read from a file is no longer said to be of the rule "
        "`single-text`; the entry of a licence read from a wheel's own metadata says "
        "`wheel`, not the file name, and that of numpydoc the metadata it is now "
        "read from",
    ),
    Rule(
        LICENCE,
        "None concluded where the project's statements disagree: all are declared",
        (846,),
        "unless they disagree: then all are declared, with a conflict",
        (
            "relationship Package hasConcludedLicense LicenseExpression gone",
            "provenance Package license_concluded gone",
        ),
        lost="the licence concluded from the licence file of a project whose "
        "metadata states another (it is declared now)",
        lost_in=("relationship *", "* license_concluded gone"),
        runs=(
            "cli-licence-conflict/*",
            "cli-licence-family/*",
        ),
    ),
    Rule(
        LICENCE,
        "A project's declared licence has an entry for each source, and "
        "says how one of two setup files was chosen (`source-order`)",
        (846, 863, 910),
        "A project declares the licence of its metadata",
        (
            "provenance Package license added",
            "entry Package license:* added",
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
            "entry SimpleLicensingText license:package changed",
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
        instead="the entry of the text `BSD` names one of the packages that state it",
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
        "Licence files of several licences are a `conflict/2` record that lists "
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
        (910,),
        "`LICENSE-MIT`, `COPYING.LESSER` and the like are read as licence files",
        (
            "property Package software_copyrightText changed",
            "provenance Package copyright_text added",
            "property SpdxDocument profileConformance changed",
            "message INFO [[]license-ambiguous/several-texts] added",
            "message WARNING [[]license-ambiguous/several-texts] added",
        ),
        instead="`NOASSERTION` gives way to the text",
    ),
)

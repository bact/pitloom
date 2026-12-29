# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of exit statuses, messages, the remote routes and the form of
provenance.

See also: ``_rs_rules.py``, ``_rs_rules_content.py``.
"""

from __future__ import annotations

from _rs_rule import Rule

__all__ = ["SURFACE"]

EXIT = "Exit status"
MESSAGE = "Messages"
FORM = "Provenance form"
REMOTE = "Remote sources"

SURFACE: tuple[Rule, ...] = (
    Rule(
        EXIT,
        '`schema = "pitloom/1"` is refused (exit 1)',
        (694,),
        '`schema = "pitloom/1"` is refused',
        (
            "exit 0 -> 1",
            "message ERROR [[]config-invalid] added",
            "sbom gone",
            "stdout PITLOOM_SBOM_OUTPUT_PATH gone",
        ),
        instead="the old value gives no SBOM; without it there is one",
        runs=("cli-config-schema-old/*",),
    ),
    Rule(
        EXIT,
        "`--content-type-method` exits 2; `--content-type-detector` is new",
        (712,),
        "`--content-type-method` exits 2",
        (
            "exit 0 -> 2",
            "exit 2 -> 0",
            "message ERROR [[]option-invalid] *",
            "message usage text *",
            "sbom *",
            "stdout PITLOOM_SBOM_OUTPUT_PATH *",
        ),
        instead="the option of the old name gives no SBOM; the new one does",
        runs=("cli-flag-detector*/*",),
    ),
    Rule(
        EXIT,
        "A Core ML, TensorFlow Lite, Flax, OpenVINO or `rust_model.ot` "
        "file gives an SBOM (was exit 1, `[model-wrong-format]`)",
        (755, 764, 765),
        "Flax, OpenVINO IR and `rust_model.ot` files are listed as models",
        (
            "exit 1 -> 0",
            "sbom added",
            "stdout PITLOOM_SBOM_OUTPUT_PATH added",
            "message ERROR [[]model-wrong-format] gone",
            "message INFO [[]no-reader] added",
        ),
        runs=("model-*",),
    ),
    Rule(
        MESSAGE,
        "`[over-cap]` takes its run-record setting as a variant",
        (694, 728),
        "takes its run-record setting as a variant",
        ("message WARNING [[]over-cap*",),
    ),
    Rule(
        MESSAGE,
        "`[lock-entry-unusable]` is `[lock-entry-unsupported]`",
        (751,),
        "`[lock-entry-unusable]` is renamed",
        ("message WARNING [[]lock-entry-un*",),
    ),
    Rule(
        MESSAGE,
        "The old config key `method` is warned of, naming `detector`",
        (712,),
        "A renamed config key",
        ("message WARNING [[]config-unknown-key] added",),
    ),
    Rule(
        MESSAGE,
        "A `WARNING:` says that the project has no name",
        (978,),
        "A project with no name gets a `WARNING:`",
        ("message WARNING [[]project-name-missing] added",),
    ),
    Rule(
        MESSAGE,
        "`loom fragment list` prints `DESCRIBES=` for `ROLE=`",
        (712,),
        "`describes` (`DESCRIBES=`)",
        ("stdout PATH *",),
        runs=("cli-fragment-list/*",),
    ),
    Rule(
        MESSAGE,
        "A PyPI URL that is too long or holds an invisible character has "
        "its own `[pypi-url-invalid]` line",
        (715,),
        "over 2,048 characters or holding an invisible character is refused",
        (
            "message ERROR [[]pypi-url-invalid] *",
            "message ERROR [[]release-not-found]*",
        ),
    ),
    Rule(
        MESSAGE,
        "A Python requirement that differs from the installed one is no "
        "conflict and no warning",
        (707,),
        "a differing Python requirement is no longer a conflict or warning",
        (
            "message WARNING [[]metadata-conflict] gone",
            "conflict Package requires_python gone",
        ),
        lost="that the declared and the installed Python requirement differ, "
        "and both values",
        lost_in=("conflict *",),
        runs=("p-projects-installed-metadata-conflict/*",),
    ),
    Rule(
        MESSAGE,
        "A licence file read has an `INFO:` line with what it gave",
        (910,),
        "Each licence file read has an `INFO:` line",
        ("message INFO ~ licence file *",),
    ),
    Rule(
        MESSAGE,
        "Metadata and a licence file that differ: `[license-conflict/license-file]`",
        (896,),
        "`[license-conflict/license-file]`, for dependencies too",
        ("message WARNING [[]license-conflict/license-file] added",),
    ),
    Rule(
        MESSAGE,
        "A stated value that names no licence gives way: "
        "`[metadata-no-effect/no-license-named]`",
        (846, 864),
        "`[metadata-no-effect/no-license-named]`",
        ("message INFO [[]metadata-no-effect/no-license-named] added",),
    ),
    Rule(
        MESSAGE,
        "Several licence classifiers: `[license-ambiguous]` reworded",
        (867,),
        "`[license-ambiguous]` reworded",
        ("message WARNING [[]license-ambiguous] reworded",),
    ),
    Rule(
        MESSAGE,
        "LicenseID's `variant not stated` line names the variant concluded",
        (899,),
        "`variant not stated` names the variant concluded",
        ("message INFO licenseid: *",),
    ),
    Rule(
        MESSAGE,
        "A merge keeps both of two annotations of one id: no `[fragment-conflict]`",
        (834,),
        "A merge keeps both of two annotations of one id",
        ("message WARNING [[]fragment-conflict] gone",),
    ),
    Rule(
        MESSAGE,
        "A validation that could not reach `spdx.org`: "
        "`[validation-network-failed]`, no longer `[sbom-invalid]`",
        (921,),
        "ends in `[validation-network-failed]`",
        (
            "message ERROR [[]sbom-invalid] gone",
            "message ERROR [[]validation-network-failed] added",
        ),
        runs=("cli-fragment-validate/*",),
    ),
    Rule(
        MESSAGE,
        "New `INFO:` lines `[model-field-conflict/base-relation-tag]` and "
        "`/-tags`: a Hub relation tag that is on no edge, or of two "
        "relations",
        (776,),
        "A Hub relation tag on no edge, or two that disagree",
        ("message INFO [[]model-field-conflict/base-relation-tag*",),
    ),
    Rule(
        MESSAGE,
        "No `[license-expression-invalid/resolved]` line for a licence that a "
        "classifier names",
        (939,),
        "No `[license-expression-invalid/resolved]` line for the licence",
        ("message INFO [[]license-expression-invalid/resolved] gone",),
    ),
    Rule(
        MESSAGE,
        "Reworded: `[option-no-effect]` of `--offline` on a local model "
        "file, `[generated-value-conflict]` (`not-measured`), the place "
        "`[credentials-unsafe/written]` names",
        (694, 758, 837, 869),
        "",
        (
            "message WARNING [[]option-no-effect] reworded",
            "message INFO [[]generated-value-conflict] reworded",
            "message WARNING [[]credentials-unsafe/written] reworded",
        ),
    ),
    Rule(
        REMOTE,
        "The SBOM of a PyPI file states no release page, no wheel tags, no "
        "count of other wheels that match and no pre-release status; no entry "
        "`sha256` or `release_status`",
        (715, 937),
        "The SBOM of a PyPI file no longer states its release page",
        (
            "provenance Package sha256*",
            "provenance Package wheel_tags gone",
            "provenance Package compatible_wheels_skipped gone",
            "provenance Package release_status gone",
            "provenance Package project_url gone",
        ),
        lost="the address of the release page on PyPI; a wheel's tags; how many "
        "other wheels matched; that the release is a pre-release",
        lost_in=("*wheel*", "* release_status gone", "* project_url gone"),
        instead="the SHA-256 of the file is a `verifiedUsing` hash, with a claim of "
        "Pitloom's and one of PyPI's; a yanked file is told in "
        "`software_sourceInfo`",
        runs=("r-pypi*",),
    ),
    Rule(
        REMOTE,
        "The SBOM of a wheel or sdist file, local or from PyPI, holds the "
        "file's SHA-256: a wheel's second hash, an sdist's only one",
        (937,),
        "holds the file's SHA-256 in `verifiedUsing`",
        (
            "property Package verifiedUsing[[]sha256] added",
            "property Package verifiedUsing[[]sha256]* changed",
        ),
        instead="the Merkle root of a wheel stays first",
        runs=("cli-*", "p-sdist-*", "p-wheel*", "r-pypi*", "sdist-*", "wheel-*"),
    ),
    Rule(
        REMOTE,
        "The SBOM of a yanked PyPI file says so, and why, in `software_sourceInfo`",
        (937,),
        "says so and why in `software_sourceInfo`",
        (
            "property Package software_sourceInfo added",
            "provenance Package source_info added",
        ),
        runs=("r-pypi*",),
    ),
    Rule(
        REMOTE,
        "A PyPI package's download location is the file fetched",
        (715,),
        "a PyPI package's download location is the file fetched",
        (
            "property Package software_downloadLocation added",
            "provenance Package download_url *",
            "provenance Package release_version *",
        ),
        instead="the release picked is the `version` claim, with `Rule: latest`",
        runs=("r-pypi*",),
    ),
    Rule(
        REMOTE,
        "An SBOM from a Git URL holds the commit read",
        (826,),
        "An SBOM from a Git URL holds the commit read",
        (
            "property * externalIdentifier[[]swhid] added",
            "provenance * swhid added",
            "property * software_downloadLocation *",
            "provenance * download_url *",
        ),
        lost="the project's own URL where it was the download location and is "
        "not labelled a home page (`Source`, `Repository`)",
        lost_in=("property Package software_downloadLocation changed",),
        runs=("r-git*",),
    ),
    Rule(
        REMOTE,
        "The run record holds a moved Git address and the revision asked for",
        (826,),
        "The run record's `asked` keeps a Git address the server moved",
        ("statement-key SpdxDocument run.asked added",),
    ),
    Rule(
        REMOTE,
        "A Hub request that is refused, fails or is cut is a source "
        "outcome of the model or dataset",
        (715,),
        "a Hub request that fails is a source outcome",
        (
            "outcome AIPackage added",
            "outcome DatasetPackage added",
        ),
        runs=("r-hub*",),
    ),
    Rule(
        FORM,
        "At the `full` detail the comment holds only what it holds at `minimal`",
        (694, 707, 715, 721),
        'at `detail = "full"` the comment line holds',
        (
            "comment-line Package author gone",
            "comment-line Package dependency gone",
            "comment-line Package description gone",
            "comment-line Package name gone",
            "comment-line Package version gone",
            "comment-line AIPackage architecture gone",
            "comment-line AIPackage base_model gone",
            "comment-line AIPackage dataset gone",
            "comment-line AIPackage domain gone",
            "comment-line AIPackage hyperparameter.[*] gone",
            "comment-line DatasetPackage * gone",
        ),
        instead="the annotation of the same element holds each entry",
    ),
    Rule(
        FORM,
        "A run record in every SBOM",
        (694, 837),
        "with a run record in every SBOM",
        (
            "statement SpdxDocument run added",
            "statement-key SpdxDocument run.*",
        ),
    ),
    Rule(
        FORM,
        "Statements are `fields/2`: claims, renamed keys; more elements have one",
        (683, 694, 707, 715, 823, 846, 891),
        "Content-fact provenance is written as claims (`fields/2`",
        (
            "statement * fields changed",
            "statement * fields added",
        ),
    ),
    Rule(
        FORM,
        "A conflict record of the project's metadata, a licence or a "
        "dependency's version is `conflict/2`",
        (725, 731, 863, 916),
        "is a `conflict/2` record",
        ("statement Package conflict changed",),
    ),
    Rule(
        FORM,
        "The id of a provenance annotation says its kind",
        (890,),
        "The id of a provenance annotation says its kind",
        ("ids Annotation *",),
    ),
    Rule(
        FORM,
        "The ids of a project with a lock or pin file change once",
        (884,),
        "The document id of a project with a lock or pin file",
        ("ids * changed",),
        runs=(
            "p-locks-*",
            "p-projects-dependency-pin-conflict/*",
            "p-projects-sampleproject-poetry/*",
        ),
    ),
    Rule(
        FORM,
        "The id of a merged document, made from its inputs, changes as they do",
        (694, 890),
        "",
        ("ids * changed",),
        runs=("cli-enrich-merge/*",),
    ),
    Rule(
        FORM,
        "The number in the id of a licence (`#License-20`) shifts where a "
        "document holds other licences than before",
        (846, 864),
        "",
        (
            "ids LicenseExpression changed",
            "ids SimpleLicensingText changed",
        ),
    ),
)

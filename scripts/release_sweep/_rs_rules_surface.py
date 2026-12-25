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

#: Entries that left the comment and stay in the annotation.
_FULL_PROJECT = ("author", "dependency", "description", "name", "version")
_FULL_MODEL = ("architecture", "base_model", "dataset", "domain", "hyperparameter.[*]")

SURFACE: tuple[Rule, ...] = (
    # --- exit status ---------------------------------------------------------
    Rule(
        EXIT,
        '`schema = "pitloom/1"` is refused (exit 1)',
        (694,),
        '`schema = "pitloom/1"` is refused',
        ("exit 0 -> 1", "message ERROR [[]config-invalid] added"),
    ),
    Rule(
        EXIT,
        "`--content-type-method` exits 2; `--content-type-detector` is new",
        (712,),
        "`--content-type-method` exits 2",
        ("exit 0 -> 2", "exit 2 -> 0", "message ERROR [[]option-invalid] *")
        + ("message usage text *", "sbom gone"),
        instead="the option of the old name gives no SBOM; the new one does",
    ),
    Rule(
        EXIT,
        "A Core ML, TensorFlow Lite, Flax, OpenVINO or `rust_model.ot` file gives "
        "an SBOM (was exit 1, `[model-wrong-format]`)",
        (755, 764, 765),
        "Flax, OpenVINO IR and `rust_model.ot` files are listed as models",
        ("exit 1 -> 0", "sbom added", "message ERROR [[]model-wrong-format] gone")
        + ("message INFO [[]no-reader] added",),
    ),
    # --- messages ------------------------------------------------------------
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
        "A PyPI URL that is too long or holds an invisible character has its own "
        "`[pypi-url-invalid]` line",
        (715,),
        "over 2,048 characters or holding an invisible character is refused",
        (
            "message ERROR [[]pypi-url-invalid] *",
            "message ERROR [[]release-not-found]*",
        ),
    ),
    Rule(
        MESSAGE,
        "A Python requirement that differs from the installed one is no conflict "
        "and no warning",
        (707,),
        "a differing Python requirement is no longer a conflict or warning",
        ("message WARNING [[]metadata-conflict] gone",)
        + ("conflict Package requires_python gone",),
        instead="no property holds a Python requirement, so none was in conflict",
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
        "A licence file that holds several licences is said, "
        "`[license-ambiguous/several-texts]`, for a second file too",
        (910,),
        "`LICENSE-MIT`, `COPYING.LESSER` and the like are read as licence files",
        ("message INFO [[]license-ambiguous/several-texts] added",),
    ),
    Rule(
        MESSAGE,
        "New `INFO:` line `[field-not-recordable]`: a model's architecture has no "
        "SPDX 3.0.1 property (written in `ai_typeOfModel`)",
        (759,),
        "",
        ("message INFO [[]field-not-recordable] added",),
    ),
    Rule(
        MESSAGE,
        "New `INFO:` lines `[model-field-conflict/base-relation-tag]` and `/-tags`: "
        "a Hub relation tag that is on no edge, or of two relations",
        (776,),
        "",
        ("message INFO [[]model-field-conflict/base-relation-tag*",),
    ),
    Rule(
        MESSAGE,
        "`[license-expression-invalid/resolved]` lines: no `FIELD=classifiers` "
        "any more; also for a classifier not read before",
        (864, 867),
        "",
        ("message INFO [[]license-expression-invalid/resolved] *",),
    ),
    Rule(
        MESSAGE,
        "Reworded: `[option-no-effect]` of `--offline` on a local model file, "
        "`[generated-value-conflict]` (`not-measured`), the place "
        "`[credentials-unsafe/written]` names",
        (694, 758, 869),
        "",
        ("message WARNING [[]option-no-effect] reworded",)
        + ("message INFO [[]generated-value-conflict] reworded",)
        + ("message WARNING [[]credentials-unsafe/written] reworded",),
    ),
    # --- remote sources ------------------------------------------------------
    Rule(
        REMOTE,
        "The SBOM of a PyPI file states no SHA-256 of the file, no wheel tags, no "
        "count of other wheels that match, no yanked or pre-release status",
        (715,),
        "",
        ("provenance Package sha256*", "provenance Package wheel_tags gone")
        + ("provenance Package compatible_wheels_skipped gone",)
        + ("provenance Package release_status gone",),
        "the SHA-256 of the wheel or sdist fetched, measured and as PyPI declares "
        "it; its tags; how many other wheels matched; that the release is yanked "
        "(with the reason) or a pre-release",
    ),
    Rule(
        REMOTE,
        "A PyPI package's download location is the file fetched",
        (715,),
        "a PyPI package's download location is the file fetched",
        ("property Package software_downloadLocation added",)
        + ("provenance Package download_url *", "provenance Package release_version *"),
        instead="the release picked is the `version` claim, with `Rule: latest`",
    ),
    Rule(
        REMOTE,
        "An SBOM from a Git URL holds the commit read",
        (826,),
        "An SBOM from a Git URL holds the commit read",
        ("property * externalIdentifier[[]swhid] added", "provenance * swhid added")
        + ("property * software_downloadLocation *",)
        + ("provenance AIPackage download_url added",),
        "the project's own URL (its repository or home page), which was the "
        "download location: nothing else in the SBOM holds it",
    ),
    Rule(
        REMOTE,
        "The run record holds a moved Git address and the revision asked for",
        (826,),
        "The run record's `asked` keeps a Git address the server moved",
        ("statement-key SpdxDocument run.asked added",),
    ),
    # --- provenance form -----------------------------------------------------
    Rule(
        FORM,
        "At the `full` detail the comment holds only what it holds at `minimal`",
        (694, 707, 715, 721),
        'at `detail = "full"` the comment line holds',
        tuple(f"comment-line Package {name} gone" for name in _FULL_PROJECT)
        + tuple(f"comment-line AIPackage {name} gone" for name in _FULL_MODEL)
        + ("comment-line DatasetPackage * gone",),
        instead="the annotation of the same element holds each entry",
    ),
    Rule(
        FORM,
        "A run record in every SBOM",
        (694, 837),
        "with a run record in every SBOM",
        ("statement SpdxDocument run added", "statement-key SpdxDocument run.*"),
    ),
    Rule(
        FORM,
        "Statements are `fields/2`: claims, renamed keys",
        (683, 694),
        "Content-fact provenance is written as claims (`fields/2`",
        ("statement * fields changed", "statement * fields added"),
    ),
    Rule(
        FORM,
        "A conflict record is `conflict/2`",
        (725, 731),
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
        ("ids Package changed", "ids Sbom changed", "ids SpdxDocument changed")
        + ("ids File changed", "ids Person changed", "ids Organization changed")
        + ("ids Tool changed", "ids SoftwareAgent changed"),
    ),
    Rule(
        FORM,
        "The number in the id of a licence (`#License-20`) shifts where a document "
        "holds other licences than before",
        (846, 864),
        "",
        ("ids LicenseExpression changed", "ids SimpleLicensingText changed"),
    ),
)

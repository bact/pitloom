# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The page of the generated message reference that holds each family.

The reference (``docs/message-codes*.md`` and the skills'
``references/messages*.md``) is generated from the catalogue and split into
one page per topic, so no page nears the size limit. A family maps to exactly
one topic, and a family is never split across pages: its anchors stay together
and a code's page is derivable from the code. A catalogue PR that adds a family
adds it to :data:`FAMILY_TOPICS` and exports its entries, lines and helpers
from the topic's public module (``pitloom.messages.<topic>``, a hyphen spelt
``_``); a test fails until it does both. Moving a family
to another page changes its anchors: rewrite the links to it in the same PR.

The mapping is per family, not a field of :class:`~pitloom.messages.Message`,
so no constructor call has to set it.

See also: ``scripts/generate_message_reference.py`` (writes the pages).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from pitloom.core.internal_error import InternalError

#: Topic slug -> page title, in the order the index lists the pages.
TOPIC_TITLES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "models": "AI models",
        "libraries": "Libraries",
        "model-fields": "Model fields",
        "model-fields-unrecordable": "Fields not recordable",
        "claims": "Provenance claims",
        "model-formats": "Model formats not read",
        "provenance-kit": "Model Provenance Kit",
        "provenance-match": "Model Provenance Kit findings",
        "targets": "Targets",
        "options": "Options",
        "config": "Configuration",
        "metadata": "Project metadata",
        "dynamic-fields": "Dynamic project fields",
        "metadata-no-effect": "Metadata with no effect",
        "authors": "Authors",
        "file-discovery": "File discovery",
        "build": "Builds and temporary directories",
        "files": "Files and size caps",
        "text": "Text and documents",
        "lock-files": "Lock files",
        "dependencies": "Dependencies",
        "pypi": "PyPI",
        "network": "Network",
        "url-moves": "Moved URLs",
        "git": "Git URLs",
        "url-credentials": "URL credentials",
        "id-registry": "ID registry",
        "id-registry-ids": "ID registry ids and keys",
        "licences": "Licences",
        "licence-conflicts": "Licence conflicts",
        "licence-expressions": "Licence expressions",
        "fragments": "SBOM fragments",
        "fragment-merges": "SBOM fragment merges",
        "wheels": "Wheels",
        "wheel-sboms": "Embedded SBOMs",
        "datasets": "Datasets and loom runs",
    }
)

_TOPIC_FAMILIES: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
    {
        "models": (
            "lfs-pointer",
            "lfs-pointer-malformed",
            "model-ambiguous",
            "model-unreadable",
            "model-wrong-format",
            "reader-unsafe",
            "usage-unparseable",
            "usage-unusable",
        ),
        "libraries": (
            "library-missing",
            "library-unusable",
        ),
        "model-fields": (
            "hyperparameter-conflict",
            "model-field-conflict",
            "model-field-invalid",
            "model-field-unreadable",
            "parameter-count-invalid",
        ),
        "model-fields-unrecordable": ("field-not-recordable",),
        "claims": ("claim-invalid", "tool-version-unreadable"),
        "model-formats": (
            "no-reader",
            "serialization-ambiguous",
        ),
        "provenance-kit": (
            "provenance-kit-missing",
            "provenance-kit-unsupported",
            "provenance-scan-no-effect",
            "provenance-scan-unsafe",
            "provenance-scan-unusable",
        ),
        "provenance-match": (
            "base-model-ambiguous",
            "base-model-conflict",
            "model-config-conflict",
            "provenance-report-malformed",
        ),
        "targets": (
            "hf-url-invalid",
            "input-not-found",
            "project-not-found",
            "project-or-model-not-found",
            "target-ambiguous",
            "target-wrong-format",
        ),
        "options": (
            "option-conflict",
            "option-invalid",
            "option-missing",
            "option-no-effect",
            "sbom-name-invalid",
        ),
        "config": (
            "config-invalid",
            "config-malformed",
            "config-moved",
            "config-unknown-key",
            "config-unsafe",
            "datetime-unpinned",
            "source-date-epoch-invalid",
        ),
        "metadata": (
            "installed-metadata-ambiguous",
            "installed-metadata-unusable",
            "metadata-conflict",
            "metadata-invalid",
            "metadata-malformed",
            "project-name-missing",
            "project-version-missing",
        ),
        "dynamic-fields": (
            "dynamic-field-needs-build",
            "dynamic-field-unusable",
        ),
        "metadata-no-effect": ("metadata-no-effect",),
        "authors": (
            "author-ambiguous",
            "author-invalid",
            "project-unreadable",
        ),
        "build": (
            "build-code-unsafe",
            "build-failed",
            "build-processes-unsafe",
            "build-timeout",
            "hook-no-effect",
            "interrupted",
            "file-unwritable",
            "temp-dir-unusable",
            "temp-dir-unwritable",
        ),
        "file-discovery": (
            "dir-unlistable",
            "file-discovery-conflict",
            "file-discovery-needs-build",
            "file-discovery-unsafe",
            "file-discovery-unusable",
        ),
        "files": (
            "file-unreadable",
            "over-cap",
        ),
        "text": (
            "card-malformed",
            "json-malformed",
            "text-malformed",
            "text-unsafe",
        ),
        "lock-files": (
            "lock-entry-conflict",
            "lock-entry-malformed",
            "lock-entry-unsupported",
            "lock-file-conflict",
            "lock-file-malformed",
            "lock-file-unusable",
            "lock-file-wrong-format",
        ),
        "dependencies": (
            "dependency-name-ambiguous",
            "dependency-pin-conflict",
            "environment-ambiguous",
            "environment-unreadable",
            "extra-gate-ambiguous",
            "extra-gate-unusable",
            "requirement-invalid",
            "requirement-unusable",
        ),
        "pypi": (
            "digest-invalid",
            "file-ambiguous",
            "pypi-response-invalid",
            "pypi-url-invalid",
            "pypi-url-unusable",
            "release-file-not-found",
            "release-not-found",
            "release-unpinned",
            "release-unusable",
        ),
        "network": (
            "access-denied",
            "download-network-failed",
            "download-timeout",
            "hub-response-invalid",
            "hub-revision-unpinned",
            "offline-unusable",
            "query-no-effect",
            "url-unsafe",
            "validation-network-failed",
        ),
        "url-moves": ("url-moved",),
        "git": (
            "git-filter-unusable",
            "git-link-unsafe",
            "git-missing",
            "git-redirect-unusable",
            "git-ref-not-found",
            "git-repository-unusable",
            "git-swhid-unusable",
            "git-url-invalid",
        ),
        "url-credentials": ("credentials-unsafe",),
        "id-registry": (
            "registry-file-missing",
            "registry-malformed",
            "registry-unknown-key",
            "registry-unusable",
            "registry-wrong-format",
        ),
        "id-registry-ids": (
            "index-path-no-effect",
            "registry-conflict",
            "registry-entry-missing",
            "registry-hash-conflict",
            "registry-hash-missing",
            "registry-identity-missing",
            "registry-key-ambiguous",
            "registry-key-moved",
            "registry-path-key-unusable",
        ),
        "licences": (
            "license-ambiguous",
            "license-lfs-pointer",
            "license-unreadable",
            "license-record-invalid",
            "license-relationship-invalid",
        ),
        "licence-conflicts": ("license-conflict",),
        "licence-expressions": (
            "license-db-missing",
            "license-db-unusable",
            "license-expression-invalid",
            "license-expression-malformed",
        ),
        "fragments": (
            "datetime-missing",
            "fragment-digest-invalid",
            "fragment-invalid",
            "fragment-missing",
            "fragment-unreadable",
            "fragment-unusable",
            "reference-not-found",
            "reference-type-invalid",
            "sbom-invalid",
            "sbom-wrong-format",
        ),
        "fragment-merges": (
            "fragment-conflict",
            "fragment-hash-conflict",
            "fragment-id-conflict",
            "fragment-unsupported",
            "generated-value-conflict",
            "relationship-conflict",
        ),
        "wheels": (
            "archive-member-conflict",
            "archive-member-invalid",
            "archive-member-unsafe",
            "dist-info-ambiguous",
            "dist-info-conflict",
            "dist-info-missing",
            "sdist-unreadable",
            "wheel-invalid",
            "wheel-name-conflict",
            "wheel-unreadable",
            "wheel-unusable",
        ),
        "wheel-sboms": (
            "datetime-not-recordable",
            "sbom-name-conflict",
            "wheel-sbom-ambiguous",
            "wheel-sbom-conflict",
            "wheel-sbom-missing",
            "wheel-sbom-unusable",
            "wheel-sbom-wrong-format",
        ),
        "datasets": (
            "caller-info-unreadable",
            "dataset-conflict",
            "dataset-field-invalid",
            "dataset-name-missing",
            "model-file-missing",
        ),
    }
)


def family_topics(table: Mapping[str, tuple[str, ...]]) -> dict[str, str]:
    """Family -> topic slug from *table* (topic -> families).

    Raises:
        pitloom.core.internal_error.InternalError: A family is under two
            topics, or twice under one: it would sit on one page only.
    """
    found: dict[str, str] = {}
    for topic, families in table.items():
        for family in families:
            if family in found:
                raise InternalError(
                    f"family {family!r} is under {found[family]!r} and {topic!r}"
                )
            found[family] = topic
    return found


#: Family -> topic slug.
FAMILY_TOPICS: Final[Mapping[str, str]] = MappingProxyType(
    family_topics(_TOPIC_FAMILIES)
)


def topic_of(code: str) -> str:
    """The topic slug of the page that holds *code* (``family[/variant]``).

    Raises:
        KeyError: The code's family is not in :data:`FAMILY_TOPICS`; the
            message says to map it in this module.
    """
    family = code.partition("/")[0]
    try:
        return FAMILY_TOPICS[family]
    except KeyError:
        raise KeyError(
            f"family {family!r} has no topic: map it in pitloom/messages/_topics.py"
        ) from None

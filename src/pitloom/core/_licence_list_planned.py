# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rows of the table of licence lists for the formats Pitloom does not
read yet. A quotation is verbatim, from the page its row names, read on the
row's day; no page for users shows these rows.

See also: :mod:`pitloom.core._licence_list_rows` (the fields it knows).
"""

from __future__ import annotations

from typing import Final

from pitloom.core._licence_list_types import (
    ONE,
    OR,
    PLANNED,
    UNSTATED,
    ListReading,
    Spec,
)

_READ_ON: Final = "2026-12-24"

PLANNED_ROWS: Final = (
    ListReading(
        kind="cargo",
        source="Cargo.toml",
        field="package.license",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        separators={"/": OR},
        spec=Spec(
            title="The Cargo Book: the manifest format",
            url="https://doc.rust-lang.org/cargo/reference/manifest.html"
            "#the-license-and-license-file-fields",
            read=_READ_ON,
            words="Previously multiple licenses could be separated with a /, but "
            "that usage is deprecated.",
        ),
        status=PLANNED,
    ),
    ListReading(
        kind="npm-licenses",
        source="package.json",
        field="licenses",
        reading=UNSTATED,
        applied=UNSTATED,
        spec=Spec(
            title="package.json",
            url="https://docs.npmjs.com/cli/v11/configuring-npm/package-json#license",
            read=_READ_ON,
            words="Those styles are now deprecated.",
        ),
        status=PLANNED,
    ),
    ListReading(
        kind="maven-licenses",
        source="pom.xml",
        field="licenses",
        reading=OR,
        applied=OR,
        spec=Spec(
            title="Maven POM schema",
            url="https://maven.apache.org/xsd/maven-4.0.0.xsd",
            read=_READ_ON,
            words="If multiple licenses are listed, it is assumed that the user "
            "can select any of them, not that they must accept all.",
            version="4.0.0",
        ),
        status=PLANNED,
    ),
    ListReading(
        kind="composer",
        source="composer.json",
        field="license",
        reading=OR,
        applied=OR,
        item_expression=True,
        spec=Spec(
            title="The composer.json schema",
            url="https://getcomposer.org/doc/04-schema.md#license",
            read=_READ_ON,
            words='when there is a choice between licenses ("disjunctive '
            'license"), multiple can be specified as an array',
        ),
        status=PLANNED,
    ),
    ListReading(
        kind="rubygems-licenses",
        source="RubyGems specification",
        field="licenses",
        reading=UNSTATED,
        applied=UNSTATED,
        spec=Spec(
            title="Gem::Specification",
            url="https://github.com/rubygems/rubygems/blob/master/lib/"
            "rubygems/specification.rb",
            read=_READ_ON,
            words="the array itself does not state how the licenses combine",
        ),
        status=PLANNED,
    ),
    ListReading(
        kind="debian-copyright",
        source="debian/copyright",
        field="License",
        reading=ONE,
        applied=ONE,
        item_expression=True,
        spec=Spec(
            title="Machine-readable debian/copyright file",
            url="https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/",
            read=_READ_ON,
            words="when the user can chose between different licenses",
            version="1.0",
        ),
        status=PLANNED,
    ),
    ListReading(
        kind="conda-recipe",
        source="conda recipe",
        field="about: license, license_file",
        reading=UNSTATED,
        applied=UNSTATED,
        spec=Spec(
            title="conda-build: defining metadata",
            url="https://docs.conda.io/projects/conda-build/en/latest/"
            "resources/define-metadata.html#about-section",
            read=_READ_ON,
        ),
        status=PLANNED,
    ),
    ListReading(
        kind="r-description",
        source="R DESCRIPTION",
        field="License",
        reading=ONE,
        applied=ONE,
        separators={"|": OR},
        spec=Spec(
            title="Writing R Extensions",
            url="https://cran.r-project.org/doc/manuals/r-release/R-exts.html"
            "#Licensing",
            read=_READ_ON,
            words="Alternatives are indicated via vertical bars.",
        ),
        status=PLANNED,
    ),
    ListReading(
        kind="go-mod",
        source="go.mod",
        field="none",
        reading=UNSTATED,
        applied=UNSTATED,
        spec=Spec(
            title="Go Modules Reference",
            url="https://go.dev/ref/mod",
            read=_READ_ON,
        ),
        status=PLANNED,
    ),
)

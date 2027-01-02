# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The two settings of a licence reading: which variant is concluded for a
GNU-style licence whose ``-only`` or ``-or-later`` nothing states
(``license-variant``), and whether a dependency's licence files are read
beside a licence its metadata states (``read-dependency-license-files``).

See also: :mod:`pitloom.extract._license_conclude` (what the variant
changes), :mod:`pitloom.assemble.spdx3._deps_license_files` (the files) and
:attr:`pitloom.core.config.PitloomConfig.licence_settings` (the one
constructor, from a resolved configuration).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

from pitloom.messages.config import Parameter, invalid_type, invalid_value

__all__ = [
    "DEFAULT_LICENCE_SETTINGS",
    "DEFAULT_LICENSE_VARIANT",
    "DEFAULT_READ_DEPENDENCY_FILES",
    "LICENSE_VARIANTS",
    "LicenceSettings",
    "LicenseVariant",
    "require_license_variant",
]

#: The variant concluded where none is stated, or ``none`` to keep the bare
#: id (``GPL-2.0``).
LicenseVariant = Literal["only", "or-later", "none"]
LICENSE_VARIANTS: Final[tuple[LicenseVariant, ...]] = ("only", "or-later", "none")
DEFAULT_LICENSE_VARIANT: Final = "only"


def require_license_variant(value: object) -> LicenseVariant:
    """*value*, a ``license_variant`` a caller gives, as one of
    :data:`LICENSE_VARIANTS`. Only a library caller is refused here: the TOML
    reader and the CLI's ``choices=`` refuse first.

    Raises:
        pitloom.messages.CodedTypeError: ``option-invalid``, *value* is not
            a string.
        pitloom.messages.CodedValueError: ``option-invalid``, a string that
            names no variant.
    """
    where = Parameter("license_variant")
    if not isinstance(value, str):
        raise invalid_type(where, "one-of-license-variant", value)
    if value not in LICENSE_VARIANTS:
        raise invalid_value(where, "one-of-license-variant", got=value)
    return value


#: ``read-dependency-license-files`` where nothing sets it.
DEFAULT_READ_DEPENDENCY_FILES: Final = True


@dataclass(frozen=True)
class LicenceSettings:
    """How the licences of one SBOM are read.

    Attributes:
        variant: ``license-variant``. It shapes a concluded licence only,
            of the main package and of each dependency.
        read_dependency_files: ``read-dependency-license-files``.
    """

    variant: LicenseVariant = DEFAULT_LICENSE_VARIANT
    read_dependency_files: bool = DEFAULT_READ_DEPENDENCY_FILES


DEFAULT_LICENCE_SETTINGS: Final = LicenceSettings()

# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The value of each option of ``setup.cfg``'s ``[metadata]`` and
``[options]``, with where it is stated.

See also: :mod:`pitloom.extract.project._setup_cfg_keys` (which key states an
option) and :mod:`pitloom.extract.project.setuptools_cfg` (the caller).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from pitloom.core.claim import entry as ce
from pitloom.core.placeholder_words import is_placeholder_word
from pitloom.core.setup_cfg_length import SetupCfgParser
from pitloom.extract.project._setup_cfg_directives import (
    _resolve_cfg_file_directive,
    _resolve_cfg_version,
    cfg_description,
)
from pitloom.extract.project._setup_cfg_keys import CfgOption
from pitloom.extract.project._setup_cfg_requirements import (
    cfg_origin,
    cfg_requirements,
)
from pitloom.extract.project._setup_cfg_values import cfg_list_items
from pitloom.extract.project._setuptools_options import (
    SetupOption,
    SetupOptions,
    placeholder_option,
    stated_option,
)
from pitloom.extract.project.setup_cfg_interpolation import section_declares_key

__all__ = ["section_options"]


def _parse_cfg_keywords(raw: str) -> list[str]:
    """Parse keywords from ``setup.cfg``: space, comma, or newline separated."""
    return [k.strip() for k in raw.replace(",", " ").split() if k.strip()]


def _parse_cfg_project_urls(raw: str) -> dict[str, str]:
    """Parse ``project_urls`` (``Label = URL`` lines) into a dict."""
    urls: dict[str, str] = {}
    for line in raw.splitlines():
        key, sep, val = line.partition("=")
        if sep and key.strip() and val.strip():
            urls[key.strip()] = val.strip()
    return urls


def _str_or_none(value: str) -> str | None:
    return value.strip() or None


#: (section, option, provenance field, parser) for each option read as is.
_PLAIN_OPTIONS: tuple[tuple[str, str, str, Callable[[str], Any]], ...] = (
    ("metadata", "name", "metadata.name", _str_or_none),
    (
        "metadata",
        "license_expression",
        "metadata.license_expression",
        _str_or_none,
    ),
    ("metadata", "license", "metadata.license", _str_or_none),
    ("metadata", "keywords", "metadata.keywords", _parse_cfg_keywords),
    ("metadata", "author", "metadata.author/author_email", _str_or_none),
    ("metadata", "author_email", "metadata.author/author_email", _str_or_none),
    ("metadata", "url", "metadata.url/project_urls", _str_or_none),
    ("metadata", "project_urls", "metadata.url/project_urls", _parse_cfg_project_urls),
    ("options", "python_requires", "options.python_requires", _str_or_none),
)


def _resolved_options(
    cfg: SetupCfgParser,
    metadata: dict[str, CfgOption],
    project_dir: Path,
) -> SetupOptions:
    """The options of *metadata*, the section of *cfg*, whose value may be a
    directive."""
    options: SetupOptions = {}
    if "version" in metadata and metadata["version"].value.strip():
        stated = metadata["version"].value.strip()
        version, source = _resolve_cfg_version(stated, project_dir, cfg)
        claim = None
        if isinstance(source, ce.ClaimEntry):
            (claim,) = source.claims
        options["version"] = (
            placeholder_option()
            if is_placeholder_word("version", version)
            else SetupOption(version, source or "", bool(version), claim=claim)
        )
    if "description" in metadata:
        description, used = metadata["description"]
        options["description"] = stated_option(
            cfg_description(description.strip(), project_dir),
            cfg_origin("metadata.description"),
            "description",
            location=f"metadata.{used}",
        )
    if "long_description" in metadata:
        readme = _resolve_cfg_file_directive(
            metadata["long_description"].value.strip(),
            project_dir,
            "metadata.long_description",
        )
        options["long_description"] = stated_option(
            readme,
            cfg_origin("metadata.long_description"),
            "long_description",
            location=f"metadata.{metadata['long_description'].key}",
        )
    if "classifiers" in metadata:
        classifiers = _resolve_cfg_file_directive(
            metadata["classifiers"].value.strip(), project_dir, "metadata.classifiers"
        )
        options["classifiers"] = stated_option(
            cfg_list_items(classifiers or ""),
            cfg_origin("metadata.classifiers"),
            "classifiers",
            location=f"metadata.{metadata['classifiers'].key}",
        )
    return options


def section_options(
    cfg: SetupCfgParser,
    sections: dict[str, dict[str, CfgOption]],
    project_dir: Path,
) -> SetupOptions:
    """The options of *sections*, ``metadata`` and ``options`` of *cfg*
    (:func:`~pitloom.extract.project._setup_cfg_keys.cfg_section_options`),
    parsed, a directive read inside *project_dir*."""
    options = _resolved_options(cfg, sections["metadata"], project_dir)
    for section, key, field, parse in _PLAIN_OPTIONS:
        if key in sections[section]:
            value, used = sections[section][key]
            options[key] = stated_option(
                parse(value),
                cfg_origin(field),
                key,
                location=f"{section}.{used}",
                declared=section_declares_key(cfg, section, used),
            )
    if "install_requires" in sections["options"]:
        value, used = sections["options"]["install_requires"]
        options["install_requires"] = stated_option(
            cfg_requirements(value, project_dir),
            cfg_origin("options.install_requires"),
            "install_requires",
            location=f"options.{used}",
            declared=section_declares_key(cfg, "options", used),
        )
    return options

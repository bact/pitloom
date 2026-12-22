# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``IdRegistry``: a Loom ID registry, one table keyed by ``(type, name)``.

See also: :mod:`pitloom.id_registry._types` for ``RegistryEntry`` and file
traversal, :mod:`pitloom.id_registry._format` for the file format,
:mod:`pitloom.id_registry._counters` for the id counters,
:mod:`pitloom.id_registry._generate` for indexing a project's files,
:mod:`pitloom.id_registry._persist` for rebasing and replaying changes,
:mod:`pitloom.id_registry._harvest` for SBOM-element harvest helpers,
:mod:`pitloom.id_registry._sbom_read` for reading an SBOM to import,
:mod:`pitloom.id_registry.resolve` for registry resolution.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Sequence
from pathlib import Path
from typing import cast
from uuid import uuid4

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._sbom_io import refuse_empty_path
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.current_dir import absolute_path
from pitloom.core.given_path import TypedPath
from pitloom.core.internal_error import InternalError
from pitloom.core.iri import doc_namespace, iri_segment, namespace_problem
from pitloom.core.path_below import nfc
from pitloom.core.unkept_params import mask_value
from pitloom.core.walk_rules import same_path
from pitloom.id_registry._ambiguous import RecordedHashes, RecordedKeys
from pitloom.id_registry._counters import (
    MAX_ID_NUMBER,
    RESERVE_CEILING,
    Counters,
    id_number,
    merge_counters,
)
from pitloom.id_registry._credentials import (
    check_key_credentials,
    require_registry_namespace,
)
from pitloom.id_registry._format import (
    read_registry_file,
    registry_dir,
    write_registry_file,
)
from pitloom.id_registry._generate import index_files
from pitloom.id_registry._harvest import _harvest_elements, _sorted_by_spdx_id
from pitloom.id_registry._harvest._skip import check_entries_credentials
from pitloom.id_registry._persist import (
    Rebase,
    added_ids,
    new_id_count,
    replay_changes,
)
from pitloom.id_registry._sbom_read import document_id, read_sbom_objects
from pitloom.id_registry._types import (
    DATASET_PACKAGE_TYPE,
    RegistryEntry,
    _element_key,
    _require_names,
    is_utf8_text,
    type_id_prefix,
)
from pitloom.id_registry.import_keys import import_keys, report_imported
from pitloom.logging_config import configure_logging
from pitloom.messages import CodedValueError, emit
from pitloom.messages.config import (
    Parameter,
    invalid_type,
    invalid_value,
    require_path_argument,
)
from pitloom.messages.fragments import SBOM_INVALID, SBOM_NAMESPACE_LINE
from pitloom.messages.id_registry import (
    MINT_LINE,
    REGISTRY_FILE_MISSING,
    REGISTRY_MALFORMED,
    SAVE_PATH_MISSING_LINE,
)
from pitloom.messages.id_registry_ids import (
    HASH_CHANGED_LINE,
    PIN_GATED_LINE,
    REGISTRY_HASH_CONFLICT,
    REGISTRY_HASH_MISSING,
)
from pitloom.messages.options import (
    OPTION_CONFLICT,
    PROJECT_ROOT_CONFLICT_LINE,
)
from pitloom.messages.targets import refuse_empty_input
from pitloom.messages.text import registry_name_error

log = logging.getLogger("pitloom.id_registry")

__all__ = ["IdRegistry"]


def _input_path(value: object) -> Path:
    """*value*, a path :meth:`IdRegistry.generate` indexes, as
    :func:`_path_argument` gives it; an empty one is a path where nothing
    is (``input-not-found``, as ``loom id generate ''`` says), not an
    option's error.

    Raises:
        pitloom.messages.CodedTypeError: *value* is not a path
            (``option-invalid``).
        pitloom.messages.CodedFileNotFoundError: *value* is spelt ``""``.
    """
    require_path_argument(value, "paths")
    refuse_empty_input(cast("str | os.PathLike[str]", value), "PATH")
    return _path_argument(value, "paths")


def _path_argument(value: object, name: str) -> Path:
    """*value*, given to the parameter *name* that takes a path, as a
    :class:`~pathlib.Path` keeping its spelling (a ``str`` as a
    :class:`~pitloom.core.given_path.TypedPath`).

    Raises:
        pitloom.messages.CodedTypeError: *value* is not a path
            (``option-invalid``).
        pitloom.messages.CodedValueError: *value* is spelt ``""``, which
            :class:`pathlib.Path` would read as the current directory
            (``option-invalid``, ``non-empty``).
    """
    refuse_empty_path(value, name)
    if isinstance(value, Path):
        return value
    return TypedPath(cast("str | os.PathLike[str]", value))


class IdRegistry:
    """A Loom ID registry: stable spdxIds keyed by ``(compact type, name)``,
    persisted as JSON.

    Each entry may carry the element's SHA-256. Harvest records what an
    element has; a lookup decides whether the hash must match
    (:meth:`lookup`). :attr:`id_counters` keeps a retired id from being
    minted again (:meth:`reserve_id`).

    *refuse_credentials* is the run's ``url-credentials`` mode for a key
    or file entry that holds a credential (:meth:`load`, :meth:`rebase`,
    :meth:`register`): ``True`` refuses it, ``False`` (the ``warn`` mode,
    the default) keeps it with a ``WARNING:``.

    Raises:
        ValueError: *namespace* cannot be a document namespace
            (:func:`~pitloom.id_registry._credentials.require_registry_namespace`:
            ``credentials-unsafe/registry`` when it holds credentials, in
            either mode), so no id is minted in it.
        pitloom.messages.CodedTypeError: *refuse_credentials* (here, in
            :meth:`new` or :meth:`load`) is not a ``bool`` (``option-invalid``):
            ``1`` or ``"refuse"`` is never read as either mode.
    """

    @checked_bools
    def __init__(
        self,
        namespace: str,
        elements: dict[tuple[str, str], RegistryEntry] | None = None,
        path: str | os.PathLike[str] | None = None,
        project_root: str | os.PathLike[str] | None = None,
        *,
        id_counters: Counters | None = None,
        refuse_credentials: bool = False,
    ) -> None:
        configure_logging()  # a library entry: every method logs through it
        #: The registry file, a ``str`` held as a path keeping its spelling.
        self.path: Path | None = None if path is None else _path_argument(path, "path")
        if project_root is not None:
            project_root = _path_argument(project_root, "project_root")
        self.namespace = require_registry_namespace(namespace)
        #: The ``refuse`` mode for a key or file entry holding a credential.
        self.refuse_credentials = refuse_credentials
        #: Keyed by :func:`~pitloom.id_registry._types._element_key`.
        self.elements: dict[tuple[str, str], RegistryEntry] = (
            elements if elements is not None else {}
        )
        #: Id prefix -> the highest number minted or seen in
        #: :attr:`namespace`; never lowered, and never below a held id's.
        self.id_counters: Counters = dict(id_counters or {})
        #: Absolute and realpath'd; ``None`` until set or saved.
        self.project_root: Path | None = (
            Path(os.path.realpath(project_root)) if project_root is not None else None
        )
        # The table and namespace as last read from or written to `path`:
        # what `rebase` tells this object's own changes apart by. None:
        # neither yet.
        self._on_disk: dict[tuple[str, str], RegistryEntry] | None = None
        self._on_disk_namespace: str | None = None
        self._reserve_held()

    @classmethod
    @checked_bools
    def new(
        cls,
        project_name: str,
        path: str | os.PathLike[str] | None = None,
        *,
        namespace: str | None = None,
        project_root: str | os.PathLike[str] | None = None,
        refuse_credentials: bool = False,
    ) -> IdRegistry:
        """Create a fresh, empty registry (*refuse_credentials*: see
        :class:`IdRegistry`).

        The namespace is *namespace* (an absolute IRI without ``#`` or
        credentials; a ``ValueError`` otherwise, see :class:`IdRegistry`),
        else one minted from *project_name* (the
        CLI passes the project directory's name; NFC) and a random UUID4. It is
        fixed once the registry is created: the registry file is an input, so
        a committed one gives identical ids.
        A name-derived UUID would give two unrelated projects of one name the
        same ids.
        """
        if namespace is None:
            namespace = doc_namespace(nfc(project_name), str(uuid4()))
        return cls(
            namespace=namespace,
            path=path,
            project_root=project_root,
            refuse_credentials=refuse_credentials,
        )

    @classmethod
    @checked_bools
    def load(
        cls, path: str | os.PathLike[str], *, refuse_credentials: bool = False
    ) -> IdRegistry:
        """Load a registry from *path*.

        A file that is not there (or not a file) raises
        :class:`~pitloom.messages.CodedFileNotFoundError`
        (``input-not-found``); every other failure raises a ``ValueError``
        carrying its code (:func:`~pitloom.id_registry._format.read_registry_file`);
        it never returns ``None``. A message names *path* as given (a
        :class:`~pitloom.core.given_path.GivenPath` or
        :class:`~pitloom.core.given_path.TypedPath` keeps its spelling, and
        :attr:`path` keeps it too). Whether a registry
        exists at all is decided upstream, by
        :func:`~pitloom.id_registry.resolve.resolve_registry`. A file with
        an entry whose key or id holds credentials is refused with
        *refuse_credentials* (the ``refuse`` mode), else loaded as it is
        with a ``WARNING:`` per entry; one whose namespace does is refused
        in either mode (``credentials-unsafe/registry``, the value shown
        masked): nothing is dropped or rewritten, the user edits the file.

        Raises:
            pitloom.messages.CodedTypeError: *path* is not a ``str`` or
                ``os.PathLike`` (bytes included), or *refuse_credentials*
                is not a ``bool``: a wrong argument, not a bad file
                (``option-invalid``).
            pitloom.messages.CodedValueError: *path* is given as empty,
                which :class:`pathlib.Path` would read as the current
                directory (``option-invalid``, ``non-empty``), as an empty
                ``--id-registry`` is.
        """
        configure_logging()
        path = _path_argument(path, "path")
        contents = read_registry_file(path)
        check_entries_credentials(contents.elements, path, refuse=refuse_credentials)
        registry = cls(
            namespace=contents.namespace,
            elements=dict(contents.elements),
            path=path,
            project_root=contents.project_root,
            id_counters=contents.id_counters,
            refuse_credentials=refuse_credentials,
        )
        registry._on_disk = contents.elements
        registry._on_disk_namespace = contents.namespace
        return registry

    def refuse_mode(self) -> None:
        """Turn this registry to the ``refuse`` mode (a run that refuses
        was given it loaded), checking its entries as :meth:`load` would.

        Raises:
            pitloom.messages.CodedValueError: ``credentials-unsafe/registry``:
                an entry's key or id holds a credential; the mode is left
                unchanged.
        """
        check_entries_credentials(
            self.elements, self.path or "(not saved)", refuse=True
        )
        self.refuse_credentials = True

    def rebase(self) -> Rebase:
        """Re-read :attr:`path` and apply this object's own changes again on
        top (:func:`~pitloom.id_registry._persist.replay_changes`), so a
        save keeps what another run saved meanwhile.

        A change is a key whose entry differs from the table this object
        last read or wrote; for one that has read or written none, every
        entry is. The project root becomes the file's, and so does the
        namespace, unless this object changed the one it read (``id
        import`` adopting an SBOM's) and the file still has that one. The
        id counters merge by maximum, so neither run lowers one. With no
        file at :attr:`path` yet, the registry is left as it is.

        Raises:
            FileNotFoundError: the file is no longer there, or not a file.
            ValueError: the file cannot be loaded, or an entry holds a
                credential in the ``refuse`` mode (:meth:`load`); this
                object is left unchanged.
        """
        base = self._on_disk or {}
        if self.path is None or (
            self._on_disk is None and not os.path.exists(self.path)
        ):
            return Rebase(
                refused=0, pending=True, added=new_id_count(self.elements, base)
            )
        contents = read_registry_file(self.path)
        # An entry another run saved meanwhile is held to load()'s rule.
        check_entries_credentials(
            contents.elements, self.path, refuse=self.refuse_credentials
        )
        merged, refused = replay_changes(base, self.elements, contents.elements)
        self.elements.clear()
        self.elements.update(merged)
        if contents.namespace != self._on_disk_namespace or (
            self.namespace == self._on_disk_namespace
        ):
            self.namespace = contents.namespace
        self.project_root = contents.project_root
        self.id_counters = merge_counters(self.id_counters, contents.id_counters)
        self._reserve_held()
        self._on_disk = contents.elements
        self._on_disk_namespace = contents.namespace
        return Rebase(
            refused=refused,
            pending=merged != contents.elements
            or self.id_counters != contents.id_counters
            or self.namespace != contents.namespace,
            added=new_id_count(merged, base, contents.elements),
        )

    def get(self, type_name: str, name: str) -> RegistryEntry | None:
        """Return the entry for *name* under *type_name*, or ``None``."""
        return self.elements.get(_element_key(type_name=type_name, name=name))

    @checked_bools
    def lookup(
        self,
        type_name: str,
        names: Sequence[str],
        *,
        sha256: str | None = None,
        pin_without_hash: bool = False,
        miss_hashed: bool = False,
    ) -> str | None:
        """Return the ``spdxId`` of the first of *names* registered under
        *type_name*, or ``None``.

        With *sha256*, an entry recording the same SHA-256 (any case) is a
        hit; an entry with no hash is one only with *pin_without_hash* (an
        explicit pin, held for any content), so then only an entry
        recording another hash misses. Without *sha256*, the entry's hash is
        ignored (with *miss_hashed*, a hashed entry misses: no content vouches
        for it), and so is *pin_without_hash*. The first of *names* to hit wins."""
        _require_names(names)
        wanted = sha256.lower() if sha256 is not None else None
        for name in names:
            entry = self.get(type_name, name)
            if entry is None:
                continue
            if wanted is None:
                if miss_hashed and entry.sha256 is not None:
                    continue
                return entry.spdx_id
            if entry.sha256 == wanted or (pin_without_hash and entry.sha256 is None):
                return entry.spdx_id
        return None

    def _named(self) -> Path | str:
        """The registry file as a message names it: :attr:`path` (as
        given), or ``(no file)`` for a registry that has none."""
        return "(no file)" if self.path is None else self.path

    def require_project_root(self, project_root: Path) -> None:
        """Raise ``ValueError`` unless this registry's project root
        (:meth:`root_dir`) is *project_root* (same directory, whatever the
        spelling): keys from two roots in one registry would not match."""
        root = self.root_dir()
        if not same_path(root, project_root):
            raise CodedValueError(
                OPTION_CONFLICT,
                line=PROJECT_ROOT_CONFLICT_LINE,
                file=self._named(),
                path=root,
                root=project_root,
            )

    def has_name(self, name: str, *, other_than: str | None = None) -> bool:
        """Whether any type but *other_than* holds *name*, as given or keyed."""
        return any(
            key[0] != other_than
            and (key[1] == name or key == _element_key(type_name=key[0], name=name))
            for key in self.elements
        )

    def id_count(self) -> int:
        """Return the number of distinct spdxIds."""
        return len({entry.spdx_id for entry in self.elements.values()})

    def root_dir(self) -> Path:
        """Return the project root, else the registry file's directory,
        else the current directory -- realpath'd (``OSError`` when that
        directory was deleted)."""
        if self.project_root is not None:
            return Path(os.path.realpath(self.project_root))
        if self.path is not None:
            return registry_dir(self.path)
        return Path(os.path.realpath(os.getcwd()))

    def promote_alias(self, type_name: str, old_key: str, new_key: str) -> bool:
        """Re-key the entry of *old_key* under *type_name* as *new_key*, its
        ``spdxId`` and SHA-256 kept (no mint, no counter); ``False`` and no
        change when *old_key* is not held, *new_key* is, or is not UTF-8."""
        old = _element_key(type_name=type_name, name=old_key)
        new = _element_key(type_name=type_name, name=new_key)
        if old not in self.elements or new in self.elements:
            return False
        if not is_utf8_text(new[1]):
            return False
        self.elements[new] = self.elements.pop(old)
        return True

    def reserve_id(self, spdx_id: str) -> None:
        """Never mint *spdx_id*: when it is ``<namespace>#<prefix>-<n>`` in
        this registry's namespace (:func:`~pitloom.id_registry._counters.id_number`),
        raise the prefix's counter to *n*. Any other id is ignored, and so
        is an *n* above
        :data:`~pitloom.id_registry._counters.RESERVE_CEILING`: an SBOM
        could otherwise use up every number. :meth:`_mint_id` skips such an
        id while the table holds it."""
        found = id_number(self.namespace, spdx_id)
        if (
            found is not None
            and self.id_counters.get(found[0], 0) < found[1] <= RESERVE_CEILING
        ):
            self.id_counters[found[0]] = found[1]

    def _reserve_held(self) -> None:
        """:meth:`reserve_id` every id the table holds, so one that leaves it
        is never minted again, even when set without a mint."""
        for entry in self.elements.values():
            self.reserve_id(entry.spdx_id)

    def _mint_id(self, prefix: str) -> str:
        """Mint the next ``#<prefix>-<n>`` id in this registry's namespace:
        one above the prefix's counter and every held id, never an id issued
        before. Raises ``ValueError`` for an empty *prefix*, and past
        :data:`~pitloom.id_registry._counters.MAX_ID_NUMBER`.

        *prefix* is raw: the library's :meth:`register` takes any compact
        type, so it passes through :func:`iri_segment` too.
        """
        if not prefix:  # register() refuses an empty type name
            raise InternalError("ID registry: no id prefix for an empty type name")
        prefix = iri_segment(mask_value(prefix))
        self._reserve_held()
        held = {entry.spdx_id for entry in self.elements.values()}
        number = self.id_counters.get(prefix, 0) + 1
        while f"{self.namespace}#{prefix}-{number}" in held:
            number += 1  # a held id above RESERVE_CEILING
        if number > MAX_ID_NUMBER:
            raise CodedValueError(
                REGISTRY_MALFORMED,
                line=MINT_LINE,
                file=self._named(),
                name=prefix,
                namespace=self.namespace,
            )
        self.id_counters[prefix] = number
        return f"{self.namespace}#{prefix}-{number}"

    def register(self, type_name: str, name: str, *, sha256: str | None = None) -> str:
        """Register *name* under *type_name* and return its ``spdxId``.

        No entry: mint (prefix :func:`type_id_prefix`) and store *sha256*.
        An entry and no *sha256*, or an equal one: reuse it unchanged, so an
        ungated registration never erases a recorded hash. A dataset
        package pin with no hash given one: keep its id, record *sha256*
        (gated from now on), one ``INFO:``. A *sha256* that differs from
        the entry's, or (any other type) an entry with none: log ``content
        changed``, mint a new id and replace the entry.

        Raises:
            ValueError: *type_name* or *name* cannot be encoded as UTF-8
                (the file could never be saved), or *name* is a URL holding
                credentials in the ``refuse`` mode
                (``credentials-unsafe/registry``; the ``warn`` mode stores
                it with a ``WARNING:``); *type_name* is empty or blank, or
                *name* empty (``option-invalid``,
                :class:`~pitloom.messages.CodedValueError`).
            pitloom.messages.CodedTypeError: *type_name* or *name* is not a
                ``str``, or *sha256* neither ``None`` nor one
                (``option-invalid``).
        """
        for label, value in (("type_name", type_name), ("name", name)):
            if not isinstance(value, str):
                raise invalid_type(Parameter(label), "string", value)
        if sha256 is not None and not isinstance(sha256, str):
            raise invalid_type(Parameter("sha256"), "sha-256", sha256)
        if not type_name.strip():
            raise invalid_value(Parameter("type_name"), "non-empty", got=type_name)
        if not name:  # no element is named ""; a blank file name can be one
            raise invalid_value(Parameter("name"), "non-empty", got=name)
        for label, text in (("type name", type_name), ("name", name)):
            if not is_utf8_text(text):
                raise registry_name_error(label, text)
        check_key_credentials(type_name, name, refuse=self.refuse_credentials)
        key = _element_key(type_name=type_name, name=name)
        given = sha256.lower() if sha256 is not None else None
        existing = self.elements.get(key)
        if existing is not None:
            if given is None or existing.sha256 == given:
                return existing.spdx_id
            if existing.sha256 is None and type_name == DATASET_PACKAGE_TYPE:
                emit(
                    log,
                    REGISTRY_HASH_MISSING,
                    logging.INFO,
                    line=PIN_GATED_LINE,
                    entity=name,
                )
                self.elements[key] = RegistryEntry(existing.spdx_id, given)
                return existing.spdx_id
            emit(
                log,
                REGISTRY_HASH_CONFLICT,
                logging.INFO,
                line=HASH_CHANGED_LINE,
                entity=name,
                spdx_id=existing.spdx_id,
            )
        spdx_id = self._mint_id(type_id_prefix(type_name))
        self.elements[key] = RegistryEntry(spdx_id=spdx_id, sha256=given)
        return spdx_id

    @checked_bools
    def generate(
        self,
        paths: Sequence[str | os.PathLike[str]],
        project_root: str | os.PathLike[str],
        *,
        exclude: str | os.PathLike[str] | None = None,
        explicit: bool = True,
    ) -> None:
        """(Re-)index files under *paths* into this registry, except the
        *exclude* file (the declared registry itself).

        Each file is registered as ``(software_File, path key, sha256)``
        (:func:`~pitloom.id_registry.keys.join_key` of the project's
        :func:`~pitloom.id_registry.keys.project_prefix` and the file's path
        from *project_root*). A file a project scan lists as an AI model
        also registers an ``ai_AIPackage`` under the same key and hash, so
        a retrained model (other bytes) gets a new id. A key new or held
        with other content whose one layout alias
        (:func:`~pitloom.id_registry.keys.alias_tail`) is a held key of the
        same type and hash takes over that entry, its id kept
        (:meth:`promote_alias`). Promotion is one way, from the shorter key
        to the longer; it is skipped when the shorter key is another walked
        file's or names a file or directory below the root. Files whose
        keys are equal once NFC-normalised are all left out, one ``WARNING:``.

        A path in *paths* that is not there raises ``FileNotFoundError``
        (``input-not-found``), and one that cannot be read or listed a
        ``ValueError`` (``file-unreadable``, ``dir-unlistable``), each naming
        it as given; one outside *project_root* a ``ValueError``
        (``option-invalid``). With *explicit* false (default roots the caller
        chose, not the user), a missing path is left out silently, and one
        that cannot be read or listed with a ``WARNING:``.

        Raises:
            pitloom.messages.CodedTypeError: *paths* is not a list or tuple,
                or it, *project_root* or *exclude* holds something that is
                not a path (``option-invalid``), before anything is read.
            pitloom.messages.CodedFileNotFoundError: a path in *paths* is
                spelt ``""`` (``input-not-found``, as ``loom id generate ''``).
            pitloom.messages.CodedValueError: *project_root* or *exclude* is
                spelt ``""``, which :class:`pathlib.Path` would read as the
                current directory (``option-invalid``, ``non-empty``).
        """
        if not isinstance(paths, (list, tuple)):
            raise invalid_type(Parameter("paths"), "list-of-paths", paths)
        index_files(
            self,
            [_input_path(path) for path in paths],
            _path_argument(project_root, "project_root"),
            None if exclude is None else _path_argument(exclude, "exclude"),
            explicit=explicit,
        )

    def import_sbom(
        self, sbom_path: str | os.PathLike[str]
    ) -> frozenset[tuple[str, str]]:
        """Harvest ids from an existing SPDX 3 JSON-LD SBOM into this registry.

        Returns the keys not imported because the SBOM holds several
        elements under one key
        (:func:`~pitloom.id_registry._ambiguous._ambiguous_keys`). An empty
        registry adopts the SBOM's document id as its namespace when that
        is a namespace IRI, else keeps its own, one ``WARNING:``. The
        imported id wins, even over a content-gated entry. A file, a
        dataset package and a model are written under the key a run looks
        them up by (:func:`~pitloom.id_registry.import_keys.import_keys`,
        whose ``INFO:`` lines are logged for the elements written), any
        other element under its name; none moves an id another key of its
        type holds.

        Raises:
            pitloom.messages.CodedTypeError: *sbom_path* is not a path
                (``option-invalid``).
            pitloom.messages.CodedFileNotFoundError: *sbom_path* is empty,
                not there or not a regular file (``input-not-found``).
            pitloom.messages.CodedValueError: the SBOM is refused (see
                :func:`~pitloom.id_registry._sbom_read.read_sbom_objects`).
        """
        require_path_argument(sbom_path, "sbom_path")
        refuse_empty_input(sbom_path, "SBOM file")
        sbom_path = _path_argument(sbom_path, "sbom_path")
        sorted_objects = read_sbom_objects(sbom_path)
        self._reserve_held()
        if not self.elements:
            namespace = document_id(sorted_objects)
            if namespace is not None:
                self._adopt_namespace(namespace, sbom_path)
        plan = import_keys(self, sorted_objects)
        skipped = _harvest_elements(self, sorted_objects, imported=True, keys=plan.keys)
        report_imported(self, plan)
        return skipped

    def _adopt_namespace(self, namespace: str, sbom_path: Path) -> None:
        """Take *namespace*, the SBOM *sbom_path*'s, as this registry's, if
        it can be one; else one ``sbom-invalid`` ``WARNING:``."""
        problem = namespace_problem(namespace)
        if problem is None:
            self.namespace = namespace
            return
        emit(
            log,
            SBOM_INVALID,
            logging.WARNING,
            line=SBOM_NAMESPACE_LINE,
            file=sbom_path,
            namespace=namespace,
            namespace_problem=problem,
        )

    def harvest(
        self,
        object_set: spdx3.SHACLObjectSet,
        keys: RecordedKeys | None = None,
        hashes: RecordedHashes | None = None,
    ) -> tuple[int, bool]:
        """A run's auto-harvest: every named element in *object_set*, each
        under the key *keys* (spdxId -> (compact type, key), what the run's
        lookups recorded) holds for it when of its type, else its type and
        name (see :func:`~pitloom.id_registry._harvest._harvest_elements`).
        A file in *hashes* (spdxId -> SHA-256: a Git LFS pointer's ``oid``)
        records that hash, not the one its element states.

        Returns ``(new_ids, changed)``: *new_ids* counts the distinct
        spdxIds new to the registry under keys new to it too (a replaced or
        moved id is an update); *changed* says whether anything changed, an
        id counter included: what a caller gates a ``save()`` on.
        """
        self._reserve_held()
        before, counters = dict(self.elements), dict(self.id_counters)
        _harvest_elements(
            self,
            _sorted_by_spdx_id(object_set),
            imported=False,
            keys=keys,
            hashes=hashes,
        )
        changed = self.elements != before or self.id_counters != counters
        return added_ids(before, self.elements), changed

    def save(self, path: str | os.PathLike[str] | None = None) -> None:
        """Write this registry as JSON to *path* (default: :attr:`path`).

        With no :attr:`project_root` yet, the registry file's directory
        becomes the project root. Raises ``ValueError`` when the project
        root cannot be stored relative to the path.

        Raises:
            pitloom.messages.CodedValueError: neither *path* nor
                :attr:`path` is given (``registry-file-missing``); *path* (else
                :attr:`path`) is given as empty (``option-invalid``,
                ``non-empty``), which :class:`pathlib.Path` would read as
                the current directory; or it is relative and the current
                directory is gone (``file-unreadable``, ``DIR=.``).
            pitloom.messages.CodedTypeError: *path* is not a path
                (``option-invalid``).
            pitloom.messages.CodedOSError: the system refused the write
                (``file-unwritable``, naming *path* as given).
        """
        given = self.path if path is None else path
        if given is None:
            raise CodedValueError(REGISTRY_FILE_MISSING, line=SAVE_PATH_MISSING_LINE)
        target = _path_argument(given, "path")
        where = absolute_path(target)  # a gone cwd is DIR=., not a failed write
        root = (
            self.project_root if self.project_root is not None else registry_dir(where)
        )
        self._reserve_held()
        write_registry_file(
            target, self.namespace, self.elements, root, self.id_counters
        )
        self.path = target
        self.project_root = root
        self._on_disk = dict(self.elements)
        self._on_disk_namespace = self.namespace

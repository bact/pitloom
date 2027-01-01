# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``credentials-unsafe`` family: a value Pitloom would persist is never
rewritten. A URL-typed value of the SBOM that holds a credential is
``credentials-unsafe/written`` in the ``warn`` mode, the default: the SBOM
states it as written (``WARNING``); ``credentials-unsafe/refused`` in the
``refuse`` mode: no SBOM is written (``ERROR``).
``credentials-unsafe/accepted``: the user accepted such a value by its
fingerprint, and the SBOM states it as written (``WARNING``);
``credentials-unsafe``: a value that may be one only (a ``code`` parameter,
an ``ssh`` user name), stated as written (``WARNING``);
``credentials-unsafe/masked``: such a parameter whose value the SBOM
states masked (``INFO``).
``credentials-unsafe/conflict-masked``: a value of a conflict record, its
credential masked there in either mode (``WARNING``).
``credentials-unsafe/registry``: an ID registry key, namespace or file entry
holds one, so it is refused (``ERROR``), kept with a ``WARNING`` (a key or
file entry in the ``warn`` mode) or the element skipped (``WARNING``).

See also: :mod:`pitloom.messages.url_credentials` (the helpers every site
says them through), :mod:`pitloom.messages._url_credentials_git` (the
family's Git variants) and
:func:`pitloom.core.url_masking.find_url_credentials` (what is found).
"""

from __future__ import annotations

from typing import Final

from pitloom.core.namespace_problems import NAMESPACE_CREDENTIALS
from pitloom.messages._archive_members import NAMED_MEMBERS
from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.25.0"
#: The lines that count the file names past the ones named.
_SINCE_MORE: Final = "0.26.1"
#: The phrase of each refusal of a stored value, a namespace refusal's too
#: (what :func:`pitloom.core.url_masking.find_url_credentials` refuses).
_REFUSED: Final = NAMESPACE_CREDENTIALS
#: The option that accepts a value that holds a credential by its
#: fingerprint, and the one that turns the ``refuse`` mode on. A line names
#: each as a value, so a module that defines the option does not hold the
#: line's text.
ACCEPT_OPTION: Final = "--accept-url-credential"
REFUSE_OPTION: Final = "--refuse-url-credentials"

#: A registry key the registry would store as written.
KEY_LINE: Final = Line(
    level="ERROR",
    template=f"URL=%(url)s: {_REFUSED}; an ID registry key is stored as "
    "written, so it is refused",
)
#: A document namespace the registry would store as written.
NAMESPACE_CREDENTIALS_LINE: Final = Line(
    level="ERROR",
    template=f"URL=%(url)s: {_REFUSED}; an ID registry namespace is stored as "
    "written, so it is refused",
)
#: An element whose key or id an import or harvest would store as written.
KEY_SKIPPED_LINE: Final = Line(
    level="WARNING",
    template=f"URL=%(url)s: {_REFUSED}; the ID registry stores an element's key "
    "and id as written, so the element is skipped",
)
#: A registry file's entry whose key or id holds one: the file is not loaded.
REGISTRY_FILE_REFUSED_LINE: Final = Line(
    level="ERROR",
    template=f"URL=%(url)s: {_REFUSED}; ID registry file %(path)s is not "
    "loaded; remove the entry",
)
#: The same in the ``warn`` mode: the file is loaded as it is.
REGISTRY_FILE_KEPT_LINE: Final = Line(
    level="WARNING",
    template=f"URL=%(url)s: {_REFUSED}; ID registry file %(path)s is loaded "
    "as it is; remove the entry",
)
#: A registry key given in the ``warn`` mode: stored as written.
KEY_KEPT_LINE: Final = Line(
    level="WARNING",
    template=f"URL=%(url)s: {_REFUSED}; the ID registry stores the key as written",
)
#: A value the SBOM states as written that may be a credential only.
WEAK_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: holds a code, session, ticket, sid, otp or other "
    "_key parameter or an ssh user name; the SBOM states it as written",
)
#: The same, its every such value masked (``***``) in what the SBOM states.
MASKED_LINE: Final = Line(
    level="INFO",
    template="URL=%(url)s: holds a code, session, ticket, sid, otp or other "
    "_key parameter; the SBOM states its value masked",
)
#: A value of a conflict record, stated masked.
CONFLICT_MASKED_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: holds a credential that a conflict record holds; "
    "the SBOM states it masked; remove it from the source",
)
#: The same, where the record alone is masked: another field of the SBOM (the
#: text of a licence declared) states it as its source does.
CONFLICT_WRITTEN_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: holds a credential that a conflict record holds; "
    "the record states it masked, another field of the SBOM as written; "
    "remove it from the source",
)
#: The ``[tool.pitloom]`` key that accepts a value by its fingerprint, as the
#: Hatchling hook's refusal names it.
ACCEPT_SETTING: Final = "accept-url-credentials"
#: The ``[tool.pitloom]`` key that sets the mode, as the Hatchling hook's
#: warning names it.
MODE_SETTING: Final = "url-credentials"
#: The start of each refusal of one URL value of the SBOM: the value, the
#: element and field that hold it, and its fingerprint.
_REFUSED_HEAD: Final = (
    "URL=%(url)s: holds a credential (%(element)s %(pointer)s, %(fingerprint)s); "
    "remove it from the source, or accept this value "
)
#: One URL value of the SBOM that holds a credential, on the command line:
#: accepted with :data:`ACCEPT_OPTION`.
REFUSED_LINE: Final = Line(
    level="ERROR",
    template=f"{_REFUSED_HEAD}with %(option)s %(fingerprint)s",
)
#: The same in the Hatchling build hook, which reads ``pyproject.toml`` only:
#: accepted with :data:`ACCEPT_SETTING`.
REFUSED_CONFIG_LINE: Final = Line(
    level="ERROR",
    template=f"{_REFUSED_HEAD}by listing it in [tool.pitloom] %(setting)s",
)
#: The same from the library (``loom.Run`` too): accepted by the
#: ``credentials`` argument.
REFUSED_LIBRARY_LINE: Final = Line(
    level="ERROR",
    template=f"{_REFUSED_HEAD}with credentials=CredentialPolicy("
    'accepted=["%(fingerprint)s"])',
)
#: The same from ``embed_wheel_sbom()``, which takes the policy as a
#: ``ConfigOverrides`` field.
REFUSED_OVERRIDES_LINE: Final = Line(
    level="ERROR",
    template=f"{_REFUSED_HEAD}with ConfigOverrides.credentials=CredentialPolicy("
    'accepted=["%(fingerprint)s"])',
)
#: The names of files past the ones a line each names, in each mode.
WRITTEN_MORE_LINE: Final = Line(
    level="WARNING",
    template="file names that hold a credential: %(more)s more; the SBOM states "
    "each as written",
    since=_SINCE_MORE,
)
REFUSED_MORE_LINE: Final = Line(
    level="ERROR",
    template="file names that hold a credential: %(more)s more; none accepted",
    since=_SINCE_MORE,
)
#: The closing refusal, naming no URL.
REFUSED_COUNT_LINE: Final = Line(
    level="ERROR",
    template="%(number)s URL value(s) in the SBOM hold credentials; the SBOM is "
    "refused",
)
#: A value accepted by its fingerprint.
ACCEPTED_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: holds a credential that %(fingerprint)s accepts; "
    "the SBOM states it as written",
)
#: The start of each warning, in the ``warn`` mode, of one URL value of the
#: SBOM written with its credential: as a refusal's head, then what was done.
_WRITTEN_HEAD: Final = (
    "URL=%(url)s: holds a credential (%(element)s %(pointer)s, %(fingerprint)s); "
    "the SBOM states it as written; remove it from the source, or refuse such "
    "values "
)
#: One URL value written with its credential, on the command line: refused
#: with :data:`REFUSE_OPTION`.
WRITTEN_LINE: Final = Line(
    level="WARNING",
    template=f"{_WRITTEN_HEAD}with %(option)s",
)
#: The same in the Hatchling build hook: refused with :data:`MODE_SETTING`.
WRITTEN_CONFIG_LINE: Final = Line(
    level="WARNING",
    template=f'{_WRITTEN_HEAD}with [tool.pitloom] %(setting)s = "refuse"',
)
#: The same from the library: refused by the ``credentials`` argument.
WRITTEN_LIBRARY_LINE: Final = Line(
    level="WARNING",
    template=f"{_WRITTEN_HEAD}with credentials=CredentialPolicy(refuse=True)",
)
#: The same from ``embed_wheel_sbom()``: the ``ConfigOverrides`` field.
WRITTEN_OVERRIDES_LINE: Final = Line(
    level="WARNING",
    template=f"{_WRITTEN_HEAD}with ConfigOverrides.credentials="
    "CredentialPolicy(refuse=True)",
)
CREDENTIALS_UNSAFE: Final = Message(
    code="credentials-unsafe",
    condition="unsafe",
    lines=(WEAK_LINE,),
    summary="A URL-typed value the SBOM states (a project URL, a download "
    "location; a dependency's direct URL is not stated) holds what may be a credential "
    "only: a query parameter named code, session, ticket, sid or otp, "
    "another whose name ends in _key, or a user name alone on an ssh or git "
    "URL (git@). Pitloom masks the value of code and model_key in a URL, a "
    "name or a version (credentials-unsafe/masked) and rewrites nothing "
    "else, so this line tells of one in free text (a description, a licence "
    "text, model metadata that is not one URL, a name or a version), in an id "
    "Pitloom did not make, or beside another credential, "
    "and of every other such parameter: "
    "one that holds a credential is warned of (credentials-unsafe/written) or, in the "
    "refuse mode, refused (credentials-unsafe/refused) unless the user "
    "accepts that value by its fingerprint; one that may be a credential "
    "only, common in example and OAuth URLs, is warned of in either mode.",
    did="Did not refuse the value: the SBOM is written with it as written, "
    "unless another value is refused (credentials-unsafe/refused), which "
    "refuses the whole SBOM; said once per address of each SBOM, shown "
    "masked. The value is not removed.",
    effect="none",
    actor="user",
    advice="Tell the user which value, as the line shows it, and that the "
    "SBOM states it as written. They check that the parameter or the ssh "
    "user name is no credential; if it is one, they remove it from the "
    "source and generate again, and rotate it, since a credential in a "
    "project's files is also in its history. "
    f"Do not edit their files; {ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

CREDENTIALS_UNSAFE_MASKED: Final = Message(
    code="credentials-unsafe/masked",
    condition="unsafe",
    lines=(MASKED_LINE,),
    summary="A URL, a name or a version the SBOM states holds a parameter "
    "named code, session, ticket, sid or otp, or another whose name ends "
    "in _key, that may be a credential only, and the value of each such "
    "parameter is masked (***) in what the SBOM states, and no other "
    "string of the SBOM (a description, a name, a statement's text), "
    "searched as literal text, states that address with a value there: "
    "Pitloom masks the value of code and model_key unless the text holds "
    "another credential, or a source wrote *** itself.",
    did="Wrote the SBOM with the parameter's value masked; said once per "
    "address of each SBOM. The value read stays in its source.",
    effect="none",
    actor="none",
    advice="Nothing to do for the SBOM: it does not carry the value. If "
    "the parameter is a credential, it is still in the source (a model "
    "card, a model file's metadata) and its history.",
    subject_key="URL",
    since="0.26.0",
)

CREDENTIALS_UNSAFE_CONFLICT_MASKED: Final = Message(
    code="credentials-unsafe/conflict-masked",
    condition="unsafe",
    lines=(CONFLICT_MASKED_LINE, CONFLICT_WRITTEN_LINE),
    summary="A conflict record of the SBOM (two sources stating a field "
    "differently) holds a value with a credential: a user name or password in "
    "a URL, a query parameter named like a secret, an access token or an "
    "HTTP credential. Every value of a conflict record is written with its "
    "credential masked (***), in either url-credentials mode, and so is "
    "that credential wherever else it stands in the SBOM; an id is never "
    "changed. A record of a licence that "
    "Pitloom adds only to report changes no licence of the SBOM: a "
    "credential in a licence text is masked in that record alone, and the "
    "line says where another field states it as written. "
    "The values are compared as the sources state them.",
    did="Wrote the SBOM with the credential masked; said once per value of "
    "each SBOM, shown masked. In the refuse mode, a URL value with a "
    "credential, or a value with an access token, not accepted still refuses the SBOM "
    "(credentials-unsafe/refused).",
    effect="none",
    actor="user",
    advice="Tell the user which value, as the line shows it. Where the line "
    "says another field states it as written, the "
    "SBOM carries it: they remove it from the source and generate the "
    "SBOM again. Otherwise the SBOM does "
    "not carry the credential. Either way it is in the "
    "project's files and their history, so they should consider it exposed, "
    "rotate it and remove it from the source. "
    f"Do not edit their files; {ASK_FIRST}",
    subject_key="URL",
    since="0.26.0",
)

CREDENTIALS_UNSAFE_REGISTRY: Final = Message(
    code="credentials-unsafe/registry",
    condition="unsafe",
    lines=(
        KEY_LINE,
        NAMESPACE_CREDENTIALS_LINE,
        KEY_SKIPPED_LINE,
        REGISTRY_FILE_REFUSED_LINE,
        REGISTRY_FILE_KEPT_LINE,
        KEY_KEPT_LINE,
        # Said again when a run re-reads its ID registry file to save.
        Line(level="WARNING", template=REGISTRY_FILE_REFUSED_LINE.template),
    ),
    summary="A key or namespace given to the ID registry (an external "
    "reference URL), or the key or id of an SBOM element it would record, "
    "holds a user name or password, a query parameter named like a secret "
    "or an access token (also percent-encoded in a PURL qualifier), or a "
    "query nested too deeply to read (a value with more than 16 ?) or a PURL "
    "qualifier encoded too deeply to read (still encoded after five "
    "decodes). The registry file stores a key, an id and its namespace as "
    "written. A key given (register, 'loom id generate -e') and a registry "
    "file's entry follow the run's url-credentials mode; a namespace is "
    "refused in either mode.",
    did="In the refuse mode, refused the key and stored nothing (error), or "
    "did not load a registry file with an entry holding one, left it as it "
    "is and stopped the run (error naming the file). In the warn mode, the "
    "default, stored the key as written, or loaded the file as it is "
    "(warning). A namespace holding one is refused in either mode (error). "
    "An SBOM element whose key or id holds one is left out of the registry "
    "in either mode, and the rest written (warning). A run whose SBOM is "
    "already built that reads the file again to save, in the refuse mode, "
    "says the refusal as a warning: nothing is saved and the SBOM stands.",
    effect="thinner",
    actor="user",
    advice="Tell the user which value, as the line shows it. For an error, "
    "they give the value without the credential and run again; a credential "
    "typed on a command line is exposed in their shell history. For a "
    "warning, the value came from an SBOM ('loom id import'), the run's own "
    "data or their registry file: that element has no stable id (a new one "
    "is minted next run), and a credential in a shared SBOM, a project's "
    "files or a committed registry file is exposed, in its history too. "
    "For a line naming an ID registry file, they remove that entry from "
    "the file themselves and run again. A key the registry stores as "
    "written is in the registry file, and in its history once committed. "
    "Either way they should rotate it. Do "
    f"not edit their registry file; {ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

CREDENTIALS_UNSAFE_WRITTEN: Final = Message(
    code="credentials-unsafe/written",
    condition="unsafe",
    lines=(
        WRITTEN_LINE,
        WRITTEN_CONFIG_LINE,
        WRITTEN_LIBRARY_LINE,
        WRITTEN_OVERRIDES_LINE,
        WRITTEN_MORE_LINE,
    ),
    summary="A URL-typed value the SBOM states (a download location, a PURL, "
    "an external reference's locator; a dependency's direct URL is not "
    "stated) holds a "
    "user name or password, a query parameter named like a secret, an "
    "access token's shape (in any string of the SBOM: a name, a description "
    "or a licence text too), an "
    "scp-style address with a password, or a "
    "query nested or encoded too deeply to read, and the run is in the warn "
    "mode, the default (Pitloom runs in CI and build hooks and does not "
    "fail them by default). Each such value is one line naming the element "
    "and field that hold it and its fingerprint, and how the surface that "
    "ran turns the refuse mode on: the command line's "
    "--refuse-url-credentials, the build hook's [tool.pitloom] "
    "url-credentials, or the library's credentials argument "
    "(ConfigOverrides.credentials for embed_wheel_sbom()).",
    did="Wrote the SBOM with the value as written: the command exits 0, the "
    "build hook does not fail the build, and the library returns. Said once "
    "per value of each SBOM, shown masked; of the names of files and "
    f"directories, named the first {NAMED_MEMBERS}, then counted the rest "
    "(once those named are accepted or gone, a run names the next). "
    "Nothing is removed or rewritten.",
    effect="none",
    actor="user",
    advice="Tell the user which value, as the line shows it, and where it "
    "is, and that the SBOM now carries the credential: anyone who reads the "
    "SBOM reads it, and it is also in the project's files and their history, "
    "so they should consider it exposed, rotate it and remove it from the "
    "source, then generate again. The line names the SBOM's field, not the "
    "source's: a project's software_downloadLocation or software_homePage usually "
    "comes from its [project.urls] (or the url of setup.cfg or setup.py), a "
    "dependency's from that package's own metadata, which its maintainers "
    "correct. Offer to turn on url-credentials = "
    '"refuse" in [tool.pitloom] (--refuse-url-credentials on the command '
    "line, url-credentials: refuse on the GitHub Action) so that CI refuses "
    "such an SBOM from then on. Only once they "
    "have confirmed that one value is no secret (an example URL in a "
    "README) do they accept that value alone by its fingerprint "
    "(--accept-url-credential, accept-url-credentials in [tool.pitloom], the "
    "GitHub Action's accept-url-credentials input), "
    f"which quiets this line. Do not edit their files; {ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

CREDENTIALS_UNSAFE_REFUSED: Final = Message(
    code="credentials-unsafe/refused",
    condition="unsafe",
    lines=(
        REFUSED_LINE,
        REFUSED_CONFIG_LINE,
        REFUSED_LIBRARY_LINE,
        REFUSED_OVERRIDES_LINE,
        REFUSED_COUNT_LINE,
        REFUSED_MORE_LINE,
    ),
    summary="A URL-typed value the SBOM would state (a download location, a "
    "PURL, an external reference's locator; a dependency's direct URL is "
    "not stated) "
    "holds a user name or password, a query parameter named like a secret, "
    "an access token's shape (in any string of the SBOM: a name, a "
    "description or a licence text too), an "
    "scp-style address with a password, or a "
    "query nested or encoded too deeply to read, and the run is in the "
    'refuse mode (url-credentials = "refuse" in [tool.pitloom], '
    "--refuse-url-credentials, the library's CredentialPolicy(refuse=True)). "
    "An SBOM can be published, so it must not carry one. Each such value "
    "is one line naming the element and field that hold it and its "
    "fingerprint; the last line "
    "counts them and names no URL. Each line says how the surface that ran "
    "accepts the value: the command line's option, the build hook's "
    "[tool.pitloom] list, or the library's credentials argument "
    "(ConfigOverrides.credentials for embed_wheel_sbom()).",
    did="Wrote no SBOM: the command exits 1 (the Action step fails), the "
    "build hook fails the build, and the library raises ValueError carrying "
    "the code; 'embed-wheel --sbom' embeds nothing and leaves the wheel as "
    "it is, and loom.Run writes no fragment. Of the names of files and "
    f"directories, named the first {NAMED_MEMBERS}, then counted the rest "
    "(once those named are accepted or gone, a run names the next). "
    "Nothing is removed or rewritten.",
    effect="not-written",
    actor="user",
    advice="Tell the user which value, as the line shows it, and where it "
    "is. First they remove the credential from the source and generate "
    "again; a credential in a project's files is also in its history, so "
    "they should consider it exposed and rotate it. Only once they have "
    "confirmed that one value is no secret (an example URL in a README) do "
    "they accept that value alone, the way the line gives with its "
    "fingerprint: --accept-url-credential, accept-url-credentials in "
    "[tool.pitloom] (also for the command line), the GitHub Action's "
    "accept-url-credentials input, or the library's credentials argument "
    "(ConfigOverrides.credentials for embed_wheel_sbom()). "
    "Do not suggest turning the refuse mode off to "
    f"get past it. Do not edit their files; {ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

CREDENTIALS_UNSAFE_ACCEPTED: Final = Message(
    code="credentials-unsafe/accepted",
    condition="unsafe",
    lines=(ACCEPTED_LINE,),
    summary="A URL-typed value the SBOM states holds what reads as a "
    "credential, and the user accepted it by its fingerprint "
    "(--accept-url-credential, accept-url-credentials in [tool.pitloom], the "
    "library's CredentialPolicy(accepted=...)), in either mode.",
    did="Did not refuse the value: the SBOM is written with it as written, "
    "unless another value is refused (credentials-unsafe/refused), which "
    "refuses the whole SBOM; said once per value of each SBOM, shown masked.",
    effect="none",
    actor="user",
    advice="Tell the user which value the SBOM states as written, as the "
    "line shows it, and that anyone who reads the SBOM reads it too. If it "
    "is a real credential, they remove it from the source, rotate it and "
    "drop the acceptance. Do not edit their files or configuration; "
    f"{ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

ENTRIES: Final = (
    CREDENTIALS_UNSAFE,
    CREDENTIALS_UNSAFE_CONFLICT_MASKED,
    CREDENTIALS_UNSAFE_MASKED,
    CREDENTIALS_UNSAFE_REGISTRY,
    CREDENTIALS_UNSAFE_WRITTEN,
    CREDENTIALS_UNSAFE_REFUSED,
    CREDENTIALS_UNSAFE_ACCEPTED,
)

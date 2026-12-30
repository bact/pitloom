# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conditions every remote route shares (a Git URL, a PyPI URL, a
Hugging Face repository): a request that failed, was denied, timed out, was sent
somewhere Pitloom does not fetch from or could not be saved, and offline
mode, which forbids the fetch (a Hugging Face Hub API request too); a
dependency's authors file, fetched from github.com or gitlab.com, shares the
first four; and
``huggingface_hub``'s ``HF_ENDPOINT``, the Hub a Hugging Face file is asked
of. One family per condition; each route keeps its own line where its
subject or action differs. ``ERROR`` stops the read (Git, PyPI); ``WARNING``
leaves one Hugging Face file, one authors file, or what one Hub API request
states, out.

See also: :mod:`pitloom.messages._pypi` (the PyPI route's own conditions),
:mod:`pitloom.messages._hub` (the Hugging Face Hub's own),
:mod:`pitloom.messages._over_cap` (``over-cap``, the download cap's family),
:mod:`pitloom.extract.remote._http_errors` (the HTTP client's errors) and
:mod:`pitloom.extract.remote._git_run` (git's).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.24.0"
#: The release that first prints a line reworded after its code shipped.
_NEW_LINE_SINCE: Final = "0.25.0"

#: A redirect that is not followed.
REDIRECT_REFUSED_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: redirects to %(target)s; not followed (%(why)s)",
)
#: A redirect of a Hugging Face file, an authors file or a Git URL, that is
#: not followed.
REDIRECT_REFUSED_WARNING_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: redirects to %(target)s; not followed (%(why)s); "
    "%(outcome)s",
)
#: A redirect to ftp, of a URL whose HTTP client follows redirects itself:
#: a Croissant document's, or a dependency's record.
REDIRECT_UNREAD_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: redirects to %(target)s; nothing read from it (only "
    "http and https are read)",
    since="0.26.0",
)
REDIRECT_UNREAD_WARNING_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: redirects to %(target)s; nothing read from it (only "
    "http and https are read); the dependency's PyPI record not used",
    since="0.26.0",
)
#: What a Git URL fetch does after a redirect it does not follow, as a
#: ``url-unsafe`` warning's outcome says it.
GIT_REDIRECT_OUTCOME: Final = "the URL itself asked of git"
#: More redirects than Pitloom follows.
TOO_MANY_REDIRECTS_LINE: Final = Line(
    level="ERROR", template="URL=%(url)s: more than %(number)s redirects; not followed"
)
#: More redirects of a Hugging Face file, or an authors file, than Pitloom
#: follows.
TOO_MANY_REDIRECTS_WARNING_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: more than %(number)s redirects; %(outcome)s",
)
#: A file's download URL is on a host Pitloom does not fetch from.
FILE_HOST_REFUSED_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: download URL %(target)s is not on %(hosts)s; not fetched",
)

#: An ``HF_ENDPOINT`` nothing is asked of: no file, no API request.
ENDPOINT_REFUSED_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: HF_ENDPOINT not used (%(why)s); nothing asked of the Hub",
)
#: The Hub ``HF_ENDPOINT`` names, which Hugging Face files are fetched from.
ENDPOINT_LINE: Final = Line(
    level="INFO",
    template="URL=%(url)s: the Hub HF_ENDPOINT names; Hugging Face files "
    "are fetched from it",
)

#: A redirect or download URL Pitloom does not follow or fetch.
URL_REFUSED: Final = Message(
    code="url-unsafe",
    condition="unsafe",
    lines=(
        REDIRECT_REFUSED_LINE,
        TOO_MANY_REDIRECTS_LINE,
        FILE_HOST_REFUSED_LINE,
        REDIRECT_REFUSED_WARNING_LINE,
        TOO_MANY_REDIRECTS_WARNING_LINE,
        REDIRECT_UNREAD_LINE,
        REDIRECT_UNREAD_WARNING_LINE,
    ),
    summary="Pitloom would have to send a request somewhere it does not: a "
    "redirect to a URL that is not https or not on a host it reads PyPI or "
    "a Hugging Face file from, a Git URL's redirect to a URL that is not "
    "http or https, not a repository's or not valid (no host, a host that is "
    "not a plain host name, an invalid port) or on a PyPI host, a "
    "redirect of a dependency's authors file "
    "that leaves the file (the sign-in page of a private GitLab project), "
    "a Croissant document's or a dependency's PyPI record's redirect to ftp, "
    "more redirects than it follows, or a file whose download URL PyPI gives "
    "on another host.",
    did="Did not follow the redirect or fetch the file, and wrote no SBOM "
    "(the error: git.too-many-redirects for a Git URL); for a Hugging Face "
    "file, left that file out and read the rest (the warning); for an "
    "authors file, kept no text of it and wrote a sentence naming the file "
    "as the dependency's attribution text (the warning); for a Git "
    "URL's redirect, ran git on the URL as given, which follows no redirect "
    "(the warning); for a redirect to ftp, read nothing of the answer, "
    "though the ftp address was asked, and raised the error (a Croissant "
    "document) or wrote the SBOM without the record (a dependency; the "
    "warning).",
    effect="not-written",
    actor="user",
    advice="Tell the user which URL was not followed and why, as the line "
    "says. A mirror or proxy that redirects is not supported; they may "
    "download the file themselves and run Pitloom on it. Do not fetch the "
    f"target for them; {ASK_FIRST}",
    since=_SINCE,
)

#: An ``HF_ENDPOINT`` Hugging Face files are not fetched from.
ENDPOINT_REFUSED: Final = Message(
    code="url-unsafe/hf-endpoint",
    condition="unsafe",
    lines=(ENDPOINT_REFUSED_LINE,),
    summary="huggingface_hub's HF_ENDPOINT names a Hub that is not an https "
    "URL, or one holding user information, a query or a fragment. The "
    "Hugging Face token must not be sent over plain http.",
    did="Sent no request to the Hub (huggingface_hub would send the token to "
    "the same endpoint): no file of the Hugging Face repository (config.json, "
    "the card, a licence file), no model_info() or dataset_info(). The "
    "model keeps its id and Hub URL only; the SBOM lacks "
    "everything else the Hub states.",
    effect="thinner",
    actor="user",
    advice="Tell the user HF_ENDPOINT is not used, and why, as the "
    "line says. They set it to an https URL without credentials, or unset it "
    "for https://huggingface.co, and run again. Do not change it for them; "
    f"{ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

#: Hugging Face files fetched from the Hub ``HF_ENDPOINT`` names.
ENDPOINT_MOVED: Final = Message(
    code="url-moved/hf-endpoint",
    condition="moved",
    lines=(ENDPOINT_LINE,),
    summary="huggingface_hub's HF_ENDPOINT names a Hub other than "
    "https://huggingface.co (a mirror, a private Hub). Not said offline "
    "(HF_HUB_OFFLINE), when nothing is fetched.",
    did="Fetched the Hugging Face files from it, the token sent to it only.",
    effect="none",
    actor="none",
    advice="nothing to do: the line names where the files came from.",
    subject_key="URL",
    since=_SINCE,
)

#: A request that failed.
DOWNLOAD_FAILED_LINE: Final = Line(
    level="ERROR", template="URL=%(url)s: %(failure)s; not read"
)
#: A request for a Hugging Face file, or an authors file, that failed.
DOWNLOAD_FAILED_WARNING_LINE: Final = Line(
    level="WARNING", template="URL=%(url)s: %(failure)s; %(outcome)s"
)
#: git could not reach the repository.
GIT_NETWORK_FAILED_LINE: Final = Line(
    level="ERROR", template="git %(command)s failed: %(error)s; nothing fetched"
)

#: The host of authors files is asked for no other in this run.
AUTHORS_NO_ANSWER_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: no answer to %(limit)s requests; stopped asking, "
    "authors files not read: %(number)s",
    since="0.26.0",
)

#: A request to a remote source that failed.
DOWNLOAD_FAILED: Final = Message(
    code="download-network-failed",
    condition="network-failed",
    lines=(
        DOWNLOAD_FAILED_LINE,
        GIT_NETWORK_FAILED_LINE,
        DOWNLOAD_FAILED_WARNING_LINE,
        AUTHORS_NO_ANSWER_LINE,
    ),
    summary="A request to a remote source failed. PyPI, a Hugging Face "
    "file: an HTTP status other than 404 (a 401 or 403 of the host is "
    "access-denied; a 404 of a file PyPI itself lists counts here), a "
    "refused or reset connection, a proxy that refuses to "
    "connect to the host (its own 403 is in the line), "
    "a name that did not resolve, or an answer cut short. A Croissant "
    "document a library caller names by URL (read_croissant): the same, any "
    "HTTP error status but 401 and 403, a 404 included. A dependency's authors file "
    "(github.com, gitlab.com): the same as a Hugging Face file, or an HTML "
    "page answered in its place. The "
    "Hugging Face Hub API "
    "(model_info(), dataset_info()): any other HTTP error status, or a connection "
    "that failed; for a dataset, a repository that does not exist "
    "or is private included (for the model a run reads, that is "
    "input-not-found/hub, an error). Git: git could not reach "
    "the repository (a name that did not resolve, a refused, reset or "
    "timed-out connection, a TLS failure, an HTTP 5xx answer); a git failure "
    "with any other cause is git-repository-unusable.",
    did="Wrote no SBOM (the error: pypi.download-failed, git.clone-failed; "
    "read_croissant raises ValueError carrying the code); "
    "for a Hugging Face file, left that file out and read the rest; for an "
    "authors file, kept no text of it, and after 3 in a row, or 10 in all, "
    "without an answer from a host asked it for no other in the run; for a "
    "Hub API request, recorded none of what it states, as the line's outcome "
    "names, and read the rest (the warning). Where "
    "the line ends in 'no model read', wrote no SBOM: input-not-found/hub follows.",
    effect="not-written",
    actor="user",
    advice="Tell the user the request failed, with the reason the line gives. "
    "They check the network (and the proxy, where the line names one) and run "
    "again. For a dataset the Hub does not find they check its id, or, for a "
    "private one, set HF_TOKEN to a token that can read it. Do not retry in a "
    "loop; "
    f"{ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

#: The host answered, and refused the request: HTTP 401 or 403.
ACCESS_DENIED_LINE: Final = Line(
    level="ERROR", template="URL=%(url)s: access denied: %(failure)s; not read"
)
#: The same for a file or an answer the run goes on without.
ACCESS_DENIED_WARNING_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: access denied: %(failure)s; %(outcome)s",
)

ACCESS_DENIED: Final = Message(
    code="access-denied",
    condition="denied",
    lines=(ACCESS_DENIED_LINE, ACCESS_DENIED_WARNING_LINE),
    summary="A remote host answered and refused the request (HTTP 401 or 403): "
    "the Hugging Face Hub, for a file or the API's answer about a private or "
    "gated repository read without access (without a token it answers so for a "
    "dataset that does not exist, too); PyPI; the host of a dependency's "
    "authors file; or that of a Croissant document a library caller names by "
    "URL (read_croissant). A proxy or firewall that answers in the host's place "
    "can say so too. A model the "
    "Hub hides from this run is input-not-found/hub, and git's own refusal "
    "git-repository-unusable.",
    did="Wrote no SBOM (the error: pypi.access-denied; read_croissant raises "
    "ValueError carrying the code); for a Hugging Face file or API request, or "
    "an authors file, recorded none of what it states, as the line's outcome "
    "names, and read the rest (the warning); the source outcome in the SBOM "
    "says access-denied. Where "
    "the line ends in 'no model read', wrote no SBOM: input-not-found/hub follows.",
    effect="not-written",
    actor="user",
    advice="Tell the user which address refused the run, with the reason the line "
    "gives. For the Hugging Face Hub they check the id of a dataset, ask for "
    "access on the page of a gated repository, set HF_TOKEN to a valid token of "
    "an account that can read it or run 'hf auth login', and run again. A "
    "Croissant document behind a sign-in they download and give as a file. For "
    "another host they check whether a proxy or firewall answered. Do not sign "
    f"in or retry in a loop for them; {ASK_FIRST}",
    subject_key="URL",
    since="0.26.0",
)

#: A request that did not finish in time.
DOWNLOAD_TIMEOUT_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: no complete answer within %(duration)s; not read",
    since=_NEW_LINE_SINCE,
)
#: A request for a Hugging Face file, or an authors file, that did not
#: finish in time.
DOWNLOAD_TIMEOUT_WARNING_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: no complete answer within %(duration)s; %(outcome)s",
    since=_NEW_LINE_SINCE,
)
#: A git call that did not finish in time.
GIT_TIMEOUT_LINE: Final = Line(
    level="ERROR",
    template="git %(command)s did not finish within %(duration)s; stopped",
    since=_NEW_LINE_SINCE,
)

#: A request to a remote source that did not finish in time.
DOWNLOAD_TIMEOUT: Final = Message(
    code="download-timeout",
    condition="timeout",
    lines=(DOWNLOAD_TIMEOUT_LINE, GIT_TIMEOUT_LINE, DOWNLOAD_TIMEOUT_WARNING_LINE),
    summary="A request to PyPI, to the host that serves a file (a Croissant "
    "document a library caller names by URL and a dependency's authors file "
    "included) or to the "
    "Hugging Face Hub (a file, or the API's model_info() or dataset_info()), "
    "or the git calls that fetch a repository, did not finish within the "
    "time Pitloom allows.",
    did="Stopped the request and wrote no SBOM (the error: "
    "pypi.download-timeout, git.timeout; read_croissant raises ValueError "
    "carrying the code); for a Hugging Face file, left that "
    "file out and read the rest; for an authors file, kept no text of it; "
    "for a Hub API request, recorded none of "
    "what it states, as the line's outcome names, and read the rest (the "
    "warning). Where "
    "the line ends in 'no model read', wrote no SBOM: input-not-found/hub follows.",
    effect="not-written",
    actor="user",
    advice="Tell the user the request timed out. They check the network and "
    "run again, or fetch the file or repository themselves and run Pitloom on "
    f"the local copy. Do not retry in a loop; {ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

#: A downloaded file that could not be saved in the temporary directory.
SAVE_FAILED_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: could not be saved in the temporary directory "
    "(%(failure)s); not downloaded",
)
#: A Hugging Face file that could not be saved in the temporary directory.
SAVE_FAILED_WARNING_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: could not be saved in the temporary directory "
    "(%(failure)s); %(outcome)s",
)

#: The temporary directory cannot take a downloaded file.
TEMP_DIR_UNUSABLE: Final = Message(
    code="temp-dir-unusable",
    condition="unusable",
    lines=(SAVE_FAILED_LINE, SAVE_FAILED_WARNING_LINE),
    summary="A file downloaded from PyPI or a Hugging Face repository could "
    "not be written to the temporary directory: the disk is full, the path "
    "is too long (Windows), or the directory cannot be written to.",
    did="Stopped the download and wrote no SBOM (the error: "
    "pypi.save-failed); for a Hugging Face file, left that file out and read "
    "the rest (the warning).",
    effect="not-written",
    actor="user",
    advice="Tell the user the download could not be saved locally, with the "
    "reason the line gives; the network is not the cause. They free disk "
    "space, or set TMPDIR (TEMP on Windows) to a writable directory with a "
    "short path, and run again. Do not change their temporary directory for "
    f"them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: Offline mode forbids the fetch a target needs.
OFFLINE_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: network access is forbidden (offline mode); nothing fetched",
)
#: Offline mode forbids fetching a Hugging Face file.
OFFLINE_WARNING_LINE: Final = Line(
    level="WARNING",
    template="URL=%(url)s: network access is forbidden (offline mode); %(outcome)s",
)

#: A target that must be fetched, in offline mode.
OFFLINE_UNUSABLE: Final = Message(
    code="offline-unusable",
    condition="unusable",
    lines=(OFFLINE_LINE, OFFLINE_WARNING_LINE),
    summary="Offline mode is on and the target must be fetched: a Git URL, "
    "a PyPI URL or a Hugging Face repository. Offline mode is --offline, "
    "the offline key of --config, or offline=True; for a file of a Hugging "
    "Face repository, or the Hub API's model_info() and dataset_info(), also "
    "huggingface_hub's own HF_HUB_OFFLINE.",
    did="Fetched nothing and wrote no SBOM (the error: git.offline, "
    "pypi.offline, huggingface.offline); for a Hugging Face file or Hub API "
    "request under HF_HUB_OFFLINE, left it out, as the line's outcome names, "
    "and read the rest (the warning). Where "
    "the line ends in 'no model read', wrote no SBOM: input-not-found/hub follows.",
    effect="not-written",
    actor="user",
    advice="Tell the user the target must be fetched and offline mode forbids "
    "it. They run again without offline mode (no --offline, offline = false "
    "in the config, HF_HUB_OFFLINE unset), or fetch the repository or file "
    "themselves and run Pitloom on the local copy. Do not turn offline mode "
    f"off for them; {ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

#: A Git URL whose host git would resolve to one its text does not spell,
#: or that is no host name.
GIT_HOST_SPELLING_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: the host is not plain ASCII, is percent-encoded "
    "or holds a character no host name holds (=, !, white space, a leading "
    "-), which git would resolve to a host the URL does not spell or read "
    "as an option; write it in ASCII (an international name in its xn-- "
    "form); nothing fetched",
    since=_NEW_LINE_SINCE,
)

#: A Git URL's host spelled with what a resolver maps to another character.
URL_HOST_SPELLING: Final = Message(
    code="url-unsafe/host-spelling",
    condition="unsafe",
    lines=(GIT_HOST_SPELLING_LINE,),
    summary="A Git URL's host holds a non-ASCII character (a full-width or "
    "ideographic dot, a full-width letter, an international name not in "
    "its xn-- form) or a percent-encoding. git (through curl) maps it to "
    "another host than the URL's text names, past every check that reads "
    "that text (a PyPI host is never cloned). Or it holds a character no "
    "host name holds (=, !, ;, white space, a leading - or .), the shape of "
    "an option or a setting smuggled into git's command line, or is a name "
    "in brackets ([v1.x]), which would lose them and name a DNS host. An "
    "IPv6 zone id ([fe80::1%25eth0]) is refused too.",
    did="Started no git process, fetched nothing and wrote no SBOM (git.url-invalid).",
    effect="not-written",
    actor="user",
    advice="Tell the user the host must be written as it is resolved. They "
    "write it in ASCII, an international domain name in its xn-- "
    f"(punycode) form, and run again. Do not rewrite the URL for them; {ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

ENTRIES: Final = (
    ACCESS_DENIED,
    URL_REFUSED,
    URL_HOST_SPELLING,
    ENDPOINT_REFUSED,
    ENDPOINT_MOVED,
    DOWNLOAD_FAILED,
    DOWNLOAD_TIMEOUT,
    TEMP_DIR_UNUSABLE,
    OFFLINE_UNUSABLE,
)

# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A target given to a command that is not of the kind the command reads
(``target-wrong-format``: a Hugging Face model given to ``loom project``, a
file not named ``.whl`` given as a wheel), and a Hugging Face target that is
neither a Hub URL nor a model id (``hf-url-invalid``). ``ERROR`` only.

See also: :mod:`pitloom.cli.commands.project`,
:mod:`pitloom.core.wheel_dist_info` and
:mod:`pitloom.extract.remote.huggingface`.
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._surface import Twins
from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.25.0"

_HUB_MODEL: Final = "URL=%(url)s: a Hugging Face model, not a project; use "
#: A Hugging Face model URL given to ``loom project`` or a library call that
#: reads a project (the hook reads its own project only).
HUB_MODEL_NOT_PROJECT_LINES: Final = Twins.no_hook(
    cli=Line(level="ERROR", template=f"{_HUB_MODEL}'loom model'"),
    library=Line(level="ERROR", template=f"{_HUB_MODEL}generate_model_sbom()"),
)
#: A Hugging Face model URL given to a Git fetch (``generate_git_sbom()``,
#: ``generate_git_project_sbom()``, ``fetch_git_project()``): read from the
#: Hub, not cloned. The CLI reads such a URL from the Hub, or refuses it
#: first as no project.
HUB_MODEL_NOT_GIT_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: a Hugging Face model, read from the Hub, not "
    "cloned; use generate_model_sbom()",
    since="0.25.2",
)
_NOT_LOCAL: Final = "URL=%(url)s: a Hugging Face model, not a local model file; use "
#: A Hugging Face model given as the local model file to enrich (``loom
#: enrich``, ``enrich_model()``; the hook enriches no model).
HUB_MODEL_NOT_LOCAL_LINES: Final = Twins.no_hook(
    cli=Line(level="ERROR", template=f"{_NOT_LOCAL}'loom model'", since="0.25.2"),
    library=Line(
        level="ERROR", template=f"{_NOT_LOCAL}generate_model_sbom()", since="0.25.2"
    ),
)
#: A file given as a wheel that is not named ``.whl``.
NOT_A_WHEEL_LINE: Final = Line(level="ERROR", template="FILE=%(file)s: not a .whl file")

TARGET_WRONG_FORMAT: Final = Message(
    code="target-wrong-format",
    condition="wrong-format",
    lines=(
        *HUB_MODEL_NOT_PROJECT_LINES.members,
        HUB_MODEL_NOT_GIT_LINE,
        *HUB_MODEL_NOT_LOCAL_LINES.members,
        NOT_A_WHEEL_LINE,
    ),
    summary="The target given is not of the kind the command reads: a Hugging "
    "Face model given to 'loom project', to a Git URL entry point or as the "
    "model file to enrich ('loom enrich', enrich_model), or a "
    "file not named .whl given as a wheel ('loom wheel', 'embed-wheel', "
    "'verify-wheel', 'validate-wheel').",
    did="Read nothing of it: the command exits 1; the library raises "
    "ValueError carrying the code (generate_project_sbom, "
    "generate_git_project_sbom, generate_git_sbom, fetch_git_project and "
    "enrich_model for a Hugging Face model, generate_wheel_sbom for a file not named "
    ".whl).",
    effect="not-written",
    actor="caller",
    advice="The caller may run the command the line names, or give a wheel "
    "file (a built .whl), and run again.",
    since=_SINCE,
)

#: A Hugging Face target that is neither a Hub URL nor a model id.
HF_URL_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: not a valid Hugging Face URL or model ID",
)
#: A Hub URL of one of the site's own pages (``/docs/hub``, ``/models``).
HF_URL_SITE_PAGE_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: a Hugging Face site page, not a model repository",
    since="0.25.2",
)
#: A bare ``owner/name`` whose first part is a Hub repository area
#: (``kernels/gemm``, ``spaces/o``) and no local path has.
HF_ID_RESERVED_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: no such local path, and not a Hugging Face model "
    "ID (the Hub reserves its first part); check the path, or give a Space "
    "or kernel as its Hub URL, huggingface.co/<area>/<owner>/<name>, a "
    "dataset as huggingface.co/datasets/<name> or longer",
    since="0.25.2",
)
#: A bare ``owner/name`` whose first part is one of the site's own pages
#: (``docs/hub``, ``models/x.gguf``) and no local path has: most often a
#: mistyped path.
HF_ID_SITE_PAGE_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: no such local path, and not a Hugging Face model "
    "ID (the Hub reserves its first part); check the path",
    since="0.25.2",
)
#: A Hub URL with a ``.`` or ``..`` path part, which a client collapses to
#: a path its parts do not name.
HF_URL_DOT_SEGMENT_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: a path part decodes to . or ..; give the URL without it",
    since="0.25.2",
)

#: A Hub URL of a one-part model id (``/gpt2``, ``/gpt2/tree/main``):
#: it names no owner.
HF_URL_ONE_PART_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: names no owner; give huggingface.co/<owner>/<name> "
    "(the Hub moved one-part models under an owner, e.g. openai-community/gpt2)",
    since="0.25.2",
)

#: A Hub URL holding a control or format character (invisible when shown).
HF_URL_INVISIBLE_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: holds an invisible or control character; type the "
    "model's address without it",
    since="0.26.0",
)
#: A Hub URL longer than the run record keeps.
HF_URL_LONG_LINE: Final = Line(
    level="ERROR",
    template="URL=%(url)s: longer than %(limit)s characters, its query and "
    "fragment aside; give the model's id",
    since="0.26.0",
)

HF_URL_INVALID: Final = Message(
    code="hf-url-invalid",
    condition="invalid",
    lines=(
        HF_URL_LINE,
        HF_URL_SITE_PAGE_LINE,
        HF_ID_RESERVED_LINE,
        HF_ID_SITE_PAGE_LINE,
        HF_URL_DOT_SEGMENT_LINE,
        HF_URL_ONE_PART_LINE,
        HF_URL_INVISIBLE_LINE,
        HF_URL_LONG_LINE,
    ),
    summary="A Hugging Face target is neither a Hub model URL "
    "(https://huggingface.co/<owner>/<name>) nor a model id (<owner>/<name>), "
    "or a Hub URL of an id no repository can have (/a/b--c), or one of the "
    "site's own pages (/docs/hub, /learn/x, /models), or a bare id whose "
    "first part the Hub reserves (docs/hub, kernels/gemm) where no local "
    "path of that name exists, or a Hub URL with a . or .. path part, or "
    "a Hub URL of a one-part id, which names no owner (/gpt2, "
    "/gpt2/tree/main), or a URL that holds an invisible or control "
    "character or is longer than the run record keeps. A model card's "
    "base_model link of those shapes is still read.",
    did="Read nothing and sent no request: 'loom model', 'loom project' and "
    "'loom generate' exit 1; generate, generate_model_sbom, "
    "generate_project_sbom, generate_git_project_sbom, generate_git_sbom, "
    "fetch_git_project and read_huggingface raise ValueError carrying the code, before "
    "huggingface_hub is imported or any option is settled. An http(s) URL "
    "on huggingface.co or hf.co that is no Space, dataset or kernel is taken "
    "as a model URL, so a malformed one says this, not that a model file is not found.",
    effect="not-written",
    actor="user",
    advice="Tell the user the URL or id was not read, as the line gives it. "
    "They check it (a local path may be mistyped) and run again; a Space, "
    "dataset or kernel is given by its full "
    "https://huggingface.co/<area>/<owner>/<name> URL. Do not guess another "
    f"model and run for them; {ASK_FIRST}",
    subject_key="URL",
    since=_SINCE,
)

ENTRIES: Final = (TARGET_WRONG_FORMAT, HF_URL_INVALID)

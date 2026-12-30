# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One command-line scenario of the release sweep, run as a script by the
tree on ``PYTHONPATH``: ``_rs_cli_driver.py CORPUS SCENARIO EPOCH``.

It makes the inputs in the current folder, runs the ``loom`` commands of the
scenario one after the other up to the first that fails, and exits with the
last status. The document compared is ``sbom.json``, if one is written.

See also: ``_rs_corpus.py`` (the cases).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess  # nosec B404
import sys
import zipfile
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

_OUT = ("-o", "sbom.json")
_WEIGHTS = "aimodels/safetensors/phi-tiny-random.safetensors"
_BASE = "https://example.org/base"
_CARD = """---
license: apache-2.0
datasets:
- roneneldan/TinyStories
base_model: microsoft/phi-1_5
base_model_relation: finetune
---
# Probe model
"""
_LOOM = """from pitloom import loom

with loom.run("sbom.json"):
    loom.set_model("probe-model", path="model.safetensors")
    loom.set_model_hyperparameters({"learning_rate": "0.1"})
    loom.add_dataset("train.txt", croissant="full.json")
"""
_DEMO = """[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "0.1"
"""

_CREATED = re.compile(rb'("created": *")[^"]*')

Steps = list[list[str]]


def _project(**files: str) -> None:
    """A project ``demo`` in ``demo/`` with *files* (``__`` for ``/``)."""
    Path("demo/demo").mkdir(parents=True)
    Path("demo/demo/__init__.py").write_bytes(b"X = 1\n")
    held = {"pyproject.toml": _DEMO, **files}
    for name, text in held.items():
        path = Path("demo", name.replace("__", "/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())


def _wheel(files: dict[str, bytes], meta: str = "") -> str:
    """A wheel of *files*; returns its name."""
    name = "demo-1.0-py3-none-any.whl"
    head = f"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n{meta}"
    held = {
        "demo/__init__.py": b"X = 1\n",
        **files,
        "demo-1.0.dist-info/METADATA": head.encode(),
        "demo-1.0.dist-info/WHEEL": b"Wheel-Version: 1.0\nGenerator: sweep\n"
        b"Root-Is-Purelib: true\nTag: py3-none-any\n",
    }
    held["demo-1.0.dist-info/RECORD"] = "".join(f"{n},,\n" for n in held).encode()
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path, raw in held.items():
            info = zipfile.ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            archive.writestr(info, raw)
    Path(name).write_bytes(buffer.getvalue())
    return name


def _copy_pinned(source: Path, target: Path) -> None:
    """Copy the SBOM *source*, its creation times made the sweep's: a run
    whose SBOM holds another time is refused."""
    raw = source.read_bytes()
    target.write_bytes(_CREATED.sub(rb"\g<1>2026-01-01T00:00:00Z", raw))


def _model_folder(corpus: Path) -> str:
    Path("model").mkdir()
    shutil.copyfile(corpus / _WEIGHTS, "model/model.safetensors")
    for path in sorted((corpus / "aimodels/hf-folder").glob("*.json")):
        shutil.copyfile(path, Path("model", path.name))
    Path("model/README.md").write_bytes(_CARD.encode())
    return "model"


def _fragment(name: str, *elements: dict[str, object]) -> None:
    info = {
        "type": "CreationInfo",
        "@id": "_:c",
        "specVersion": "3.0.1",
        "created": "2026-01-01T00:00:00Z",
        "createdBy": [f"{_BASE}/{name}#Agent"],
    }
    held: list[dict[str, object]] = [
        {"type": "SoftwareAgent", "spdxId": f"{_BASE}/{name}#Agent", "name": "maker"},
        *elements,
    ]
    graph = [info, *({**one, "creationInfo": "_:c"} for one in held)]
    Path("in").mkdir(exist_ok=True)
    context = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
    Path("in", f"{name}.json").write_text(
        json.dumps({"@context": context, "@graph": graph}), encoding="utf-8"
    )


def _conflict_fragments() -> None:
    """Two files that state two fields of one package differently, and two
    ``other`` relationships of the same ends."""
    package = {"type": "software_Package", "spdxId": f"{_BASE}#Package-1"}
    dataset = {"type": "software_Package", "spdxId": f"{_BASE}#Package-2"}
    for name, version, home in (("a", "1.0", "x"), ("b", "2.0", "y")):
        _fragment(
            name,
            {
                **package,
                "name": "one",
                "software_packageVersion": version,
                "software_homePage": f"https://example.org/{home}",
            },
            {**dataset, "name": "two"},
            {
                "type": "Relationship",
                "spdxId": f"{_BASE}/{name}#Relationship-1",
                "from": f"{_BASE}#Package-1",
                "to": [f"{_BASE}#Package-2"],
                "relationshipType": "other",
            },
        )


def _merge_old(which: str) -> Callable[[Path], Steps]:
    def make(corpus: Path) -> Steps:
        Path("in").mkdir()
        for path in sorted((corpus / "old-forms" / which).iterdir()):
            _copy_pinned(path, Path("in", path.name))
        return [["merge", "in", *_OUT]]

    return make


def _enrich(corpus: Path) -> Steps:
    folder = _model_folder(corpus)
    Path("in").mkdir()
    model = f"{folder}/model.safetensors"
    return [
        ["model", model, "--offline", "-o", "in/base.json"],
        ["enrich", model, "--enrich", "-o", "in/enrich.json"],
        ["merge", "in", *_OUT],
    ]


def _model_enriched(corpus: Path) -> Steps:
    return [["model", _model_folder(corpus), "--offline", "--enrich", *_OUT]]


def _generate(corpus: Path) -> Steps:
    return [["generate", _model_folder(corpus), "--offline", *_OUT]]


def _embed(_corpus: Path) -> Steps:
    wheel = _wheel({"demo/data.txt": b"a\n"}, "License-Expression: MIT\n")
    return [
        ["embed-wheel", wheel, "--offline"],
        ["verify-wheel", wheel],
        ["wheel", wheel, "--offline", *_OUT],
    ]


def _own_code(files: dict[str, str]) -> Callable[[Path], Steps]:
    """A project of *files*, its build configuration naming its own code."""

    def make(_corpus: Path) -> Steps:
        _project(**files)
        return [["project", "demo", "--offline", *_OUT]]

    return make


def _credentials(meta: str, *flags: str) -> Callable[[Path], Steps]:
    """A wheel whose METADATA has *meta*, a URL with a made-up password in
    it: a line about it that goes, or a refusal, is a difference."""

    def make(_corpus: Path) -> Steps:
        return [["wheel", _wheel({}, meta), "--offline", *flags, *_OUT]]

    return make


def _libraries(_corpus: Path) -> Steps:
    names = (
        "demo.libs/libz-1a2b3c.so.1",
        "demo.libs/libfoo-1a2b3c.so",
        "demo/libbar.so",
        "demo/_rust.abi3.so",
        "demo/_ext.cpython-313-x86_64-linux-gnu.so",
        "demo/thing.DLL",
    )
    return [["wheel", _wheel(dict.fromkeys(names, b"\0")), "--offline", *_OUT]]


def _wheel_licences(corpus: Path) -> Steps:
    texts = corpus / "license-texts"
    files = {
        "demo-1.0.dist-info/licenses/LICENSE-MIT": (
            texts / "iniconfig-2.3.0-LICENSE"
        ).read_bytes(),
        "demo-1.0.dist-info/licenses/FONT-LICENSE.txt": (
            texts / "setuptools-84.2.1-LICENSE"
        ).read_bytes(),
    }
    meta = "License-File: LICENSE-MIT\nLicense-File: FONT-LICENSE.txt\n"
    return [["wheel", _wheel(files, meta), "--offline", *_OUT]]


def _licences(files: dict[str, str], table: str = "") -> Callable[[Path], Steps]:
    """A project with licence *files*: name -> a fixture text, or the text."""

    def make(corpus: Path) -> Steps:
        texts = corpus / "license-texts"
        held = {
            name: (texts / text).read_text(encoding="utf-8")
            if (texts / text).is_file()
            else text
            for name, text in files.items()
        }
        _project(**{"pyproject.toml": _DEMO + table, **held})
        return [["project", "demo", "--offline", *_OUT]]

    return make


def _config(table: str, *flags: str) -> Callable[[Path], Steps]:
    def make(_corpus: Path) -> Steps:
        _project(**{"pyproject.toml": _DEMO + table})
        return [["project", "demo", "--offline", *flags, *_OUT]]

    return make


def _fragments(*args: str) -> Callable[[Path], Steps]:
    def make(corpus: Path) -> Steps:
        folder = corpus / "fragments"
        names = sorted(p.name for p in folder.glob("*.json"))
        table = f"\n[tool.pitloom.fragment]\nfiles = {json.dumps(names)}\n"
        _project(**{"pyproject.toml": _DEMO + table})
        for path in folder.glob("*.json"):
            _copy_pinned(path, Path("demo", path.name))
        return [[*args]]

    return make


def _validate(corpus: Path) -> Steps:
    paths = sorted((corpus / "fragments").glob("*.json"))
    return [["fragment", "validate", *map(str, paths)]]


def _merge_conflict(_corpus: Path) -> Steps:
    _conflict_fragments()
    return [["merge", "in", *_OUT]]


def _registry(corpus: Path) -> Steps:
    _model_folder(corpus)
    return [
        ["id", "generate", "model", "--id-registry", "ids.json"],
        ["model", "model", "--offline", "--id-registry", "ids.json", *_OUT],
    ]


def _run_script(corpus: Path) -> Steps:
    shutil.copyfile(corpus / _WEIGHTS, "model.safetensors")
    shutil.copyfile(corpus / "croissant/minimal.json", "train.txt")
    shutil.copyfile(corpus / "croissant/full.json", "full.json")
    Path("train.py").write_bytes(_LOOM.encode())
    return [["train.py"]]


_HEADER = "# SPDX-FileCopyrightText: 2026 A\n# SPDX-License-Identifier: MIT\n"
#: The code of a project that its build configuration names tells that it runs:
#: on stderr, or by an error where Pitloom holds the output back (setuptools).
_RUNS = """import sys

print("the project's code runs", file=sys.stderr)
"""
_HATCH_HOOK = """
from hatchling.metadata.plugin.interface import MetadataHookInterface

class Hook(MetadataHookInterface):
    def update(self, metadata):
        metadata["description"] = "set by the hook"
"""
_FAILS = """raise RuntimeError("the project's code runs")
"""
_SETUPTOOLS = _DEMO.replace("hatchling.build", "setuptools.build_meta").replace(
    "hatchling", "setuptools"
)
_PDM_HOOK = """
def pdm_build_initialize(context):
    context.config.metadata["description"] = "set by the hook"
"""
_ATTR = (
    _SETUPTOOLS.replace('version = "0.1"', 'dynamic = ["version"]')
    + """
[tool.setuptools]
packages = ["demo"]

[tool.setuptools.dynamic]
version = {attr = "demo.release.VERSION"}
"""
)
_CMDCLASS = """
[tool.setuptools]
packages = ["demo"]
cmdclass = {build_py = "demo_build.Build"}
"""
_BARE_URL = "Requires-Dist: https://u:FAKEpw12345@ex.org/x.whl\n"
_HOME_URL = "Project-URL: Homepage, https://u:FAKEpw12345@ex.org/x\n"
_CLASSIFIERS = """classifiers = [
  "License :: OSI Approved :: MIT License",
  "License :: OSI Approved :: ISC License (ISCL)",
]
"""

SCENARIOS: dict[str, Callable[[Path], Steps]] = {
    "config-detector-old": _config(
        '\n[tool.pitloom.content-type]\nmethod = "magika"\n'
    ),
    "config-schema": _config('\n[tool.pitloom.provenance]\nschema = "pitloom/1"\n'),
    "credential-home": _credentials(_HOME_URL),
    "credential-home-refused": _credentials(_HOME_URL, "--refuse-url-credentials"),
    "credential-nameless": _credentials(_BARE_URL),
    "credential-nameless-refused": _credentials(_BARE_URL, "--refuse-url-credentials"),
    "embed-wheel": _embed,
    "enrich-merge": _enrich,
    "flag-detector": _config(
        "", "--content-type", "--content-type-detector", "extension"
    ),
    "flag-detector-old": _config(
        "", "--content-type", "--content-type-method", "extension"
    ),
    "fragment-list": _fragments("fragment", "list", "--project-dir", "demo"),
    "fragment-validate": _validate,
    "generate-model-folder": _generate,
    "libraries": _libraries,
    "licence-classifiers": _config(_CLASSIFIERS),
    "licence-conflict": _licences(
        {"LICENSE": "iniconfig-2.3.0-LICENSE"}, 'license = "Apache-2.0"\n'
    ),
    "licence-family": _licences(
        {"LICENSE": "wcwidth-0.8.3-LICENSE"}, 'license = {text = "BSD License"}\n'
    ),
    "licence-file-only": _licences({"LICENSE": "iniconfig-2.3.0-LICENSE"}),
    "licence-own-words": _licences({"LICENSE": "You may use it on Mondays only.\n"}),
    "licence-two-files": _licences(
        {
            "LICENSE-MIT": "iniconfig-2.3.0-LICENSE",
            "LICENSE-APACHE": "python-dateutil-4.0.0-LICENSE",
        }
    ),
    "licence-unnamed": _licences({}, 'license = {text = "Dual License"}\n'),
    "loom-script": _run_script,
    "merge-conflict": _merge_conflict,
    "merge-old-0-25-2": _merge_old("v0.25.2"),
    "merge-old-hand": _merge_old("hand"),
    "model-folder-enriched": _model_enriched,
    "model-registry": _registry,
    "project-code-hatchling": _own_code(
        {
            "pyproject.toml": _DEMO
            + 'dynamic = ["description"]\n\n[tool.hatch.metadata.hooks.custom]\n',
            "hatch_build.py": _RUNS + _HATCH_HOOK,
        }
    ),
    "project-code-pdm": _own_code(
        {
            "pyproject.toml": _DEMO.replace("hatchling.build", "pdm.backend").replace(
                "hatchling", "pdm-backend"
            ),
            "pdm_build.py": _RUNS + _PDM_HOOK,
        }
    ),
    "project-code-attr": _own_code(
        {
            "pyproject.toml": _ATTR,
            "demo__release.py": _FAILS,
        }
    ),
    "project-code-setuptools": _own_code(
        {
            "pyproject.toml": _SETUPTOOLS + _CMDCLASS,
            "demo_build.py": _FAILS,
        }
    ),
    "project-file-header": _licences(
        {"demo__a.py": _HEADER}, "\n[tool.pitloom]\nextract-file-header = true\n"
    ),
    "project-fragments": _fragments("project", "demo", "--offline", *_OUT),
    "wheel-licence-files": _wheel_licences,
}


def main(argv: list[str]) -> int:
    """Run the scenario; return the status of its last command."""
    steps = SCENARIOS[argv[1]](Path(argv[0]) / "tests" / "fixtures")
    code = 0
    for step in steps:
        run = step if step[0].endswith(".py") else ["-m", "pitloom", *step]
        # pylint: disable-next=subprocess-run-check
        code = subprocess.run([sys.executable, *run]).returncode  # nosec B603
        if code:
            break
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

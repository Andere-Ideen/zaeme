"""Copyright and licences (REUSE.toml, LICENSES/): scripts/check.sh runs `reuse lint` on every
tracked file; these tests keep the copies of the licence texts and the package metadata in step."""
import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "backend" / "src" / "zaeme" / "fonts"
EXAMPLE = ROOT / "examples" / "zaeme-module-hello"
OWN = "AGPL-3.0-or-later"


def annotations(base: Path = ROOT) -> list[dict]:
    return tomllib.loads((base / "REUSE.toml").read_text())["annotations"]


def paths(a: dict) -> list[str]:
    return [a["path"]] if isinstance(a["path"], str) else a["path"]


def licence_ids(expression: str) -> set[str]:
    return set(re.findall(r"[A-Za-z0-9.+-]+", expression)) - {"AND", "OR", "WITH"}


def test_own_files_are_agpl_by_the_first_annotation():
    first = annotations()[0]
    assert paths(first) == ["**"] and first["SPDX-License-Identifier"] == OWN
    assert first["SPDX-FileCopyrightText"] == "2026 Andere Ideen and the Zäme contributors"


def test_every_licence_used_has_its_text_and_every_text_is_used():
    used = set()
    for a in annotations() + annotations(EXAMPLE):
        used |= licence_ids(a["SPDX-License-Identifier"])
    texts = {p.stem for p in (ROOT / "LICENSES").glob("*.txt")}
    assert used == texts
    assert {p.stem for p in (EXAMPLE / "LICENSES").glob("*.txt")} == {OWN}


def test_the_copies_of_the_agpl_are_the_same_text():
    """GitLab and pip look for LICENSE, REUSE for LICENSES/<id>.txt; the example module is copied
    on its own by module authors, so it has both too."""
    agpl = (ROOT / "LICENSE").read_bytes()
    for copy in (ROOT / "LICENSES" / f"{OWN}.txt", EXAMPLE / "LICENSE", EXAMPLE / "LICENSES" / f"{OWN}.txt"):
        assert copy.read_bytes() == agpl, copy


def test_the_bundled_fonts_keep_their_own_licences():
    """A font must never fall under the project's own licence. In REUSE.toml the last matching entry
    wins, so an entry moved or added below the fonts' would silently make them AGPL: ask reuse
    itself what each font ends up with. Its licence texts ship next to it in the Python package
    (fonts/*.txt)."""
    from reuse.project import Project

    project = Project.from_directory(ROOT)
    expected = {"DejaVuSans": ("Bitstream-Vera AND LicenseRef-Arev-Fonts", {"Bitstream, Inc.", "Tavmjong Bah"}),
                "LiberationSans": ("OFL-1.1-RFN", {"Google Corporation", "Red Hat, Inc."})}
    fonts = sorted(FONTS.glob("*.ttf"))
    assert fonts
    for font in fonts:
        family = font.stem.split("-")[0]
        assert family in expected, f"{font.name}: a new font needs its own entry in REUSE.toml"
        licence, holders = expected[family]
        [info] = project.reuse_info_of(font)  # absolute: reuse reads a relative path from the cwd
        assert {str(e) for e in info.spdx_expressions} == {licence}, font.name
        assert {c.name for c in info.copyright_notices} == holders, font.name
    assert (ROOT / "LICENSES" / "LicenseRef-Arev-Fonts.txt").read_text() == (FONTS / "LICENSE-Arev.txt").read_text()
    for notice in ("LICENSE-DejaVu.txt", "LICENSE-Arev.txt", "LICENSE-Liberation.txt"):
        assert (FONTS / notice).is_file()


def test_package_metadata_names_the_same_licence():
    for pyproject in (ROOT / "backend" / "pyproject.toml", ROOT / "worker" / "pyproject.toml",
                      EXAMPLE / "pyproject.toml"):
        assert tomllib.loads(pyproject.read_text())["project"]["license"] == OWN, pyproject
    assert json.loads((ROOT / "frontend" / "package.json").read_text())["license"] == OWN

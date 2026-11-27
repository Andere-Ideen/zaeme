"""Record files as YAML (``core/datafile.py``, ``DataRepo.read_data`` / ``write_data``) and the one-time
migration of older data directories from JSON (``DataRepo.migrate``, ``zaeme migrate``)."""

import json
import os
import time
from pathlib import Path

import pytest

from zaeme.cli import main as cli_main
from zaeme.core import datafile as D
from zaeme.core.errors import UserError
from zaeme.core.members import Members
from zaeme.core.repo import MIGRATION_MESSAGE, DataRepo
from zaeme.modules.budget import core as budget

from conftest import Client, make_app

ROOT = Path(__file__).resolve().parents[2]

# texts a careless YAML writer or reader would turn into something else
NASTY = {
    "country": "NO", "postcode": "0123", "house_no": "10", "time": "12:30", "yes": "yes", "off": "off",
    "y": "y", "date": "2026-03-01", "stamp": "2026-03-01 10:00:00", "null": "null", "tilde": "~", "empty": "",
    "true": "True", "float": "1.5", "exp": "1e3", "hex": "0x1F", "octal": "0o17", "under": "1_000",
    "inf": ".inf", "nan": ".NaN", "sexagesimal": "1:20:30", "merge": "<<", "eq": "=", "dash": "- x",
    "colon": "a: b", "hash": "a # b", "star": "*x", "amp": "&x", "bang": "!tag", "pct": "%x",
    "quote": "'", "dquote": '"', "lead": "  leading", "trail": "trailing  ", "tab": "\tx",
    "unicode": "Zürich – Genève 🎺", "multi": "Zeile 1\nZeile 2\n", "multi_no_lf": "a\nb",
    "multi_blank": "a\n\n", "multi_lead": "  a\nb\n", "multi_trail_space": "a  \nb\n", "crlf": "a\r\nb",
    "nbsp": "a b", "bom": "﻿x", "nel": "a\x85b", "control": "a\x07b", "long": "x" * 300,
    "number": 42, "negative": -7, "zero": 0, "real": 2.5, "flag": True, "off_flag": False, "none": None,
    "list": ["NO", "0123", 1, None], "nested": {"yes": "no", "0123": "0123"}, "empty_list": [], "empty_map": {},
}


# ---------------------------------------------------------------- reading and writing


def test_nasty_values_come_back_exactly():
    text = D.dumps(NASTY)
    back = D.loads(text)
    assert back == NASTY
    assert all(type(back[k]) is type(v) for k, v in NASTY.items())
    assert text.endswith("\n") and "&" not in text.split("amp:")[0]      # no anchors
    for line in ("country: 'NO'", "postcode: '0123'", "time: '12:30'", "date: '2026-03-01'", "'yes': 'yes'",
                 "number: 42", "flag: true", "none: null", "unicode: Zürich – Genève 🎺"):
        assert line in text.splitlines(), line
    assert "multi: |\n  Zeile 1\n  Zeile 2\n" in text                  # multi-line text as a | block
    assert '"a\\r\\nb"' in text                                         # a carriage return in quotes


def test_hand_written_plain_scalars_stay_text():
    raw = ("a: 2026-01-01\nb: NO\nc: 0123\nd: 12:30\ne: yes\nf: 10\ng: 1_000\nh: 0x1F\ni: ~\nj: true\n"
           "k: .inf\nl: 1.50\nm: on\nn: 2026-01-01 10:00:00\no:\np: null\nq: 1e3\nr: -0\n")
    assert D.loads(raw) == {"a": "2026-01-01", "b": "NO", "c": "0123", "d": "12:30", "e": "yes", "f": 10,
                            "g": "1_000", "h": "0x1F", "i": None, "j": True, "k": ".inf", "l": 1.5, "m": "on",
                            "n": "2026-01-01 10:00:00", "o": None, "p": None, "q": 1000.0, "r": 0}
    assert D.loads("f: 10\nj: true\no:\n", numbers=False) == {"f": "10", "j": True, "o": None}
    assert D.loads("f: 10\nj: true\no: null\n", text=True) == {"f": "10", "j": "true", "o": "null"}
    assert D.loads("%YAML 1.1\n---\nb: NO\nc: 010\n") == {"b": "NO", "c": "010"}   # no 1.1 rules either
    assert D.loads("1234: a\n") == {"1234": "a"}                        # a number as key is its text


@pytest.mark.parametrize("mode", [{}, {"numbers": False}, {"text": True}])
def test_a_key_written_as_number_and_as_text_is_a_duplicate_in_every_mode(mode):
    """'1234:' and '"1234":' are the same key; the reader must not keep just the last."""
    with pytest.raises(D.DataFileError, match="Zeile 2"):
        D.loads('1234: first\n"1234": second\n', **mode)


def test_number_keys_equal_as_numbers_stay_two_keys():
    """As Python numbers 1 == 1.0, 0 == -0 and 10 == 1e1 would be one dict key (the last
    value would win silently); as written text they are two keys, as numbers=False reads them."""
    for raw in ("1: a\n1.0: b\n", "0: a\n-0: b\n", "10: a\n1e1: b\n"):
        assert D.loads(raw) == D.loads(raw, numbers=False) == D.loads(raw, text=True), raw
    assert D.loads("0: a\n-0: b\n") == {"0": "a", "-0": "b"}
    assert D.loads("1: a\n1.0: b\n") == {"1": "a", "1.0": "b"}
    assert D.loads("!!int 7: a\n") == {"7": "a"}


def test_plain_and_dumps_refuse_keys_that_become_the_same_text():
    """A round-trip map (ruamel keeps 1234 and "1234" apart) and data handed to dumps()."""
    from ruamel.yaml.comments import CommentedMap
    node = CommentedMap()
    node[1234] = "a"
    node["1234"] = "b"
    with pytest.raises(D._Unsupported, match="zweimal"):
        D.plain(node)
    with pytest.raises(TypeError, match="twice"):
        D.dumps({1: "a", "1": "b"})
    # an existing file with both forms is rewritten with the new data only, nothing mixed in
    assert D.loads(D.dumps({"1234": "c"}, '1234: a\n"1234": b\n')) == {"1234": "c"}


@pytest.mark.parametrize("raw, words", [
    ("a: [1, 2\n", ["Zeile "]),
    ("a: 1\n  b: 2\n", ["Zeile 2"]),
    ("a: 1\na: 2\n", ["Zeile 2"]),                                   # duplicate key
    ('1234: a\n"1234": b\n', ["Zeile 2"]),                         # the same key as number and text
    ("x:\n  - 1.5: a\n    '1.5': b\n", ["Zeile 3"]),
    ("a: !!python/object/apply:os.system ['echo boom']\n", ["Zeile 1"]),
    ("a: !!python/name:os.system\n", ["Zeile 1"]),
    ("a: !!binary aGFsbG8=\n", ["nicht unterstützt"]),
    ("a: !!timestamp 2026-01-01\n", ["nicht unterstützt"]),
    ("a: !!set {x: null}\n", ["nicht unterstützt"]),
    ("a: &x [1]\nb: *x\n", ["Anker"]),
    ("? [1, 2]\n: a\n", ["Zeile 1"]),
    ("a: !custom x\n", ["Zeile 1"]),
    ("a: !!float .inf\n", ["nicht unterstützt"]),
    ("a: &x {b: 1}\nc:\n  !!merge <<: *x\n", ["Zeile "]),
    ("a: " + "[" * 5000 + "]" * 5000 + "\n", ["members/M0001.yaml"]),
])
def test_broken_or_unsafe_files_are_user_errors_with_the_file(tmp_path, raw, words):
    path = tmp_path / "members" / "M0001.yaml"
    path.parent.mkdir()
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(UserError) as err:
        D.load(path, root=tmp_path)
    assert str(err.value).startswith("members/M0001.yaml"), str(err.value)
    assert all(w in str(err.value) for w in words), str(err.value)


def test_an_alias_bomb_is_refused_quickly():
    lines = ['a: &a ["x","x","x","x","x","x","x","x","x"]']
    for i in range(1, 9):
        prev, cur = chr(ord("a") + i - 1), chr(ord("a") + i)
        lines.append(f"{cur}: &{cur} [{','.join(['*' + prev] * 9)}]")
    start = time.monotonic()
    with pytest.raises(UserError, match="Anker"):
        D.loads("\n".join(lines) + "\n")
    assert time.monotonic() - start < 2


def test_new_files_put_the_id_first_and_refuse_what_json_refused():
    text = D.dumps({"zeta": 1, "last_name": "Muster", "id": "M0001", "first_name": "Anna", "alpha": "x"})
    assert [line.split(":")[0] for line in text.splitlines()] == ["id", "first_name", "last_name", "alpha", "zeta"]
    shared = {"a": 1}
    assert "*" not in D.dumps({"x": shared, "y": shared}) and D.loads(D.dumps({"x": shared, "y": shared})) == \
        {"x": {"a": 1}, "y": {"a": 1}}
    assert D.loads(D.dumps({"t": (1, 2), 3: "drei"})) == {"t": [1, 2], "3": "drei"}
    for bad in ({"d": object()}, {"f": float("nan")}, {None: 1}):
        with pytest.raises(TypeError):
            D.dumps(bad)


HAND_WRITTEN = """\
# Anna, Präsidentin seit 2020
id: M0001
first_name: Anna   # Rufname
last_name: Muster

# Adresse
street: Bahnhofstrasse
city: Bern
# Notizen des Vorstands
notes: |
  Zeile 1
  Zeile 2
joined: '2023-01-01'
tags:
  - a   # erstes
  - b
"""


def test_a_save_keeps_comments_order_and_blank_lines():
    data = D.loads(HAND_WRITTEN)
    assert data["joined"] == "2023-01-01"
    data.update(city="Zürich", email="anna@example.ch", country="NO")
    del data["street"]
    text = D.dumps(data, HAND_WRITTEN)
    assert D.loads(text) == data
    for kept in ("# Anna, Präsidentin seit 2020\n", "first_name: Anna   # Rufname\n", "\n# Adresse\n",
                 "# Notizen des Vorstands\nnotes: |\n", "  - a   # erstes\n", "joined: '2023-01-01'\n"):
        assert kept in text, (kept, text)
    keys = [line.split(":")[0] for line in text.splitlines() if line and line[0].isalpha()]
    assert keys == ["id", "first_name", "last_name", "city", "country", "email", "notes", "joined", "tags"]
    # the comment above "notes" stays above it, the new keys go where they sort
    assert text.index("# Notizen des Vorstands") > text.index("email:")
    # an unchanged file is written back as it was
    assert D.dumps(D.loads(HAND_WRITTEN), HAND_WRITTEN) == HAND_WRITTEN


LISTS = """id: fest
members:
  - M0001   # Dirigent
  # Bläser
  - M0002
  - M0003
# die Leitung
leaders:
  - M0001
loans:
  # erste Ausleihe
  - member: M0004   # Anna
    since: '2026-01-01'
  # zweite
  - member: M0005
    since: '2026-03-01'
# Ende
name: Fest
"""


@pytest.mark.parametrize("change", [
    lambda d: d["members"].append("M0009"),                       # a member added to the group
    lambda d: d["members"].insert(1, "M0007"),
    lambda d: d["members"].remove("M0001"),
    lambda d: d["members"].remove("M0002"),
    lambda d: d["members"].clear(),
    lambda d: d["loans"][1].update(until="2026-04-01"),           # a record without id, changed
    lambda d: d["loans"].append({"member": "M0006", "since": "2026-05-01"}),
    lambda d: d["loans"].pop(0),
])
def test_comments_in_and_after_lists_survive_a_change_of_the_list(change):
    data = D.loads(LISTS)
    change(data)
    text = D.dumps(data, LISTS)
    assert D.loads(text) == data
    for kept in ("# die Leitung\nleaders:", "# Ende\nname: Fest", "# zweite", "# Bläser"):
        assert kept in text, (kept, text)
    if "M0001" in data["members"]:
        assert "- M0001   # Dirigent\n" in text
    if data["loans"][0]["member"] == "M0004":
        assert "- member: M0004   # Anna\n" in text
        assert text.index("# zweite") < text.index("member: M0005")
    if "M0002" in data["members"]:
        assert text.index("# Bläser") < text.index("- M0002")


def test_a_broken_existing_file_is_written_fresh():
    assert D.loads(D.dumps({"id": "M1"}, "a: [1\n")) == {"id": "M1"}


def test_the_cache_sees_a_change(tmp_path):
    path = tmp_path / "x.yaml"
    path.write_text("a: 1\n")
    old = time.time() - 60
    os.utime(path, (old, old))
    first = D.load(path)
    first["a"] = 99                              # a copy: the cache is not changed through it
    assert D.load(path) == {"a": 1}
    path.write_text("a: 2\n")                    # same size, new time stamp
    assert D.load(path) == {"a": 2}


# ---------------------------------------------------------------- the data directory


def test_repo_reads_and_writes_records_only_as_yaml(repo):
    with repo.write("Mitglied"):
        repo.write_data("members/M0001.yaml", {"id": "M0001", "first_name": "Anna", "country": "NO"})
    assert repo.read_data("members", "M0001.yaml") == {"id": "M0001", "first_name": "Anna", "country": "NO"}
    assert repo.read_data("members", "M0404.yaml", default="nichts") == "nichts"
    assert [p.name for p in repo.data_files("members", pattern="M*")] == ["M0001.yaml"]
    with pytest.raises(ValueError):
        repo.write_data("members/M0002.json", {"id": "M0002"})
    with pytest.raises(UserError):
        repo.read_data("..", "x.yaml")


def test_hand_typed_numbers_in_a_member_file_are_text(client_for, demo):
    path = demo.path / "members" / "M0004.yaml"
    with demo.write("von Hand"):
        path.write_text(path.read_text(encoding="utf-8").replace("house_no: '", "house_no: 12 #'")
                        .replace("postcode: '3000'", "postcode: 3000"), encoding="utf-8")
    m = Members(demo).get("M0004")
    assert m["house_no"] == "12" and m["postcode"] == "3000"
    r = client_for("anna").get("/api/members/M0004")
    assert r.status_code == 200 and r.json()["member"]["house_no"] == "12"


def test_a_broken_member_file_is_a_422_naming_file_and_line(client_for, demo):
    path = demo.path / "members" / "M0004.yaml"
    with demo.write("kaputt"):
        path.write_text(path.read_text(encoding="utf-8") + "notes: [offen\n", encoding="utf-8")
    r = client_for("anna").get("/api/members/M0004")
    assert r.status_code == 422
    assert r.json()["message"].startswith("members/M0004.yaml, Zeile "), r.json()


def test_a_broken_settings_file_is_a_422_naming_it_not_a_500(client_for, demo):
    anna = client_for("anna")
    (demo.path / "settings.yaml").write_text("name: [kaputt\n", encoding="utf-8")   # a hand edit
    # the language middleware reads the default language from it: it falls back, the route names the file
    for c in (anna, Client(make_app(demo.path))):
        r = c.get("/api/session")
        assert r.status_code == 422
        assert r.json()["message"].startswith("settings.yaml, Zeile "), r.json()
    assert anna.get("/healthz").status_code == 200


def test_comments_survive_a_save_from_the_app(client_for, demo):
    member = demo.path / "members" / "M0004.yaml"
    settings = demo.path / "settings.yaml"
    with demo.write("Kommentare"):
        member.write_text("# Vater von Erika\n" + member.read_text(encoding="utf-8"), encoding="utf-8")
        settings.write_text(settings.read_text(encoding="utf-8").replace(
            "\ncategories:\n", "\n# Beiträge laut GV 2025\ncategories:\n"), encoding="utf-8")
    anna = client_for("anna")
    r = anna.put("/api/members/M0004", {"phone": "+41 79 000 00 00"})
    assert r.status_code == 200, r.text
    text = member.read_text(encoding="utf-8")
    assert text.startswith("# Vater von Erika\nid: M0004\n") and "phone: +41 79 000 00 00" in text
    cfg = anna.get("/api/admin/settings").json()
    cfg["name"] = "Neuer Name"
    assert anna.put("/api/admin/settings", cfg).status_code == 200
    text = settings.read_text(encoding="utf-8")
    assert "# Beiträge laut GV 2025\ncategories:\n" in text and "name: Neuer Name" in text
    assert text.startswith("# Einstellungen des Vereins")


def test_budget_keeps_hand_written_comments(repo, ledger):
    fees = next(a.name for a in budget.accounts(ledger) if "3000" in a.name)
    with repo.write("Budget"):
        budget.save(repo, ledger, "2026", {fees: "100"})
    path = repo.path / "budget" / "2026.yaml"
    with repo.write("Kommentar"):
        path.write_text(path.read_text(encoding="utf-8") + "# Antrag Vorstand: mehr Beiträge\n", encoding="utf-8")
        path.write_text(path.read_text(encoding="utf-8").replace(f"{fees}: '100.00'", f"{fees}: 120.10  # neu"),
                        encoding="utf-8")
    assert budget.load(repo, "2026")[fees] == budget.to_money("120.10")
    with repo.write("Budget"):
        budget.save(repo, ledger, "2026", {fees: "130"})
    text = path.read_text(encoding="utf-8")
    assert "# neu" in text and "# Antrag Vorstand" in text and f"{fees}: '130.00'" in text


def test_every_record_file_of_the_example_is_yaml():
    data = ROOT / "examples" / "data_dir"
    stray = [p for p in data.rglob("*.json")]
    assert stray == [], stray
    patterns = DataRepo.record_patterns()
    found = [p for pattern in patterns for p in data.glob(pattern + ".yaml")]
    assert len(found) > 20
    for p in found + [data / "settings.yaml", *data.glob("budget/*.yaml")]:
        assert isinstance(D.loads(p.read_text(encoding="utf-8"), path=p, root=data), dict), p
    kinds = {pattern.split("/")[0] for pattern in patterns}
    assert kinds <= {p.relative_to(data).parts[0] for p in found} | {"events"} | {"groups"}


# ---------------------------------------------------------------- migration from JSON


def _as_json(repo: DataRepo) -> list[str]:
    """Turn a data directory back into what an older version wrote (JSON records, zaeme.json)."""
    done = []
    with repo.write("alte Version"):
        for pattern in repo.record_patterns():
            for p in repo.path.glob(pattern + ".yaml"):
                data = D.loads(p.read_text(encoding="utf-8"))
                p.with_suffix(".json").write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                                  encoding="utf-8")
                p.unlink()
                done.append(str(p.with_suffix(".json").relative_to(repo.path)))
        settings = D.loads((repo.path / "settings.yaml").read_text(encoding="utf-8"))
        (repo.path / "zaeme.json").write_text(json.dumps(settings), encoding="utf-8")
        (repo.path / "settings.yaml").unlink()
        readme = repo.path / "README.md"
        readme.write_text(readme.read_text(encoding="utf-8").replace("`access/users.yaml`", "`access/users.json`"),
                          encoding="utf-8")
    return done


def test_an_old_directory_is_read_and_migrated_in_one_commit(demo):
    members = Members(demo)
    before = {m["id"]: m for m in members.all()}
    edited = members.get("M0004")
    with demo.write("vor der Umwandlung"):
        members.update("M0004", {"phone": "+41 31 111 11 11"})
    old = _as_json(demo)
    assert "members/M0004.json" in old and "access/users.json" in old and "assembly/A2026-01.json" in old
    assert {m["id"] for m in members.all()} == set(before)      # read from the .json files
    assert members.get("M0004")["phone"] == "+41 31 111 11 11" and demo.settings["name"] == "Musikverein Zäme"
    commits = len(demo.history(500))
    done, problems = demo.migrate()
    assert done == len(old) + 1 and problems == []
    assert len(demo.history(500)) == commits + 1 and demo.history(1)[0]["subject"] == MIGRATION_MESSAGE
    assert not [p for p in demo.path.rglob("*.json") if ".zaeme" not in p.parts]
    assert "`access/users.yaml`" in (demo.path / "README.md").read_text(encoding="utf-8")
    assert (demo.path / "settings.yaml").exists() and not (demo.path / "zaeme.json").exists()
    assert {m["id"]: m for m in members.all()}["M0004"] == dict(edited, phone="+41 31 111 11 11",
                                                               updated=members.get("M0004")["updated"])
    # the member's history goes back past the conversion
    subjects = [h["subject"] for h in demo.history(50, "members/M0004.yaml")]
    assert subjects[:3] == [MIGRATION_MESSAGE, "alte Version", "vor der Umwandlung"]
    assert demo.migrate() == (0, [])                              # nothing more to do
    assert not demo.is_dirty()


def test_a_json_file_next_to_its_yaml_is_an_error_naming_it(demo):
    with demo.write("Kopie"):
        (demo.path / "members" / "M0004.json").write_text('{"id": "M0004"}', encoding="utf-8")
    with pytest.raises(UserError, match=r"members/M0004\.json liegt neben members/M0004\.yaml"):
        Members(demo).get("M0004")
    done, problems = demo.migrate()
    assert done == 0 and len(problems) == 1 and "members/M0004.json" in problems[0]


def test_a_broken_json_file_is_named_and_the_rest_is_converted(demo):
    _as_json(demo)
    with demo.write("kaputt"):
        (demo.path / "members" / "M0004.json").write_text('{"id": "M0004",', encoding="utf-8")
    with pytest.raises(UserError, match=r"members/M0004\.json, Zeile 1: kein gültiges JSON"):
        Members(demo).get("M0004")
    done, problems = demo.migrate()
    assert done > 10 and len(problems) == 1 and "members/M0004.json" in problems[0]
    assert (demo.path / "members" / "M0001.yaml").exists() and (demo.path / "members" / "M0004.json").exists()


def test_a_write_to_an_old_directory_converts_that_record(demo):
    _as_json(demo)
    members = Members(demo)
    with demo.write("Telefon"):
        members.update("M0004", {"phone": "+41 31 222 22 22"})
    assert (demo.path / "members" / "M0004.yaml").exists() and not (demo.path / "members" / "M0004.json").exists()
    assert members.get("M0004")["phone"] == "+41 31 222 22 22"


def test_the_api_migrates_at_start_not_in_a_request(demo):
    _as_json(demo)
    head = demo.head()
    app = make_app(demo.path)
    assert demo.history(1)[0]["subject"] == MIGRATION_MESSAGE and demo.head() != head
    head = demo.head()
    c = Client(app)
    assert c.login("anna").status_code == 200
    assert c.get("/api/members").status_code == 200 and demo.head() == head


def test_cli_migrate(demo, capsys):
    old = _as_json(demo)
    assert cli_main(["migrate", str(demo.path), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "members/M0001.json" in out and f"{len(old) + 1} JSON-Dateien" in out
    assert (demo.path / "members" / "M0001.json").exists()
    assert cli_main(["migrate", str(demo.path)]) == 0
    assert "umgewandelt (ein Commit)" in capsys.readouterr().out
    assert not (demo.path / "members" / "M0001.json").exists()
    assert cli_main(["migrate", str(demo.path)]) == 0
    assert "Keine JSON-Dateien" in capsys.readouterr().out


def test_paths_stay_inside_the_data_directory(repo, tmp_path):
    outside = tmp_path / "outside.yaml"
    outside.write_text("id: X\n", encoding="utf-8")
    (repo.path / "members" / "M0009.yaml").symlink_to(outside)
    with pytest.raises(UserError):
        repo.read_data("members", "M0009.yaml")
    assert repo.data_files("members", pattern="M*") == []          # a symlink is no record
    assert repo.file("members", "M0001.yaml") == repo.path / "members" / "M0001.yaml"
    assert repo.file("members", "M0001.yaml", "x") == repo.path / "members" / "M0001.yaml" / "x"
    for bad in (("..", "x.yaml"), ("/etc/passwd",), ("members/../../x",)):
        with pytest.raises(UserError):
            repo.file(*bad)

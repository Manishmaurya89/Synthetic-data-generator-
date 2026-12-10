import csv
import json
from types import SimpleNamespace

import pytest

import main


def test_parse_languages_dedupes_and_validates():
    assert main.parse_languages(" eng, HIN ,eng,") == ["eng", "hin"]

    with pytest.raises(ValueError):
        main.parse_languages("xyz")

    with pytest.raises(ValueError):
        main.parse_languages(" , ")


def test_parse_format_and_topic():
    assert main.parse_format(" PDF ") == "pdf"

    with pytest.raises(ValueError):
        main.parse_format("docx")

    with pytest.raises(ValueError):
        main.parse_topic("   ")


def test_to_int():
    assert main.to_int(" 5 ", 1) == 5

    with pytest.raises(ValueError):
        main.to_int("abc", 1)

    with pytest.raises(ValueError):
        main.to_int("-3", 1)


def test_mix_must_add_up_to_100():
    assert main.parse_mix(["eng", "hin"], [60, 40]) == {"eng": 60, "hin": 40}

    with pytest.raises(ValueError):
        main.parse_mix(["eng", "hin"], [50, 40])

    with pytest.raises(ValueError):
        main.parse_mix(["eng", "hin"], [100])


def test_even_mix():
    assert main.even_mix(["eng", "hin", "urd"]) == {"eng": 34, "hin": 33, "urd": 33}


def test_settings_from_command_line_flags():
    args = SimpleNamespace(langs="hin,eng", samples="500", topic=" water cycle ", format="JSON", mix="60,40")
    assert main.settings_from_args(args) == (["hin", "eng"], 500, {"hin": 60, "eng": 40}, "json", "water cycle")

    args.mix = None
    assert main.settings_from_args(args)[2] == {"hin": 50, "eng": 50}


@pytest.fixture
def fake_generator(monkeypatch):
    def fake(code, count, topic, model):
        if code == "eng":
            return [f"English sentence {i}." for i in range(count)]
        return [f"हिंदी वाक्य संख्या {i}।" for i in range(count)]

    monkeypatch.setattr(main, "generate_sentences", fake)


def test_every_format_is_written(output_dir, fake_generator):
    for format_type in ("txt", "json", "csv", "pdf"):
        main.run_system(["eng", "hin"], 10, {"eng": 30, "hin": 70}, format_type, "Force", "m")

    assert len((output_dir / "dataset.txt").read_text(encoding="utf-8").splitlines()) == 10

    rows = json.loads((output_dir / "dataset.json").read_text(encoding="utf-8"))
    assert [r["language"] for r in rows].count("eng") == 3
    assert [r["language"] for r in rows].count("hin") == 7

    with open(output_dir / "dataset.csv", encoding="utf-8") as f:
        table = list(csv.reader(f))
    assert table[0] == ["text", "language"] and len(table) == 11

    assert (output_dir / "dataset.pdf").stat().st_size > 1000


def test_document_settings():
    args = SimpleNamespace(langs=" HIN ", topic=" water cycle ", pages=None, mix=None)
    assert main.document_settings_from_args(args) == ({"hin": 100}, "water cycle", 2, "article")

    args.pages = "3"
    assert main.document_settings_from_args(args)[2] == 3

    args = SimpleNamespace(langs="hin,eng", topic="x", pages="2", mix=None)
    assert main.document_settings_from_args(args)[0] == {"hin": 50, "eng": 50}

    args.mix = "70,30"
    assert main.document_settings_from_args(args)[0] == {"hin": 70, "eng": 30}

    for langs, pages, mix in (("hin,eng", "2", "60,30"), ("hin,eng", "2", "100"), ("hin", "0", None), ("hin", "51", None)):
        with pytest.raises(ValueError):
            main.document_settings_from_args(SimpleNamespace(langs=langs, topic="x", pages=pages, mix=mix))


def test_document_types_on_the_command_line():
    args = SimpleNamespace(langs="hin", topic="x", pages=None, mix=None, doc_type=" Story ")
    assert main.document_settings_from_args(args)[3] == "story"

    assert main.parse_doc_type("Q&A") == "qa"

    with pytest.raises(ValueError):
        main.parse_doc_type("poem")


@pytest.mark.parametrize("argv", [
    ["--format", "document", "--langs", "hin", "--topic", "x"],
    ["--format", "document", "--langs", "hin", "--topic", "x", "--pages", "3"],
    ["--format", "document", "--langs", "hin,eng", "--mix", "50,50", "--topic", "x", "--pages", "3"],
    ["--format", "document", "--doc-type", "qa", "--langs", "hin", "--topic", "x"],
    ["--langs", "hin", "--samples", "5", "--topic", "x", "--format", "txt"],
    [],
])
def test_valid_flag_combinations(monkeypatch, argv):
    monkeypatch.setattr("sys.argv", ["main.py"] + argv)
    main.parse_args()


@pytest.mark.parametrize("argv", [
    ["--format", "document", "--topic", "x"],
    ["--format", "document", "--langs", "hin", "--topic", "x", "--samples", "5"],
    ["--langs", "hin", "--samples", "5", "--topic", "x", "--format", "txt", "--pages", "2"],
    ["--langs", "hin", "--samples", "5", "--topic", "x", "--format", "txt", "--doc-type", "story"],
    ["--langs", "hin", "--topic", "x", "--format", "txt"],
])
def test_invalid_flag_combinations(monkeypatch, argv):
    monkeypatch.setattr("sys.argv", ["main.py"] + argv)

    with pytest.raises(SystemExit):
        main.parse_args()


def test_document_is_only_a_format_on_the_command_line():
    assert main.parse_format("Document", main.FORMATS + (main.DOCUMENT,)) == "document"

    with pytest.raises(ValueError):
        main.parse_format("document")


def test_run_document_writes_every_format(output_dir, monkeypatch, capsys):
    doc = {
        "title": "जल चक्र", "topic": "जल चक्र", "language": "hin",
        "sections": [{"heading": "परिचय", "paragraphs": ["पानी भाप बनकर ऊपर उठता है। " * 8],
                      "list": ["वाष्पीकरण", "संघनन"], "table": {"headers": ["चरण", "स्थान"], "rows": [["वर्षा", "ज़मीन"]]}}],
    }
    monkeypatch.setattr(main, "generate_document", lambda topic, pages, mix, model, doc_type: doc)

    main.run_document({"hin": 100}, "जल चक्र", 1, "m")

    assert json.loads((output_dir / "document.json").read_text(encoding="utf-8")) == doc
    assert (output_dir / "document.pdf").stat().st_size > 1000
    assert all((output_dir / f"document.{kind}").stat().st_size > 0 for kind in main.DOCUMENT_FORMATS)
    assert "Saved document.pdf, .docx, .json, .jsonl, .md, .html, .txt" in capsys.readouterr().out


def test_asks_for_the_document_type(monkeypatch):
    answers = iter(["", "4", "5", "9"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))

    assert main.ask_doc_type() == "article"
    assert main.ask_doc_type() == "qa"
    assert main.ask_doc_type() == "conversation"

    with pytest.raises(ValueError):
        main.ask_doc_type()

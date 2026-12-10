import json
import zipfile

import pytest

import exports

DOCUMENT = {
    "title": "The Water Cycle", "topic": "water cycle", "type": "article", "pages": 1, "language": "eng,hin",
    "sections": [
        {"heading": "Overview", "language": "eng", "paragraphs": ["Water evaporates.", "Clouds form."],
         "list": ["Evaporation", "Rain"], "table": {"headers": ["Stage", "Where"], "rows": [["Rain", "Land | sea"]]}},
        {"heading": "परिचय", "language": "hin", "paragraphs": ["पानी भाप बनता है।"], "list": [], "table": None},
    ],
}

QA = {"title": "Rain", "type": "qa", "language": "eng", "sections": [
    {"heading": "Basics", "paragraphs": [], "list": [], "table": None,
     "pairs": [{"question": "Why does it rain?", "answer": "Clouds get heavy. Drops fall."},
               {"question": "Where does it go?", "answer": "Into rivers. Then the sea."}]},
]}

CONVERSATION = {"title": "Soil", "type": "conversation", "language": "eng",
                "speakers": [{"name": "Asha", "role": "farmer"}, {"name": "Dr Rao", "role": "scientist"}],
                "sections": [{"heading": "Opening", "paragraphs": [], "list": [], "table": None,
                              "turns": [{"speaker": "Asha", "text": "Why is it hard?"},
                                        {"speaker": "Dr Rao", "text": "It needs compost."}]}]}

URDU = {"title": "پانی", "type": "article", "language": "urd", "sections": [
    {"heading": "تعارف", "paragraphs": ["پانی بخارات بنتا ہے۔"], "list": ["بارش"],
     "table": {"headers": ["مرحلہ", "جگہ"], "rows": [["بارش", "زمین"]]}},
]}


def test_markdown_has_headings_lists_and_escaped_tables():
    text = exports.to_markdown(DOCUMENT)

    assert text.startswith("# The Water Cycle\n\n## Overview\n\nWater evaporates.\n\nClouds form.\n\n- Evaporation")
    assert "| Stage | Where |\n| --- | --- |\n| Rain | Land \\| sea |" in text
    assert "## परिचय\n\nपानी भाप बनता है।" in text


def test_markdown_and_text_label_questions_and_speakers():
    assert "**Why does it rain?**\n\nClouds get heavy. Drops fall." in exports.to_markdown(QA)
    assert "**Dr Rao:** It needs compost." in exports.to_markdown(CONVERSATION)
    assert "Q: Why does it rain?\nA: Clouds get heavy. Drops fall." in exports.to_text(QA)
    assert "Asha: Why is it hard?" in exports.to_text(CONVERSATION)


def test_jsonl_gives_one_training_record_per_unit():
    article = [json.loads(line) for line in exports.to_jsonl(DOCUMENT).splitlines()]
    assert [(r["section"], r["language"]) for r in article] == [("Overview", "eng"), ("परिचय", "hin")]
    assert article[0]["text"] == "Water evaporates.\n\nClouds form." and article[0]["table"]["headers"] == ["Stage", "Where"]
    assert "list" not in article[1] and "table" not in article[1]

    qa = [json.loads(line) for line in exports.to_jsonl(QA).splitlines()]
    assert [r["question"] for r in qa] == ["Why does it rain?", "Where does it go?"]

    conversation = [json.loads(line) for line in exports.to_jsonl(CONVERSATION).splitlines()]
    assert conversation == [{"type": "conversation", "language": "eng", "title": "Soil", "section": "Opening",
                             "turns": CONVERSATION["sections"][0]["turns"]}]


def test_html_marks_each_section_with_its_language_and_script():
    page = exports.to_html({**DOCUMENT, "title": "Rain <b>& sun"})

    assert page.startswith("<!doctype html>") and "<title>Rain &lt;b&gt;&amp; sun</title>" in page
    assert '<section lang="hi" style="font-family: &quot;Noto Sans Devanagari&quot;, sans-serif">' in page
    assert "<td>Land | sea</td>" in page

    urdu = exports.to_html(URDU)
    assert '<html lang="ur" dir="rtl"' in urdu


def word_xml(path):
    with zipfile.ZipFile(path) as docx:
        return docx.read("word/document.xml").decode("utf-8")


def test_word_file_sets_fonts_and_right_to_left_in_schema_order(output_dir):
    xml = word_xml(exports.save_docx(URDU))

    assert 'w:cs="Noto Naskh Arabic"' in xml and "<w:rtl/>" in xml
    # w:bidi must come before w:jc, and w:bidiVisual before w:tblW, or Word reports the file as damaged
    assert xml.index("<w:bidi/>") < xml.index('<w:jc w:val="right"/>')
    table = xml[xml.index("<w:tblPr>"):xml.index("</w:tblPr>")]
    assert table.index("<w:bidiVisual/>") < table.index("<w:tblW")


def test_word_file_labels_questions_and_speakers(output_dir):
    assert "Why does it rain?" in word_xml(exports.save_docx(QA, "qa.docx"))
    assert "Dr Rao" in word_xml(exports.save_docx(CONVERSATION, "conversation.docx"))


def test_saves_every_format_under_one_name(output_dir):
    paths = exports.save_document(DOCUMENT, "web/abc/document")

    assert list(paths) == list(exports.FORMATS)
    assert all((output_dir / "web" / "abc" / f"document.{kind}").stat().st_size > 0 for kind in exports.FORMATS)


@pytest.mark.parametrize("code, family", [("hin", "Noto Sans Devanagari"), ("urd", "Noto Naskh Arabic"), ("eng", None)])
def test_font_family_names(code, family):
    assert exports.font_family(code) == family

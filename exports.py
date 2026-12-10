"""Every file a document is saved as: PDF, Word, JSON, JSONL, Markdown, HTML and plain text."""

import html
import json
import os
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import RGBColor

from config import FONT_FILES, ISO_CODES, RTL_LANGUAGES
from output import output_path, save_document_json, save_document_pdf

FORMATS = ("pdf", "docx", "json", "jsonl", "md", "html", "txt")
ACCENT = RGBColor(0x1F, 0x3B, 0x63)  # the PDF's heading colour


def font_family(language_code):
    # NotoSansDevanagari.ttf -> "Noto Sans Devanagari"; English uses the reader's default font
    filename = FONT_FILES.get(language_code)

    if not filename:
        return None

    stem = os.path.splitext(filename)[0].replace("-Regular", "")
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", stem)


def document_language(document):
    return (document.get("language") or "eng").split(",")[0]


def sections_with_language(document):
    first = document_language(document)

    for section in document.get("sections") or []:
        yield section, section.get("language") or first


def labelled(section):
    # Q&A pairs and conversation turns share one shape: a label, then the text under it
    pairs = [(pair["question"], pair["answer"]) for pair in section.get("pairs") or []]
    return pairs + [(turn["speaker"], turn["text"]) for turn in section.get("turns") or []]


# Markdown and plain text

def markdown_cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def to_markdown(document):
    lines = [f"# {document['title']}", ""]

    for section, _ in sections_with_language(document):
        lines += [f"## {section['heading']}", ""]

        for paragraph in section.get("paragraphs") or []:
            lines += [paragraph, ""]

        for pair in section.get("pairs") or []:
            lines += [f"**{pair['question']}**", "", pair["answer"], ""]

        for turn in section.get("turns") or []:
            lines += [f"**{turn['speaker']}:** {turn['text']}", ""]

        if section.get("list"):
            lines += [f"- {item}" for item in section["list"]] + [""]

        table = section.get("table")

        if table and table.get("headers"):
            lines.append("| " + " | ".join(markdown_cell(h) for h in table["headers"]) + " |")
            lines.append("|" + " --- |" * len(table["headers"]))
            lines += ["| " + " | ".join(markdown_cell(c) for c in row) + " |" for row in table["rows"]]
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def to_text(document):
    title = document["title"]
    lines = [title, "=" * len(title), ""]

    for section, _ in sections_with_language(document):
        lines += [section["heading"], "-" * len(section["heading"]), ""]

        for paragraph in section.get("paragraphs") or []:
            lines += [paragraph, ""]

        for pair in section.get("pairs") or []:
            lines += [f"Q: {pair['question']}", f"A: {pair['answer']}", ""]

        for turn in section.get("turns") or []:
            lines += [f"{turn['speaker']}: {turn['text']}", ""]

        if section.get("list"):
            lines += [f"- {item}" for item in section["list"]] + [""]

        table = section.get("table")

        if table and table.get("headers"):
            lines += [" | ".join(row) for row in [table["headers"]] + table["rows"]] + [""]

    return "\n".join(lines).rstrip() + "\n"


# JSONL: one training record per line

def to_jsonl(document):
    records = []

    for section, code in sections_with_language(document):
        base = {"type": document.get("type", "article"), "language": code,
                "title": document["title"], "section": section["heading"]}

        if section.get("pairs"):
            records += [{**base, "question": pair["question"], "answer": pair["answer"]} for pair in section["pairs"]]
        elif section.get("turns"):
            records.append({**base, "turns": section["turns"]})
        else:
            record = {**base, "text": "\n\n".join(section.get("paragraphs") or [])}

            if section.get("list"):
                record["list"] = section["list"]

            if section.get("table"):
                record["table"] = section["table"]

            records.append(record)

    return "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records)


# HTML

HTML_STYLE = """
body { margin: 0; background: #f4f5f7; color: #202334; font: 16px/1.65 "Helvetica Neue", Helvetica, Arial, sans-serif; }
article { max-width: 46rem; margin: 2rem auto; padding: 3.5rem 4rem; background: #fff; box-shadow: 0 2px 12px rgba(0,0,0,.08); }
h1 { color: #1f3b63; font-size: 1.8rem; line-height: 1.3; text-align: center; }
h2 { color: #1f3b63; font-size: 1.25rem; margin-top: 2rem; }
p { margin: 0 0 .8rem; }
.label { color: #1f3b63; font-weight: 700; margin-bottom: .2rem; }
table { width: 100%; border-collapse: collapse; margin: .5rem 0 1rem; font-size: .9rem; }
th, td { border: 1px solid #c5cdd8; padding: .4rem .5rem; text-align: start; vertical-align: top; }
th { background: #1f3b63; color: #fff; }
tr:nth-child(even) td { background: #f2f5f9; }
@media (max-width: 40rem) { article { margin: 0; padding: 2rem 1.25rem; } }
""".strip()


def html_attributes(code):
    family = font_family(code)
    attributes = f' lang="{ISO_CODES.get(code, code)}"'

    if code in RTL_LANGUAGES:
        attributes += ' dir="rtl"'

    if family:
        attributes += f' style="font-family: &quot;{family}&quot;, sans-serif"'

    return attributes


def to_html(document):
    e = html.escape
    first = document_language(document)
    parts = [
        f'<!doctype html>\n<html{html_attributes(first)}>\n<head>\n<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{e(document["title"])}</title>\n'
        f"<style>\n{HTML_STYLE}\n</style>\n</head>\n<body>\n<article>\n<h1>{e(document['title'])}</h1>"
    ]

    for section, code in sections_with_language(document):
        parts.append(f"<section{html_attributes(code)}>\n<h2>{e(section['heading'])}</h2>")
        parts += [f"<p>{e(paragraph)}</p>" for paragraph in section.get("paragraphs") or []]
        parts += [f'<p class="label">{e(label)}</p>\n<p>{e(text)}</p>' for label, text in labelled(section)]

        if section.get("list"):
            parts.append("<ul>" + "".join(f"<li>{e(item)}</li>" for item in section["list"]) + "</ul>")

        table = section.get("table")

        if table and table.get("headers"):
            head = "".join(f"<th>{e(h)}</th>" for h in table["headers"])
            rows = "".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in row) + "</tr>" for row in table["rows"])
            parts.append(f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>")

        parts.append("</section>")

    parts.append("</article>\n</body>\n</html>\n")
    return "\n".join(parts)


# Word

# Elements that come after w:bidi in a paragraph's properties, as the Word schema orders them
AFTER_BIDI = ("w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
              "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment", "w:textboxTightWrap",
              "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange")


# The same for w:bidiVisual in a table's properties
AFTER_BIDI_VISUAL = ("w:tblStyleRowBandSize", "w:tblStyleColBandSize", "w:tblW", "w:jc", "w:tblCellSpacing",
                     "w:tblInd", "w:tblBorders", "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook",
                     "w:tblCaption", "w:tblDescription", "w:tblPrChange")


def set_script(paragraph, code):
    """Give a paragraph's text the language's font, and lay Urdu out right to left."""
    family = font_family(code)
    rtl = code in RTL_LANGUAGES

    if rtl:
        properties = paragraph._p.get_or_add_pPr()
        properties.insert_element_before(OxmlElement("w:bidi"), *AFTER_BIDI)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    for run in paragraph.runs:
        if family:
            fonts = run._r.get_or_add_rPr().get_or_add_rFonts()

            for slot in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                fonts.set(qn(slot), family)

        if run.bold:
            run.font.cs_bold = True  # Indic and Arabic text takes its bold from the complex-script setting

        if rtl:
            run.font.rtl = True

    return paragraph


def save_docx(document, filename="document.docx"):
    word = Document()
    first = document_language(document)
    set_script(word.add_heading(document["title"], level=0), first)

    for section, code in sections_with_language(document):
        set_script(word.add_heading(section["heading"], level=1), code)

        for paragraph in section.get("paragraphs") or []:
            set_script(word.add_paragraph(paragraph), code)

        for label, text in labelled(section):
            line = word.add_paragraph()
            run = line.add_run(label)
            run.bold = True
            run.font.color.rgb = ACCENT
            set_script(line, code)
            set_script(word.add_paragraph(text), code)

        for item in section.get("list") or []:
            set_script(word.add_paragraph(item, style="List Bullet"), code)

        table = section.get("table")

        if table and table.get("headers"):
            rows = [table["headers"]] + table["rows"]
            grid = word.add_table(rows=len(rows), cols=len(table["headers"]))
            grid.style = "Table Grid"

            if code in RTL_LANGUAGES:
                grid._tbl.tblPr.insert_element_before(OxmlElement("w:bidiVisual"), *AFTER_BIDI_VISUAL)

            for r, row in enumerate(rows):
                for c, text in enumerate(row):
                    cell = grid.cell(r, c).paragraphs[0]
                    run = cell.add_run(str(text))
                    run.bold = r == 0
                    set_script(cell, code)

            word.add_paragraph()

    path = output_path(filename)
    word.save(path)
    return path


def write_text(filename, text):
    with open(output_path(filename), "w", encoding="utf-8") as f:
        f.write(text)


TEXT_FORMATS = {"jsonl": to_jsonl, "md": to_markdown, "html": to_html, "txt": to_text}


def save_format(document, name, kind):
    """Save one format. name is a path under outputs/ without the extension, like "document"."""
    filename = f"{name}.{kind}"

    if kind == "json":
        save_document_json(document, filename)
    elif kind == "pdf":
        save_document_pdf(document, document_language(document), filename)
    elif kind == "docx":
        save_docx(document, filename)
    else:
        write_text(filename, TEXT_FORMATS[kind](document))

    return output_path(filename)


def save_document(document, name="document"):
    """Save every format and return their paths."""
    return {kind: save_format(document, name, kind) for kind in FORMATS}

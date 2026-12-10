import output

SAMPLES = [
    ("eng", "Force changes motion & speed <b>fast."),
    ("hin", "बल वस्तुओं की गति को बदलता है।"),
    ("ben", "বল বস্তুর গতি পরিবর্তন করে, যেমন Newton বলেছিলেন 1687 সালে।"),
    ("urd", "نیوٹن (Isaac Newton) نے 1687 میں حرکت کے قوانین پیش کیے، جو آج بھی اہم ہیں۔"),
    ("tam", "விசை பொருட்களின் இயக்கத்தை மாற்றுகிறது."),
    ("tel", "బలం వస్తువుల చలనాన్ని మారుస్తుంది."),
    ("mar", "बल वस्तूंची गती बदलते."),
    ("guj", "બળ વસ્તુઓની ગતિ બદલે છે."),
    ("pan", "ਬਲ ਵਸਤੂਆਂ ਦੀ ਗਤੀ ਬਦਲਦਾ ਹੈ।"),
    ("mal", "ബലം വസ്തുക്കളുടെ ചലനം മാറ്റുന്നു."),
    ("kan", "ಬಲವು ವಸ್ತುಗಳ ಚಲನೆಯನ್ನು ಬದಲಾಯಿಸುತ್ತದೆ."),
    ("nep", "बलले वस्तुहरूको गति परिवर्तन गर्छ।"),
    ("sin", "බලය වස්තූන්ගේ චලිතය වෙනස් කරයි."),
]


def test_pdf_with_all_13_languages(output_dir):
    output.save_pdf(SAMPLES, "Physics & <Motion>")
    assert (output_dir / "dataset.pdf").stat().st_size > 1000


def test_markup_is_escaped():
    assert output.to_markup("a < b & c", "Helvetica") == "a &lt; b &amp; c"


def test_rtl_words_are_reversed_but_english_runs_keep_their_order():
    words = ["نیوٹن", "Isaac", "Newton", "نے"]
    assert output.visual_order(words, "urd") == ["نے", "Isaac", "Newton", "نیوٹن"]


def test_glued_english_is_split_from_urdu():
    assert output.split_scripts("قاعدهMotion", "urd") == ["قاعده", "Motion"]


DOCUMENT = {
    "title": "Motion & <Force>",
    "sections": [
        {
            "heading": "Newton's laws",
            "paragraphs": ["Force changes motion & speed <b>fast. " * 12, "Mass resists change. " * 10],
            "list": ["Inertia", "Acceleration", "Action and reaction"],
            "table": {"headers": ["Law", "Idea", "Year"],
                      "rows": [["First", "Inertia " * 20, 1687], ["Second"], ["Third", "Reaction", "1687", "extra"]]},
        },
        {"heading": "Empty parts", "paragraphs": [], "list": [], "table": None},
        "not a section",
    ],
}


def test_document_pdf(output_dir):
    output.save_document_pdf(DOCUMENT, "eng")
    assert (output_dir / "document.pdf").stat().st_size > 1000


def test_document_pdf_in_every_language(output_dir):
    for code, sentence in SAMPLES:
        doc = {
            "title": sentence,
            "sections": [{"heading": sentence, "paragraphs": [sentence * 6], "list": [sentence, "1687"],
                          "table": {"headers": [sentence, "1687"], "rows": [[sentence * 3, "Newton"]]}}],
        }
        output.save_document_pdf(doc, code, f"document-{code}.pdf")
        assert (output_dir / f"document-{code}.pdf").stat().st_size > 1000


def test_document_json_keeps_the_script(output_dir):
    output.save_document_json({"title": "जल चक्र", "sections": []})
    assert '"जल चक्र"' in (output_dir / "document.json").read_text(encoding="utf-8")


def test_a_table_starts_with_its_header_and_two_rows_together():
    styles = output.document_styles("eng")
    table = {"headers": ["Year", "Event"], "rows": [[str(1960 + i), "Something happened"] for i in range(10)]}
    data = output.data_table(table, styles, "eng", 400)

    needed = output.table_start_height(data, 400)
    assert 0 < needed < sum(data._rowHeights) and needed >= sum(data._rowHeights[:3])


def test_mixed_document_sets_each_section_in_its_own_font(output_dir):
    doc = {"title": "जल चक्र", "sections": [
        {"heading": "परिचय", "language": "hin", "paragraphs": ["पानी भाप बनता है। " * 10], "list": [], "table": None},
        {"heading": "Overview", "language": "eng", "paragraphs": ["Water evaporates. " * 10], "list": [], "table": None},
        {"heading": "تعارف", "language": "urd", "paragraphs": ["پانی بخارات بنتا ہے۔ " * 10], "list": [], "table": None},
    ]}
    output.save_document_pdf(doc, "hin")
    pdf = (output_dir / "document.pdf").read_bytes()

    assert b"NotoSansDevanagari" in pdf and b"NotoNaskhArabic" in pdf


def test_qa_document_pdf(output_dir):
    doc = {"title": "जल चक्र", "sections": [{
        "heading": "मूल बातें", "language": "hin", "paragraphs": [], "list": [], "table": None,
        "pairs": [{"question": "बारिश क्यों होती है?", "answer": "बादल भारी हो जाते हैं। बूँदें नीचे गिरती हैं।"}] * 12,
    }]}
    output.save_document_pdf(doc, "hin")
    assert (output_dir / "document.pdf").stat().st_size > 1000


def page_count(path):
    import pypdfium2

    pdf = pypdfium2.PdfDocument(str(path))
    count = len(pdf)
    pdf.close()
    return count


def test_fit_scale_finds_the_size_that_gives_the_target_pages():
    # A made-up document that takes 9 pages at normal size and gains a page for every 5% larger type
    pages = lambda scale: 9 + int((scale - 1) * 20)

    scale = output.fit_scale(pages, 10)
    assert pages(scale) == 10 and 1 < scale <= output.MAX_SCALE
    assert output.fit_scale(pages, 9) == 1.0


def test_fit_scale_settles_for_the_closest_count_within_its_limits():
    assert output.fit_scale(lambda scale: 3, 10) == 1.0

    # Several sizes give the closest count; the one nearest normal size wins
    pages = lambda scale: 30 if scale > 0.9 else 28
    scale = output.fit_scale(pages, 10)
    assert pages(scale) == 28 and scale == 0.8875


def test_document_pdf_lands_on_the_pages_it_was_written_for(output_dir):
    doc = {"title": "The Water Cycle", "sections": [
        {"heading": f"Part {i}", "paragraphs": ["Water evaporates from the sea and falls again as rain. " * 18] * 2,
         "list": [], "table": None}
        for i in range(1, 7)
    ]}
    output.save_document_pdf(doc, "eng", fit=False)
    natural = page_count(output_dir / "document.pdf")

    doc["pages"] = natural + 1
    output.save_document_pdf(doc, "eng")
    assert page_count(output_dir / "document.pdf") == natural + 1


def test_conversation_document_pdf(output_dir):
    doc = {"title": "Healthy Soil", "sections": [{
        "heading": "Opening", "language": "eng", "paragraphs": [], "list": [], "table": None,
        "turns": [{"speaker": "Asha", "text": "Why is my soil so hard this year?"},
                  {"speaker": "Dr Rao", "text": "It has lost organic matter. Compost will help."}] * 6,
    }]}
    output.save_document_pdf(doc, "eng")
    assert page_count(output_dir / "document.pdf") == 1

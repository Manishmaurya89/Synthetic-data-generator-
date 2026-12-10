import json
import re
import unicodedata

from config import LANG_CODE_MAP, SCRIPT_NAMES
from generator import LIST_MARKER, MIN_SCRIPT_SHARE, call_llm
from mixer import allocate_counts
from scripts import has_foreign_letters, in_script, script_share


WORDS_PER_PAGE = 400
# Roughly how many words of text a table or list displaces on the page
ELEMENT_WORDS = {"table": 120, "list": 40, "none": 0}
MAX_PAGES = 50
# Longer documents get one section a page
SHORT_DOCUMENT_SECTIONS = 10
# Ollama's default context is too small for long outlines, and it cuts overflowing prompts silently
LONG_CONTEXT = 8192
MIN_PARAGRAPH_SENTENCES = 3
ATTEMPTS = 3
TEMPERATURE = 0.7
SHORT_TEXT_SCRIPT_SHARE = 0.5

# Sentences are counted, not words: one Malayalam word can carry what takes four in Hindi
SENTENCE_END = re.compile(r"[.!?।۔؟]+(?:\s|$)")
PUNCTUATION_AROUND_WORDS = ".,;:!?()[]\"'“”‘’-–—।۔؟،"

# Sentence-ending mark for languages that don't use "."
FULL_STOPS = {"hin": "।", "nep": "।", "ben": "।", "pan": "।", "urd": "۔"}

# Chinese and Japanese punctuation that models sometimes slip in
WIDE_PUNCTUATION = {"，": ",", "：": ":", "；": ";", "！": "!", "？": "?", "（": "(", "）": ")"}

MARKDOWN = re.compile(r"\*\*|__|`|^#+\s*")
# *Camellia sinensis* -> Camellia sinensis, while "5 * 3" is left alone
ITALICS = re.compile(r"(?<![\w*])\*(?=\S)([^*]+?)(?<=\S)\*(?![\w*])")
# A full stop typed twice ("होगा।।")
REPEATED_STOPS = re.compile(r"([।۔])\1+")

ROMAN_NUMERALS = [(50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]

# What each kind of document is made of. Only articles and reports have tables and lists;
# a Q&A section holds question and answer pairs instead of paragraphs.
DOCUMENT_TYPES = {
    "article": {
        "name": "Article",
        "description": "Expository long-form text with tables and lists",
        "noun": "article",
        "reader": "for an educated general reader",
        "structure": "The first section introduces the topic and the last section is the conclusion. "
                     "Every section in between covers a different aspect of the topic, with no overlap.",
        "style": "Use concrete facts, examples and figures. Don't repeat what the other sections cover.",
        "elements": True,
        "unit": "paragraphs",
    },
    "report": {
        "name": "Report",
        "description": "Executive summary, quantified findings, recommendations",
        "noun": "report",
        "reader": "for decision makers who need the facts quickly",
        "structure": "The first section is an executive summary of the main findings and the last section gives "
                     "recommendations. Every section in between presents one finding, with no overlap.",
        "style": "Write in a formal, neutral tone. Support each point with specific figures, comparisons or examples. "
                 "Don't repeat what the other sections cover.",
        "elements": True,
        "unit": "paragraphs",
    },
    "story": {
        "name": "Story",
        "description": "Narrative scenes with characters and dialogue",
        "noun": "story",
        "reader": "for general readers",
        "structure": "Each section is one scene, in the order they happen. The first introduces the main characters "
                     "and the setting, and the last resolves the story. Name the main characters in the summaries.",
        "style": "Write vivid narrative prose, with dialogue where it fits. Keep the characters, names and events "
                 "consistent with the outline, and don't sum up the scene at the end.",
        "elements": False,
        "unit": "paragraphs",
    },
    "qa": {
        "name": "Q&A",
        "description": "Question-answer pairs for instruction tuning",
        "noun": "question-and-answer guide",
        "reader": "for someone learning about the topic",
        "structure": "Each section groups questions on one theme, from the basics in the first section to more "
                     "advanced questions in the last.",
        "style": "Ask the questions a learner would really ask. Answer each one directly in its first sentence, "
                 "then add detail or an example.",
        "elements": False,
        "unit": "pairs",
    },
    "conversation": {
        "name": "Conversation",
        "description": "Multi-turn dialogue between 2 to 3 named speakers",
        "noun": "conversation",
        "reader": "between two or three people with different roles or views",
        "structure": "Each section is one stage of the conversation, in order: the first opens it and the last wraps "
                     "it up.",
        "style": "Write natural spoken turns that answer and build on each other, with concrete details. Keep each "
                 "speaker's role and voice consistent, and don't add stage directions or narration.",
        "elements": False,
        "unit": "turns",
    },
}

MIN_ANSWER_SENTENCES = 2
# A section with less than this share of the words it was asked for is written again
MIN_WORD_SHARE = 0.7


def section_count(pages):
    return max(min(SHORT_DOCUMENT_SECTIONS, pages + 3), pages)


def is_long(count):
    return count > SHORT_DOCUMENT_SECTIONS


def context_for(count):
    # Keep this fixed per document: Ollama reloads the model whenever num_ctx changes
    return LONG_CONTEXT if is_long(count) else None


def to_roman(number):
    numeral = ""

    for value, letters in ROMAN_NUMERALS:
        while number >= value:
            numeral += letters
            number -= value

    return numeral


def paragraph_count(words):
    # One paragraph is about 90 words, so a 1-page document's short sections get just one
    return max(1, min(5, round(words / 90)))


def pair_count(words):
    # A question with a 2 to 4 sentence answer runs to about 70 words
    return max(2, min(8, round(words / 70)))


def turn_count(words):
    # A spoken turn of 1 to 4 sentences runs to about 40 words
    return max(3, min(14, round(words / 40)))


def unit_count(unit, words):
    return {"paragraphs": paragraph_count, "pairs": pair_count, "turns": turn_count}[unit](words)


def word_count(texts):
    return sum(len(text.split()) for text in texts)


def clean_text(text, language_code):
    text = str(text).replace("。", FULL_STOPS.get(language_code, "."))

    for wide, narrow in WIDE_PUNCTUATION.items():
        text = text.replace(wide, narrow)

    text = MARKDOWN.sub("", text.strip())
    text = ITALICS.sub(r"\1", text)
    text = REPEATED_STOPS.sub(r"\1", text)

    if language_code != "eng":
        text = drop_english_glosses(text, language_code)

    return " ".join(text.split())


BRACKETED = re.compile(r"\s*\(([^()]*)\)")


def drop_english_glosses(text, language_code):
    # "ईमेल (Email)" -> "ईमेल". The term is already translated, so the English in brackets is redundant
    def gloss(match):
        letters = [c for c in match.group(1) if c.isalpha()]
        before = text[:match.start()].rstrip().rstrip("'\"‘’“”")

        if letters and all(in_script(c, "eng") for c in letters) and before and in_script(before[-1], language_code):
            return ""

        return match.group(0)

    return BRACKETED.sub(gloss, text)


def clean_label(text, language_code):
    # Headings and list items: also drop numbering and bullets the model added
    return LIST_MARKER.sub("", clean_text(text, language_code)).strip()


def drop_section_number(heading, position):
    # Only strip the numeral for this position, so "C. elegans" survives as section 3
    return re.sub(rf"^{to_roman(position)}\s*[.):]\s+", "", heading, flags=re.IGNORECASE).strip()


def in_language(text, language_code):
    return script_share(text, language_code) >= MIN_SCRIPT_SHARE and not has_foreign_letters(text, language_code)


def sentence_count(text):
    return len([sentence for sentence in SENTENCE_END.split(text) if sentence.strip()])


def stray_latin_words(text, language_code):
    # Lowercase Latin words in a non-English text are slips like romanised Hindi ("jiska"),
    # while names and acronyms (Newton, GW) start with a capital and are allowed.
    # Split at hyphens too, to catch English glued to a case ending ("monsoon-ஐ")
    if language_code == "eng":
        return []

    words = (word.strip(PUNCTUATION_AROUND_WORDS) for word in re.split(r"[\s\-‐–]+", text))
    return [word for word in words if len(word) >= 3 and word.islower() and all(in_script(c, "eng") for c in word)]


def parse_json(raw):
    if not raw:
        return None

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None

    return data if isinstance(data, dict) else None


def language_rule(language_code):
    language = LANG_CODE_MAP[language_code]
    rule = f"Write every word in {language}, in {SCRIPT_NAMES[language_code]} script, apart from names, acronyms and numbers."

    if language_code != "eng":
        rule += " Don't add English translations in brackets."

    return rule


def as_mix(language):
    return {language: 100} if isinstance(language, str) else dict(language)


def section_languages(count, mix):
    # Spread each language's sections evenly instead of grouping them
    counts = allocate_counts(count, mix)
    order = list(mix)
    used = dict.fromkeys(order, 0)
    languages = []

    for i in range(count):
        open_codes = [code for code in order if used[code] < counts[code]]
        code = max(open_codes, key=lambda c: (counts[c] * (i + 1) / count - used[c], -order.index(c)))
        used[code] += 1
        languages.append(code)

    return languages


def outline_language_rule(languages, noun="article"):
    if len(set(languages)) == 1:
        return f"{language_rule(languages[0])} This applies to the title, headings and summaries."

    per_section = "\n".join(
        f"{i}. {LANG_CODE_MAP[code]} ({SCRIPT_NAMES[code]} script)" for i, code in enumerate(languages, 1)
    )

    return f"""The {noun} switches language between sections. Write the title in {LANG_CODE_MAP[languages[0]]}, and
write each section's heading and summary entirely in the language listed for it, apart from names, acronyms and
numbers:
{per_section}"""


def outline_schema(count, elements=True, speakers=False):
    properties = {"heading": {"type": "string"}, "summary": {"type": "string"}}

    if elements:
        properties["element"] = {"type": "string", "enum": ["table", "list", "none"]}

    schema = {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "sections": {
                "type": "array",
                "minItems": count,
                "maxItems": count,
                "items": {"type": "object", "properties": properties, "required": list(properties)}
            }
        },
        "required": ["title", "sections"]
    }

    if speakers:
        speaker = {"type": "object", "properties": {"name": {"type": "string"}, "role": {"type": "string"}},
                   "required": ["name", "role"]}
        schema["properties"]["speakers"] = {"type": "array", "items": speaker, "minItems": 2, "maxItems": 3}
        schema["required"].append("speakers")

    return schema


def elements_wanted(count):
    return max(1, round(max(1, count - 2) / 3))


def outline_prompt(topic, pages, count, languages, doc_type="article"):
    kind = DOCUMENT_TYPES[doc_type]
    summary_length = " (under 15 words)" if is_long(count) else ""

    if kind["elements"]:
        wanted = elements_wanted(count)
        parts = f"""- For each section give a short heading, a one-sentence summary of what it covers{summary_length}, and an "element":
  "table" if the section has facts that fit rows and columns (comparisons, figures, timelines, types),
  "list" if it has steps, examples, causes, effects or tips, otherwise "none".
- In the sections between the first and the last, use "table" for exactly {wanted} and "list" for exactly {wanted},
  spread through the {kind['noun']} rather than side by side. Every other section is "none"."""
    else:
        parts = f"- For each section give a short heading and a one-sentence summary of what it covers{summary_length}."

    if kind["unit"] == "turns":
        parts += ('\n- Name 2 or 3 speakers ("speakers") with a short role for each, such as a farmer and a soil '
                  "scientist. Write the names and roles in the same language as the title.")

    return f"""
Plan a {pages}-page {kind['noun']} about "{topic}" {kind['reader']}.

Plan exactly {count} sections:
- {kind['structure']}
{parts}
- Don't number the headings.

{outline_language_rule(languages, kind['noun'])}
Return only JSON.
"""


def ensure_variety(plans):
    # Models tend to give either one table or one in every section, so even it out
    middle = range(1, len(plans) - 1) if len(plans) > 2 else range(len(plans))
    wanted = elements_wanted(len(plans))

    def placed(element):
        return [i for i, plan in enumerate(plans) if plan["element"] == element]

    def gap(index, element):
        return min((abs(index - i) for i in placed(element) if i != index), default=len(plans))

    for element in ("table", "list"):
        # Intro and conclusion stay plain; trim the rest to evenly spaced picks
        inside = [i for i in placed(element) if i in middle]

        if len(inside) > wanted:
            keep = {inside[int((k + 0.5) * len(inside) / wanted)] for k in range(wanted)}
        else:
            keep = set(inside)

        for i in placed(element):
            if i not in keep:
                plans[i]["element"] = "none"

    for element in ("table", "list"):
        while len(placed(element)) < wanted:
            spare = [i for i in middle if plans[i]["element"] == "none"]

            if not spare:
                break

            # Pick the spot furthest from the others
            best = max(gap(i, element) for i in spare)
            spare = [i for i in spare if gap(i, element) == best]
            plans[spare[len(spare) // 2]]["element"] = element

    return plans


def parse_outline(raw, count, languages, doc_type="article"):
    languages = [languages] * count if isinstance(languages, str) else languages
    elements = DOCUMENT_TYPES[doc_type]["elements"]
    data = parse_json(raw)

    if not data or not isinstance(data.get("sections"), list):
        return None

    plans = []

    for section in data["sections"][:count]:
        if not isinstance(section, dict):
            continue

        code = languages[len(plans)]
        heading = drop_section_number(clean_label(section.get("heading", ""), code), len(plans) + 1)
        summary = clean_text(section.get("summary", ""), code)
        element = section.get("element") if elements and section.get("element") in ("table", "list") else "none"

        if heading:
            plans.append({"heading": heading, "summary": summary, "element": element, "language": code})

    title = clean_label(data.get("title", ""), languages[0])
    labels = [(title, languages[0])] + [(plan["heading"], plan["language"]) for plan in plans]

    # Check each heading on its own, so one mixed-up heading ("सolar Energy") can't hide among good ones
    if len(plans) < count or not title or not all(
        in_language(label, code) and not stray_latin_words(label, code) for label, code in labels
    ):
        return None

    outline = {"title": title, "sections": ensure_variety(plans) if elements else plans}

    if DOCUMENT_TYPES[doc_type]["unit"] == "turns":
        outline["speakers"] = parse_speakers(data.get("speakers"), languages[0])

        if len(outline["speakers"]) < 2:
            return None

    return outline


def parse_speakers(speakers, language_code):
    found = {}

    for speaker in speakers if isinstance(speakers, list) else []:
        if isinstance(speaker, dict):
            name = clean_label(speaker.get("name", ""), language_code)

            if name and name not in found:
                found[name] = clean_text(speaker.get("role", ""), language_code)

    return [{"name": name, "role": role} for name, role in found.items()][:3]


def make_outline(topic, pages, mix, model, doc_type="article"):
    count = section_count(pages)
    languages = section_languages(count, mix)
    prompt = outline_prompt(topic, pages, count, languages, doc_type)
    kind = DOCUMENT_TYPES[doc_type]
    schema = outline_schema(count, kind["elements"], kind["unit"] == "turns")

    for _ in range(ATTEMPTS):
        # About 100 tokens per section in the heaviest scripts
        raw = ask(prompt, model, schema, max(2000, 100 * count), context_for(count))
        outline = parse_outline(raw, count, languages, doc_type)

        if outline:
            return outline

    names = " and ".join(LANG_CODE_MAP[code] for code in mix)

    raise ValueError(
        f"The model could not plan a {names} outline after {ATTEMPTS} tries. "
        "Try another model, for example one from the Gemma family for South Asian languages."
    )


def section_schema(paragraphs, element):
    properties = {
        "paragraphs": {"type": "array", "items": {"type": "string"}, "minItems": paragraphs, "maxItems": paragraphs}
    }

    if element == "list":
        properties["items"] = {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 6}

    if element == "table":
        properties["table"] = {
            "type": "object",
            "properties": {
                "headers": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 4},
                "rows": {
                    "type": "array",
                    "minItems": 3,
                    "maxItems": 6,
                    "items": {"type": "array", "items": {"type": "string"}}
                }
            },
            "required": ["headers", "rows"]
        }

    return {"type": "object", "properties": properties, "required": list(properties)}


def turns_schema(turns, names):
    turn = {
        "type": "object",
        "properties": {"speaker": {"type": "string", "enum": names}, "text": {"type": "string"}},
        "required": ["speaker", "text"]
    }

    return {
        "type": "object",
        "properties": {"turns": {"type": "array", "items": turn, "minItems": turns, "maxItems": turns}},
        "required": ["turns"]
    }


def pairs_schema(pairs):
    pair = {
        "type": "object",
        "properties": {"question": {"type": "string"}, "answer": {"type": "string"}},
        "required": ["question", "answer"]
    }

    return {
        "type": "object",
        "properties": {"pairs": {"type": "array", "items": pair, "minItems": pairs, "maxItems": pairs}},
        "required": ["pairs"]
    }


ELEMENT_RULES = {
    "list": '- Also give a bullet list ("items") of 3 to 6 short points, under 15 words each, '
            "that add details the paragraphs don't already give.",
    "table": '- Also give a table ("table") with 2 to 4 columns and 3 to 6 rows of specific facts or figures. '
             "Every row has one cell per column.",
    "none": ""
}


def section_prompt(outline, index, size, words, language_code, doc_type="article"):
    # size is the number of paragraphs, or of question and answer pairs in a Q&A
    kind = DOCUMENT_TYPES[doc_type]
    plan = outline["sections"][index]

    # Long outlines list headings only, to keep the prompt small
    long = is_long(len(outline["sections"]))
    contents = "\n".join(
        f"{i}. {section['heading']}" + ("" if long else f": {section['summary']}")
        for i, section in enumerate(outline["sections"], 1)
    )

    if kind["unit"] == "pairs":
        body = (f'- Write {size} questions ("pairs"), each with an answer of 2 to 4 complete sentences, '
                f"about {words} words in total.")
    elif kind["unit"] == "turns":
        speakers = ", ".join(f"{speaker['name']} ({speaker['role']})" for speaker in outline["speakers"])
        body = (f"- The speakers are {speakers}.\n"
                f'- Write the next {size} turns ("turns"), about {words} words in total. Each turn gives the '
                "speaker's name exactly as listed and what they say, in 1 to 4 sentences. The speakers take turns, "
                "and nobody speaks twice in a row.")
    else:
        body = f"- Write {size} paragraphs, about {words} words in total. Each paragraph has 4 to 6 complete sentences."

    return f"""
You are writing one section of the {kind['noun']} "{outline['title']}".

Outline of the whole {kind['noun']}:
{contents}

Write section {index + 1}, "{plan['heading']}". It covers: {plan['summary']}

{body}
- {kind['style']}
- Don't repeat the heading, and don't start with phrases like "In this section".
{ELEMENT_RULES[plan['element']]}
- {language_rule(language_code)}
- Plain text only, no markdown.
Return only JSON.
"""


def clean_table(table, language_code):
    if not isinstance(table, dict):
        return None

    headers = [clean_text(h, language_code) for h in table.get("headers") or []]
    headers = [h for h in headers if h]
    rows = []

    for row in table.get("rows") or []:
        if not isinstance(row, list):
            continue

        cells = [clean_text(cell, language_code) for cell in row]
        cells = (cells + [""] * len(headers))[:len(headers)]

        if any(cells):
            rows.append(cells)

    return {"headers": headers, "rows": rows}


def parse_section(raw, plan, language_code, unit="paragraphs"):
    data = parse_json(raw)

    if not data:
        return None

    paragraphs = [clean_text(p, language_code) for p in data.get("paragraphs") or [] if isinstance(p, str)]
    items = [clean_label(item, language_code) for item in data.get("items") or [] if isinstance(item, str)]

    section = {
        "heading": plan["heading"],
        "paragraphs": [p for p in paragraphs if p],
        "list": [item for item in items if item] if plan["element"] == "list" else [],
        "table": clean_table(data.get("table"), language_code) if plan["element"] == "table" else None
    }

    if unit == "pairs":
        section["pairs"] = clean_pairs(data.get("pairs"), language_code)

    if unit == "turns":
        section["turns"] = clean_turns(data.get("turns"), language_code)

    return section


def clean_pairs(pairs, language_code):
    cleaned = []

    for pair in pairs if isinstance(pairs, list) else []:
        if not isinstance(pair, dict):
            continue

        question = clean_label(pair.get("question", ""), language_code)
        answer = clean_text(pair.get("answer", ""), language_code)

        if question and answer:
            cleaned.append({"question": question, "answer": answer})

    return cleaned


def clean_turns(turns, language_code):
    cleaned = []

    for turn in turns if isinstance(turns, list) else []:
        if not isinstance(turn, dict):
            continue

        speaker = clean_label(turn.get("speaker", ""), language_code)
        text = clean_text(turn.get("text", ""), language_code)

        if speaker and text:
            cleaned.append({"speaker": speaker, "text": text})

    return cleaned


def section_text(section):
    # Everything a reader sees in the section's body, for the language checks. Speaker names are left out,
    # because in a mixed document they keep the script of the title
    pairs = section.get("pairs") or []
    turns = section.get("turns") or []
    return (section["paragraphs"] + [text for pair in pairs for text in (pair["question"], pair["answer"])]
            + [turn["text"] for turn in turns])


def section_problems(section, plan, size, language_code, words=None, speakers=None):
    problems = []
    body = section_text(section)

    if not body or not in_language(" ".join(body), language_code):
        problems.append("wrong language")

    if words and word_count(body) < MIN_WORD_SHARE * words:
        problems.append("too short")

    if "turns" in section:
        if len(section["turns"]) < size:
            problems.append("too few turns")

        said = {turn["speaker"] for turn in section["turns"]}

        if speakers and not said <= set(speakers):
            problems.append("unknown speaker")
        elif len(said) < 2:
            problems.append("only one speaker")
    elif "pairs" in section:
        if len(section["pairs"]) < size:
            problems.append("too few questions")

        if any(sentence_count(pair["answer"]) < MIN_ANSWER_SENTENCES for pair in section["pairs"]):
            problems.append("answers too short")
    else:
        if len(section["paragraphs"]) < size:
            problems.append("too few paragraphs")

        if any(sentence_count(p) < MIN_PARAGRAPH_SENTENCES for p in section["paragraphs"]):
            problems.append("paragraphs too short")

    if stray_latin_words(" ".join(body + section["list"]), language_code):
        problems.append("stray Latin words")

    if plan["element"] == "list" and len(section["list"]) < 3:
        problems.append("list too short")

    table = section["table"]

    if plan["element"] == "table" and (not table or len(table["headers"]) < 2 or len(table["rows"]) < 2):
        problems.append("table incomplete")
    elif table and not short_texts_in_language(table["headers"] + sum(table["rows"], []), language_code):
        problems.append("table in wrong language")

    if section["list"] and not short_texts_in_language(section["list"], language_code):
        problems.append("list in wrong language")

    return problems


def short_texts_in_language(texts, language_code):
    # Cells and list items are short and often just names ("Apollo 11"), so a majority is enough
    text = " ".join(texts)

    if not any(c.isalpha() for c in text):
        return True

    return (
        script_share(text, language_code) >= SHORT_TEXT_SCRIPT_SHARE
        and not has_foreign_letters(text, language_code)
        and not stray_latin_words(text, language_code)
    )


def strip_foreign_letters(section, language_code):
    # Some models sprinkle a few Thai or Chinese characters into otherwise clean text
    def strip(text):
        kept = "".join(
            c for c in text
            if in_script(c, language_code) or in_script(c, "eng") or unicodedata.category(c)[0] in "NPSZ"
            or unicodedata.category(c) == "Cf"  # zero-width joiners that Indic scripts need
        )
        return " ".join(kept.split())

    table = section["table"]
    stripped = {
        **section,
        "paragraphs": [strip(p) for p in section["paragraphs"]],
        "list": [strip(item) for item in section["list"]],
        "table": {"headers": [strip(h) for h in table["headers"]],
                  "rows": [[strip(cell) for cell in row] for row in table["rows"]]} if table else None
    }

    if "pairs" in section:
        stripped["pairs"] = [{"question": strip(p["question"]), "answer": strip(p["answer"])} for p in section["pairs"]]

    if "turns" in section:
        stripped["turns"] = [{"speaker": t["speaker"], "text": strip(t["text"])} for t in section["turns"]]

    return stripped


def write_section(outline, index, words, language_code, model, doc_type="article", progress=None):
    plan = outline["sections"][index]
    unit = DOCUMENT_TYPES[doc_type]["unit"]
    size = unit_count(unit, words)
    speakers = [speaker["name"] for speaker in outline.get("speakers", [])]
    prompt = section_prompt(outline, index, size, words, language_code, doc_type)
    schema = {
        "paragraphs": lambda: section_schema(size, plan["element"]),
        "pairs": lambda: pairs_schema(size),
        "turns": lambda: turns_schema(size, speakers),
    }[unit]()
    tries = []

    for _ in range(ATTEMPTS):
        raw = ask(prompt, model, schema, 3000, context_for(len(outline["sections"])))
        section = parse_section(raw, plan, language_code, unit)

        if section is None:
            continue

        problems = section_problems(section, plan, size, language_code, words, speakers)

        if not problems:
            return section

        tries.append((section, problems))

    # Never fall back to a try in the wrong language while one in the right language exists
    usable = [(section, problems) for section, problems in tries if "wrong language" not in problems]

    if not usable:
        for section, _ in tries:
            section = strip_foreign_letters(section, language_code)
            problems = section_problems(section, plan, size, language_code, words, speakers)

            if "wrong language" not in problems:
                usable.append((section, problems + ["stray letters from another script removed"]))

    if not usable:
        raise ValueError(
            f"The model could not write the section \"{plan['heading']}\" in {LANG_CODE_MAP[language_code]} "
            f"after {ATTEMPTS} tries. Try another model."
        )

    best, best_problems = min(usable, key=lambda attempt: len(attempt[1]))
    (progress or print_progress)({
        "event": "warning",
        "message": f"kept the best of {ATTEMPTS} tries for \"{plan['heading']}\" ({', '.join(best_problems)})"
    })

    # Keep the parts that passed, so the document stays well formed
    if "table incomplete" in best_problems or "table in wrong language" in best_problems:
        best["table"] = None

    if "list too short" in best_problems or "list in wrong language" in best_problems:
        best["list"] = []

    return best


def ask(prompt, model, schema, max_tokens, context=None):
    options = {"context": context} if context else {}
    raw = call_llm(prompt, model, schema=schema, temperature=TEMPERATURE, max_tokens=max_tokens, **options)

    if raw is None:
        raise RuntimeError("Could not get a reply from Ollama. Is it running?")

    return raw


def document_stats(document):
    sections = document["sections"]

    return {
        "sections": len(sections),
        "words": sum(len(text.split()) for section in sections for text in section_text(section)),
        "lists": sum(bool(section.get("list")) for section in sections),
        "tables": sum(bool(section.get("table")) for section in sections),
        "questions": sum(len(section.get("pairs") or []) for section in sections),
        "turns": sum(len(section.get("turns") or []) for section in sections),
    }


def print_progress(event):
    # CLI progress output; the web app passes its own callback
    if event["event"] == "outline":
        print(f"Outline ready: \"{event['title']}\", {len(event['sections'])} sections")
    elif event["event"] == "writing":
        print(f"  Writing section {event['index'] + 1} of {event['count']}: {event['heading']}")
    elif event["event"] == "warning":
        print(f"  Warning: {event['message']}")


def generate_document(topic, pages, language, model, doc_type="article", progress=print_progress):
    mix = as_mix(language)
    outline = make_outline(topic, pages, mix, model, doc_type)
    count = len(outline["sections"])
    words = pages * WORDS_PER_PAGE // count

    progress({"event": "outline", "title": outline["title"], "speakers": outline.get("speakers", []), "sections": [
        {"heading": plan["heading"], "language": plan["language"], "element": plan["element"]}
        for plan in outline["sections"]
    ]})

    sections = []

    for index, plan in enumerate(outline["sections"]):
        progress({"event": "writing", "index": index, "count": count, "heading": plan["heading"]})
        # Don't let a table eat more than a third of a short section
        budget = words - min(ELEMENT_WORDS[plan["element"]], words // 3)
        section = write_section(outline, index, budget, plan["language"], model, doc_type, progress)
        sections.append({**section, "language": plan["language"]})
        progress({"event": "section", "index": index, "section": sections[-1]})

    document = {"title": outline["title"], "topic": topic, "type": doc_type, "pages": pages,
                "language": ",".join(mix), "sections": sections}

    if "speakers" in outline:
        document["speakers"] = outline["speakers"]

    if len(mix) > 1:
        document["mix"] = mix

    return document

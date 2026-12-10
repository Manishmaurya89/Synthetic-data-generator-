import argparse

from document import DOCUMENT_TYPES, MAX_PAGES, document_stats, generate_document
from generator import generate_sentences
from models import choose_model, resolve_model
from mixer import allocate_counts, mix_languages
from exports import FORMATS as DOCUMENT_FORMATS, save_document
from output import save_txt, save_json, save_csv, save_pdf
from config import DEFAULT_MODEL, LANG_CODE_MAP, OUTPUT_DIR

FORMATS = ("txt", "json", "csv", "pdf")
DOCUMENT = "document"
DEFAULT_PAGES = 2


def run_system(language_codes, total_samples, mix_ratio, format_type, topic, model):
    if len(language_codes) == 1:
        counts = {language_codes[0]: total_samples}
    else:
        counts = allocate_counts(total_samples, mix_ratio)

    language_data = {}

    for code, count in counts.items():
        if count > 0:
            print(f"Generating sentences for: {LANG_CODE_MAP[code]}...")
            language_data[code] = generate_sentences(code, count, topic, model)

    data = mix_languages(language_data)

    if not data:
        print("No sentences were generated. Is Ollama running?")
        return

    if len(data) < total_samples:
        print(f"Warning: the dataset has {len(data)} of the {total_samples} samples requested")

    if format_type == "txt":
        save_txt(data)
    elif format_type == "json":
        save_json(data)
    elif format_type == "csv":
        save_csv(data)
    elif format_type == "pdf":
        save_pdf(data, topic)
    else:
        print("Invalid format selected!")
        return

    print(f"{format_type.upper()} dataset generated successfully in {OUTPUT_DIR}")


def describe_mix(mix):
    if len(mix) == 1:
        return LANG_CODE_MAP[next(iter(mix))]

    return " and ".join(f"{percent}% {LANG_CODE_MAP[code]}" for code, percent in mix.items())


def run_document(mix, topic, pages, model, doc_type="article"):
    noun = DOCUMENT_TYPES[doc_type]["noun"]
    print(f"\nWriting a {pages}-page {describe_mix(mix)} {noun} about \"{topic}\"...")

    if pages > 10:
        print("Long documents take a while: roughly a minute a page with a mid-size model.")

    document = generate_document(topic, pages, mix, model, doc_type)

    save_document(document)

    stats = document_stats(document)
    unit = DOCUMENT_TYPES[doc_type]["unit"]
    shown = ["sections", "words"]
    shown += ["lists", "tables"] if DOCUMENT_TYPES[doc_type]["elements"] else []
    shown += ["questions"] if unit == "pairs" else ["turns"] if unit == "turns" else []

    summary = ", ".join(f"{stats[key]} {key[:-1] if stats[key] == 1 else key}" for key in shown)
    print(f"\n\"{document['title']}\": {summary}")

    if len(mix) > 1:
        sections = document["sections"]
        per_language = [
            f"{sum(section.get('language') == code for section in sections)} in {LANG_CODE_MAP[code]}" for code in mix
        ]
        print(f"Sections: {', '.join(per_language)}")
    print(f"Saved document.{', .'.join(DOCUMENT_FORMATS)} in {OUTPUT_DIR}")


def to_int(value, min_value):
    try:
        number = int(str(value).strip())
    except ValueError:
        raise ValueError(f"Expected a whole number, got: {value!r}")

    if number < min_value:
        raise ValueError(f"Expected a number of at least {min_value}, got: {number}")

    return number


def parse_languages(text):
    # Duplicates removed, order kept
    language_codes = list(dict.fromkeys(
        code.strip().lower()
        for code in text.split(",")
        if code.strip()
    ))

    if not language_codes:
        raise ValueError("Enter at least one language code")

    for code in language_codes:
        if code not in LANG_CODE_MAP:
            raise ValueError(f"Unsupported language code: {code}")

    return language_codes


def parse_format(text, formats=FORMATS):
    format_type = text.strip().lower()

    if format_type not in formats:
        raise ValueError(f"Invalid format: {format_type!r}. Choose one of: {', '.join(formats)}")

    return format_type


def parse_document_languages(text, percents=None):
    language_codes = parse_languages(text)

    if len(language_codes) == 1:
        return {language_codes[0]: 100}

    return parse_mix(language_codes, percents) if percents else even_mix(language_codes)


def parse_pages(value):
    pages = to_int(value, 1)

    if pages > MAX_PAGES:
        raise ValueError(f"A document can be at most {MAX_PAGES} pages, got: {pages}")

    return pages


def parse_doc_type(text):
    doc_type = text.strip().lower().replace("&", "")

    if doc_type not in DOCUMENT_TYPES:
        raise ValueError(f"Unknown document type: {text.strip()!r}. Choose one of: {', '.join(DOCUMENT_TYPES)}")

    return doc_type


def parse_topic(text):
    topic = text.strip()

    if not topic:
        raise ValueError("Topic cannot be empty")

    return topic


def parse_mix(language_codes, percents):
    if len(percents) != len(language_codes):
        raise ValueError(f"Give one percentage per language ({len(language_codes)}), got {len(percents)}")

    total = sum(percents)

    if total != 100:
        raise ValueError(f"Total percentage must equal 100, got {total}")

    return dict(zip(language_codes, percents))


def even_mix(language_codes):
    """Split 100% as evenly as possible, giving any remainder to the first languages."""
    base, extra = divmod(100, len(language_codes))
    return {code: base + (1 if i < extra else 0) for i, code in enumerate(language_codes)}


def get_user_input():
    print("\nSupported language codes:")
    print(", ".join(LANG_CODE_MAP.keys()))

    language_codes = parse_languages(input("\nEnter language code(s) (e.g. eng or eng,hin): "))

    total_samples = to_int(input("Enter number of samples: "), 1)

    topic = parse_topic(input("Enter topic: "))

    format_type = parse_format(input(f"Format ({'/'.join(FORMATS)}): "))

    mix_ratio = {}
    if len(language_codes) > 1:
        print("\nEnter percentage for each language (must sum to 100):")
        percents = [to_int(input(f"  {code} (%): "), 0) for code in language_codes]
        mix_ratio = parse_mix(language_codes, percents)

    return language_codes, total_samples, mix_ratio, format_type, topic


def ask_wants_document():
    print("\nWhat do you want to make?")
    print("  1. Sentence dataset: one sentence per line, as TXT, JSON, CSV or PDF")
    print("  2. Document: an article, report, story, Q&A or conversation, as PDF, Word, JSON and more")

    choice = input("Choice [1]: ").strip() or "1"

    if choice not in ("1", "2"):
        raise ValueError(f"Choose 1 or 2, got: {choice!r}")

    return choice == "2"


def ask_doc_type():
    print("\nWhat kind of document?")
    types = list(DOCUMENT_TYPES)

    for number, key in enumerate(types, 1):
        print(f"  {number}. {DOCUMENT_TYPES[key]['name']}: {DOCUMENT_TYPES[key]['description']}")

    choice = input("Choice [1]: ").strip() or "1"

    if choice not in [str(n) for n in range(1, len(types) + 1)]:
        raise ValueError(f"Choose a number from 1 to {len(types)}, got: {choice!r}")

    return types[int(choice) - 1]


def get_document_input():
    doc_type = ask_doc_type()

    print("\nSupported language codes:")
    print(", ".join(LANG_CODE_MAP.keys()))

    language_codes = parse_languages(input("\nEnter language code(s) (e.g. eng or hin,eng): "))
    percents = None

    if len(language_codes) > 1:
        print("\nEnter percentage of sections for each language (must sum to 100):")
        percents = [to_int(input(f"  {code} (%): "), 0) for code in language_codes]

    mix = parse_document_languages(",".join(language_codes), percents)
    topic = parse_topic(input("Enter topic: "))
    pages = parse_pages(input(f"Number of pages [{DEFAULT_PAGES}]: ").strip() or DEFAULT_PAGES)

    return mix, topic, pages, doc_type


def document_settings_from_args(args):
    percents = [to_int(p, 0) for p in args.mix.split(",")] if getattr(args, "mix", None) else None
    mix = parse_document_languages(args.langs, percents)
    topic = parse_topic(args.topic)
    pages = parse_pages(args.pages or DEFAULT_PAGES)
    doc_type = parse_doc_type(getattr(args, "doc_type", None) or "article")

    return mix, topic, pages, doc_type


def settings_from_args(args):
    language_codes = parse_languages(args.langs)
    total_samples = to_int(args.samples, 1)
    topic = parse_topic(args.topic)
    format_type = parse_format(args.format)

    mix_ratio = {}
    if len(language_codes) > 1:
        if args.mix:
            mix_ratio = parse_mix(language_codes, [to_int(p, 0) for p in args.mix.split(",")])
        else:
            mix_ratio = even_mix(language_codes)

    return language_codes, total_samples, mix_ratio, format_type, topic


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate synthetic sentence datasets or structured documents with a local LLM in Ollama. "
                    "Run without options to answer the questions interactively.",
        epilog=f"Language codes: {', '.join(LANG_CODE_MAP)}. "
               'Examples: python main.py --langs hin,eng --mix 60,40 --samples 500 --topic "water cycle" --format json  |  '
               'python main.py --format document --doc-type story --langs hin,eng --mix 50,50 --topic "water cycle" --pages 3'
    )
    parser.add_argument("--model", help=f"Ollama model to use (default: {DEFAULT_MODEL})")
    parser.add_argument("--langs", help="language codes, comma-separated, e.g. hin,eng")
    parser.add_argument("--samples", help="number of sentences to generate")
    parser.add_argument("--topic", help="what the sentences or document should be about")
    parser.add_argument("--format", help=f"output format: {', '.join(FORMATS)}, or {DOCUMENT} for a structured document")
    parser.add_argument("--mix", help="percentage per language in --langs order, e.g. 60,40 (default: even split); "
                                        "for a document, the share of sections")
    parser.add_argument("--pages", help=f"document length, about 400 words per page (default: {DEFAULT_PAGES})")
    parser.add_argument("--doc-type", help=f"kind of document: {', '.join(DOCUMENT_TYPES)} (default: article)")

    args = parser.parse_args()

    given = [args.langs, args.samples, args.topic, args.format, args.mix, args.pages, args.doc_type]

    if all(value is None for value in given):
        return args

    if (args.format or "").strip().lower() == DOCUMENT:
        if None in (args.langs, args.topic):
            parser.error("--langs and --topic are required for --format document")

        if args.samples is not None:
            parser.error("--samples is for sentence datasets. Use --pages to set a document's length")

    else:
        if None in (args.langs, args.samples, args.topic, args.format):
            parser.error("--langs, --samples, --topic and --format are all required to run without questions")

        if args.pages is not None or args.doc_type is not None:
            parser.error("--pages and --doc-type only apply to --format document")

    return args


def main():
    args = parse_args()

    print("\n=== Synthetic Data Generator ===")

    try:
        if args.langs is not None:
            model = resolve_model(args.model or DEFAULT_MODEL)
            print(f"Using local model: {model}")

            if parse_format(args.format, FORMATS + (DOCUMENT,)) == DOCUMENT:
                mix, topic, pages, doc_type = document_settings_from_args(args)
                run_document(mix, topic, pages, model, doc_type)
            else:
                run_system(*settings_from_args(args), model)
        else:
            model = resolve_model(args.model) if args.model else choose_model()
            print(f"Using local model: {model}")

            if ask_wants_document():
                mix, topic, pages, doc_type = get_document_input()
                run_document(mix, topic, pages, model, doc_type)
            else:
                run_system(*get_user_input(), model)
    except (RuntimeError, ValueError) as e:
        print(f"Error: {e}")
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nAborted.")

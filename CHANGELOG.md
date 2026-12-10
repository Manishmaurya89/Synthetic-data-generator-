# Changelog

## Unreleased

### Web page

- Write documents from a local web page with `python app.py`: pick the type, languages and their shares, the
  subject, the length and the model, and see how many sections there will be and how they're split between languages
- Watch the document page by page as it's written: each section is typeset when it's done, with thumbnails, an
  enlarged view, an Outline tab showing where every section is up to, and a JSON tab. Wide screens show two pages
  side by side
- Stop a document part way, pick up a running document after reloading the page, and download any format, open or
  delete finished documents from the list under "Documents" (saved in `outputs/web/`)
- Light and dark themes, following the system setting until you switch
- The server only answers on 127.0.0.1, refuses requests from other sites, and writes one document at a time

### Document types

- Choose what to write with `--doc-type` or at the new question: an `article` (as before), a `report` with an
  executive summary, findings and recommendations, a `story` told in scenes with characters and dialogue, a `qa`
  set of question and answer pairs stored as `"pairs"`, or a `conversation` between 2 or 3 named speakers, stored
  as `"speakers"` and per-section `"turns"` in `document.json`
- Check Q&A answers like paragraphs: the right script, no romanised words, at least 2 sentences each
- Check conversation turns too: only the planned speakers, at least two of them in each section
- Retry a section that comes back with less than 70% of the words it was asked for
- Record the type in `document.json` as `"type"`
- Remove single-asterisk markdown italics such as `*Camellia sinensis*`, and full stops typed twice (`।।`)
- Catch English words glued to a case ending with a hyphen, such as "monsoon-ஐ" in Tamil, and retry the section

### Files and page count

- Save every document as PDF, Word (DOCX), JSON, JSONL, Markdown, HTML and plain text. JSONL has one training record
  per section, question and answer pair, or section of a conversation. The Word file uses each script's font and
  lays Urdu out right to left
- Fit the PDF to the number of pages asked for by setting the type up to 20% larger or smaller. A 10-page document
  that came out as 9 pages now has 10. Documents saved by the web page before this are fitted again when first opened
- One-page documents stay on one page: short sections can now be a single paragraph

### Removed

- The MP3 audio format, along with the gTTS dependency. It was the only part of the tool that needed the internet

### Documents

- Generate structured documents from the main tool: choose "Document" at the first question, or pass
  `--format document` with `--pages`
- Write documents in all 13 languages, with right-to-left Urdu in the PDF
- Mix languages in a document with `--langs hin,eng --mix 50,50`: sections take turns by their share, each written,
  checked and typeset in its own language, with the language recorded on every section in `document.json`
- Plan an outline first, then write each section on its own, so length follows the page count and sections don't
  repeat each other
- Write documents of up to 50 pages, with about one section a page past 10 pages and a larger context window so
  long prompts aren't cut off
- Plan bullet lists and tables for about a third of the sections each, spread through the document, and retry any
  section that comes back too short, incomplete or in the wrong script, including its list and table
- Strip "I.", "II." and other section numbers the model adds to headings
- Start a section on a new page only when its heading would sit at the very bottom, so pages no longer end in gaps
- Ask for fewer words in sections with a table or list, so documents land on the page count they were asked for
- Keep a table's header together with its first two rows instead of leaving them alone at the bottom of a page
- Keep the introduction and conclusion as plain text
- Drop English translations in brackets that models add after a translated term, such as "ईमेल (Email)"
- Clean up stray Chinese punctuation and markdown that models slip into the text
- Replace the separate `Synthetic Document Generation/` folder, which only supported English and Hindi

## v1.0.0

The first release of Synthetic Data Generator: free synthetic data from any local LLM.

### Sentence datasets

- Generate unique sentences on any topic in 13 languages: English, Hindi, Bengali, Urdu, Tamil, Telugu, Marathi,
  Gujarati, Punjabi, Malayalam, Kannada, Nepali and Sinhala
- Mix languages by percentage, with counts that always add up exactly
- Export to TXT, JSON, CSV, PDF or MP3 audio with a transcript
- Filter out numbering, intro lines, duplicates and sentences in the wrong language
- Render PDFs in every script, with proper letter shaping and right-to-left Urdu

### Models

- Choose any installed Ollama model from a menu, or download a new one by typing its name
- Set the default model with `OLLAMA_MODEL`

### Automation

- Run without questions using command-line flags (`--langs`, `--samples`, `--topic`, `--format`, `--mix`, `--model`)
- Test suite with GitHub Actions on every push

### Documents

- Generate structured articles with headings, paragraphs, lists and tables as JSON and PDF, in English or Hindi

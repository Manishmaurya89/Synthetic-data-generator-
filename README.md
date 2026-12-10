# Synthetic Data Generator

Make synthetic training data on your own machine with any open-source LLM in Ollama. It's free, and you don't
need an API key.

[![Tests](https://github.com/Manishmaurya89/Synthetic-data-generator-/actions/workflows/tests.yml/badge.svg)](https://github.com/Manishmaurya89/Synthetic-data-generator-/actions/workflows/tests.yml)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![License: MIT](https://img.shields.io/badge/license-MIT-blue)

<p align="center">
  <img src="docs/demo-output.png" width="100%"
       alt="Terminal output of a real run: English and Hindi mixed 50/50, saved as JSON, with the first entries of outputs/dataset.json showing Hindi and English sentences tagged with their language.">
  <br>
  <sub>A real run: English and Hindi mixed 50/50 and saved as JSON.</sub>
</p>

I built this because I needed sentence datasets in Indian languages and kept running into free-tier limits on
hosted APIs. With this tool you pick a model you already have, give it a topic, and get a clean, deduplicated
dataset in any of 13 languages. It can also write whole documents (articles, reports, stories, Q&A sets and
conversations), from the command line or from a web page that shows each page as it's typeset.

<p align="center">
  <img src="docs/web-page.png" width="100%"
       alt="The web page after a real run: a conversation in English and Hindi, 50% each. The form on the left has the document type, the languages with their shares and the subject. On the right, both pages are shown side by side with their thumbnails.">
  <br>
  <sub>The web page: a two-page conversation in English and Hindi, shown as a spread.</sub>
</p>

![Demo: choosing a model and generating an English and Hindi dataset](docs/demo.gif)

## Why run it locally

Hosted APIs charge per token and cap how much you can generate on a free plan. A local model costs nothing once
it's downloaded and only stops when your hardware does. Your prompts and data also stay on your machine, and
nothing needs the internet once the model is downloaded. And you aren't stuck with one provider's catalog: any model in the [Ollama library](https://ollama.com/library) works.

## What it can do

- Write unique sentences on any topic in 13 languages.
- Mix languages by percentage, for example 60% Hindi and 40% English, and the counts always add up exactly.
- Let you pick any installed Ollama model from a menu, or download a new one by typing its name.
- Throw out numbering, intro lines, duplicates and sentences in the wrong language.
- Save to TXT, JSON, CSV or PDF.
- Run without any questions, using command-line flags, so you can script it.
- Render PDFs in every script, with proper letter shaping and right-to-left Urdu.
- Write full documents in any of the 13 languages, or switching language between sections (for example 50% Hindi,
  50% English): articles and reports with bullet lists and tables, stories told in scenes, question-and-answer sets,
  and conversations between named speakers.
- Save every document as PDF, Word (DOCX), JSON, JSONL, Markdown, HTML and plain text. The PDF is fitted to the
  number of pages you asked for.
- Run a local web page for documents, where you pick the type, languages and topic and watch the pages appear as
  each section is written.

## Quick start

1. Install Ollama from [ollama.com/download](https://ollama.com/download) and start it.

2. Clone and set up the project:

   ```bash
   git clone https://github.com/Manishmaurya89/Synthetic-data-generator-.git
   cd Synthetic-data-generator-
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

3. Run it:

   ```bash
   .venv/bin/python main.py
   ```

Pick a model, choose a sentence dataset or a document, and answer a few questions. If you don't have a model yet,
type a name like `llama3` at the model prompt and the tool downloads it for you.

For documents you can use the web page instead: run `.venv/bin/python app.py` and it opens in your browser. See
[The web page](#the-web-page).

## Running it without questions

Pass the settings as flags to use it in scripts and pipelines:

```bash
.venv/bin/python main.py --langs hin,eng --mix 60,40 --samples 500 --topic "water cycle" --format json --model gemma4
.venv/bin/python main.py --format document --langs hin --topic "Renewable energy in India" --pages 3
.venv/bin/python main.py --format document --langs hin,eng --mix 50,50 --topic "History of the internet" --pages 5
.venv/bin/python main.py --format document --doc-type qa --langs tam --topic "How UPI payments work" --pages 2
.venv/bin/python main.py --format document --doc-type conversation --langs eng,hin --topic "Crop rotation" --pages 2
```

| Flag | Meaning | Default |
| --- | --- | --- |
| `--langs` | Language codes, comma-separated | required |
| `--topic` | What the sentences or document are about | required |
| `--format` | `txt`, `json`, `csv`, `pdf`, or `document` for a structured document | required |
| `--samples` | Number of sentences (sentence datasets only) | required |
| `--mix` | Percentage per language, in `--langs` order. For a document, the share of sections in each language | even split |
| `--pages` | Document length, about 400 words a page, up to 50 (documents only) | `2` |
| `--doc-type` | `article`, `report`, `story`, `qa` or `conversation` (documents only) | `article` |
| `--model` | Ollama model to use | `llama3` |

Run `python main.py --help` for the full list.

## Choosing a model

Every interactive run starts with a menu of the models you already have. Pick one by number, press Enter for the
default, or type any name from the [Ollama library](https://ollama.com/library) to download it right there:

```
Local Ollama models:
  1. gemma4-32k:latest  (9.6 GB)
  2. llama3:latest  (4.7 GB)
Type a number, or any model name from ollama.com/library to download it.
Model [llama3:latest]: qwen2.5
'qwen2.5' is not downloaded. Download it now? (y/n): y

Downloading qwen2.5. Large models can take a while...
  qwen2.5 is ready.
```

To change which model Enter picks, set `OLLAMA_MODEL`:

```bash
OLLAMA_MODEL=gemma4 .venv/bin/python main.py
```

Some advice from using it:

- `llama3` (4.7 GB) is a good place to start. It's fast and strong in English.
- For South Asian languages, try a different model. When I asked for 27 Urdu sentences, llama3 gave 9 that passed
  the language check, while a Gemma 4 model gave all 27. If you see a warning that a language came up short,
  switch models.
- Match the model to your RAM. Roughly 8 GB for 7–8B models, 16 GB for 13–14B and 32 GB for 30B and up. Bigger
  models write richer, more varied sentences; smaller ones finish faster.

## Supported languages

| Code | Language | Code | Language | Code | Language |
| --- | --- | --- | --- | --- | --- |
| `eng` | English | `tel` | Telugu | `mal` | Malayalam |
| `hin` | Hindi | `mar` | Marathi | `kan` | Kannada |
| `ben` | Bengali | `guj` | Gujarati | `nep` | Nepali |
| `urd` | Urdu | `pan` | Punjabi | `sin` | Sinhala |
| `tam` | Tamil | | | | |

## Output formats

Every file is saved in `outputs/`.

| Format | File | Contents |
| --- | --- | --- |
| `txt` | `dataset.txt` | One sentence per line |
| `json` | `dataset.json` | `[{"text": "...", "language": "hin"}, ...]` |
| `csv` | `dataset.csv` | `text` and `language` columns |
| `pdf` | `dataset.pdf` | The topic as a title, then every sentence in its script's own font |
| `document` | `document.pdf`, `.docx`, `.json`, `.jsonl`, `.md`, `.html` and `.txt` | A full document: title and sections with headings, then paragraphs, bullet lists and tables, question and answer pairs, or conversation turns. Each section records its language |

## Example output

The [`examples/`](examples) folder has real, unedited datasets made with this tool: 25 sentences in each of the 13
languages, a mixed Hindi and English dataset in JSON and CSV, and the full PDF.

## How it works

```
Topic + languages + model
  -> Prompt the local LLM in each language, in that language
  -> Clean    strip numbering, bullets and intro lines
  -> Check    keep only sentences written in the right script
  -> Dedupe   drop repeats, then ask again until there are enough unique sentences
  -> Mix      split the samples by your percentages and shuffle
  -> Export   TXT, JSON, CSV or PDF
```

A few rules keep the data clean. Every sentence in a dataset is unique. If the model can't come up with enough,
you get a warning and a smaller dataset, never one padded with repeats. At least 70% of the letters in each
sentence must be in that language's own script, and a sentence with stray letters from any third script is
rejected. Mixed datasets always add up to exactly the number of samples you asked for.

## Generating structured documents

If you need whole documents instead of sentences, choose "Document" at the first question, pass
`--format document`, or use [the web page](#the-web-page). Pick one of five kinds:

| Type | What you get |
| --- | --- |
| `article` | An introduction, sections that each cover a different aspect, and a conclusion, with bullet lists and tables where they fit. Every outline plans at least one of each |
| `report` | An executive summary, one finding per section backed by figures, and recommendations, with lists and tables |
| `story` | Scenes in order, with named characters and dialogue, kept consistent with the outline |
| `qa` | Questions grouped by theme from basic to advanced, each answered in 2 to 4 sentences. In `document.json` each section has `"pairs": [{"question": "...", "answer": "..."}]`, ready for instruction tuning |
| `conversation` | A dialogue between 2 or 3 named speakers with different roles, one stage of the conversation per section. The outline names the speakers (`"speakers": [{"name": "...", "role": "..."}]`) and each section has `"turns": [{"speaker": "...", "text": "..."}]` |

The JSON records exactly what's in the PDF, so each pair works as test data for document parsers, text extraction
and RAG pipelines. The other files hold the same text:

| File | Contents |
| --- | --- |
| `document.pdf` | Typeset in each script's own font, with the type set up to 20% larger or smaller so it lands on the page count you asked for |
| `document.docx` | The same structure as a Word document, with the right fonts and right-to-left Urdu |
| `document.json` | The whole document, as above |
| `document.jsonl` | One record per line: a section with its paragraphs, list and table, one question and answer pair, or one section of a conversation with its turns |
| `document.md`, `.html`, `.txt` | Markdown, a standalone web page and plain text |

```
Topic + language + pages
  -> Plan    the model outlines the sections and picks which ones need a list or a table
  -> Write   each section on its own, with the whole outline in view so sections don't repeat each other
  -> Check   enough paragraphs, answers or turns, at least 70% of the words asked for, the right script,
             no romanised words, a full list or table
  -> Retry   any section that fails a check, up to 3 times
  -> Export  PDF fitted to the page count, DOCX, JSON, JSONL, Markdown, HTML and TXT
```

Each page asks for about 400 words, split over more sections as the document grows: 4 sections for one page, 10 for
8 to 10 pages, and one section a page beyond that, up to 50 pages. The model writes the facts, so treat them as synthetic: they read well but aren't checked.

## The web page

```bash
.venv/bin/python app.py
```

<p align="center">
  <img src="docs/web-page-dark.png" width="100%"
       alt="The web page in its dark theme, with a 10-page story open: pages 1 and 2 are shown side by side next to the form.">
  <br>
  <sub>The dark theme, with a 10-page story open.</sub>
</p>

This opens a page in your browser where you choose the document type, the languages (with the share of each when
you pick several), the subject, the length and the model. It shows how many sections the document will have and how
they're split between languages.

While the model writes, each section is typeset as soon as it's done and the page appears on the right, page by page
as in the PDF, with thumbnails to move between pages. On a wide screen the pages are shown two at a time, sized so
the whole page fits on screen. The Outline tab shows every section and where it's up to, and
the JSON tab shows the data. You can stop a document part way. Finished documents are listed under "Documents" with a
download for every format, and are saved in `outputs/web/`. The page has a light and a dark theme.

The page only listens on `127.0.0.1`, writes one document at a time, and uses no outside services, so everything
stays on your computer. Use `--port` to change the port and `--no-browser` to skip opening a tab.

## Project layout

```
main.py            the entry point: asks for your settings (or reads flags) and runs everything
app.py             the web page's server, for writing documents in the browser
static/            the web page itself (HTML, CSS, JavaScript and the Inter font)
models.py          lists, picks and downloads Ollama models
generator.py       prompts the LLM, then cleans and checks every sentence
document.py        plans, writes and checks structured documents
mixer.py           splits samples between languages and shuffles them
output.py          writes TXT, JSON, CSV and PDF files, including document PDFs fitted to their page count
exports.py         saves documents as PDF, DOCX, JSON, JSONL, Markdown, HTML and TXT
scripts.py         detects which script a piece of text is written in
config.py          languages, fonts, default model and paths
fonts/             Noto fonts for every supported script
tests/             test suite (runs without Ollama)
examples/          real generated datasets
```

## What's next

- Support for other local servers such as LM Studio and llama.cpp
- More South Asian languages, such as Odia, Assamese and Kashmiri

## Contributing

Pull requests are welcome, and adding a language is a nice first contribution.
[CONTRIBUTING.md](CONTRIBUTING.md) covers setup, tests and a step-by-step guide.

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
```

## License

MIT (see `LICENSE`). The fonts in `fonts/` are [Noto](https://github.com/notofonts) fonts under the SIL Open
Font License 1.1 (see `fonts/OFL.txt`). The web page uses [Inter](https://github.com/rsms/inter) by Rasmus
Andersson, also under the SIL Open Font License 1.1 (see `static/fonts/Inter-OFL.txt`).

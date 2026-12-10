"""The web page for writing documents. Run `python app.py` and it opens in your browser.

It only listens on 127.0.0.1, writes one document at a time, and keeps what it makes in outputs/web/.
"""

import argparse
import asyncio
import hashlib
import json
import os
import re
import shutil
import threading
import traceback
import uuid
import webbrowser
from datetime import datetime, timezone
from urllib.parse import urlparse

import pypdfium2 as pdfium
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from config import DEFAULT_MODEL, FONT_DIR, FONT_FILES, ISO_CODES, LANG_CODE_MAP, NATIVE_NAMES, OUTPUT_DIR, RTL_LANGUAGES
from document import (DOCUMENT_TYPES, MAX_PAGES, WORDS_PER_PAGE, document_stats, generate_document, print_progress,
                      section_count)
from exports import FORMATS, save_document, save_format
from main import DEFAULT_PAGES, parse_doc_type, parse_document_languages, parse_pages, parse_topic
from mixer import allocate_counts
from models import find_model, list_models
from output import output_path, save_document_pdf

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
WEB_DIR = os.path.join(OUTPUT_DIR, "web")
DOCUMENT_ID = re.compile(r"^[0-9a-f]{12}$")
MAX_TOPIC_LENGTH = 200
RECENT_LIMIT = 50
PAGE_SCALE = 2  # 144 dpi

app = FastAPI(title="Synthetic Data Generator", docs_url=None, redoc_url=None)


@app.middleware("http")
async def local_only(request: Request, call_next):
    # Block DNS rebinding and cross-site writes
    host = request.headers.get("host", "")

    if urlparse(f"//{host}").hostname not in ("127.0.0.1", "localhost"):
        return JSONResponse({"detail": "This server only answers on 127.0.0.1"}, status_code=400)

    origin = request.headers.get("origin")

    if request.method not in ("GET", "HEAD") and origin and urlparse(origin).netloc != host:
        return JSONResponse({"detail": "Requests from other sites are not allowed"}, status_code=403)

    return await call_next(request)


# Files

def folder_of(document_id):
    return os.path.join(WEB_DIR, document_id)


def document_name(document_id):
    # path under outputs/, no extension
    return os.path.join("web", document_id, "document")


def meta_path(document_id):
    return os.path.join(folder_of(document_id), "meta.json")


def read_meta(document_id):
    try:
        with open(meta_path(document_id), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_meta(meta):
    with open(meta_path(meta["id"]), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def read_document(document_id):
    with open(os.path.join(folder_of(document_id), "document.json"), encoding="utf-8") as f:
        return json.load(f)


def saved_documents():
    names = os.listdir(WEB_DIR) if os.path.isdir(WEB_DIR) else []
    metas = [meta for meta in (read_meta(name) for name in names if DOCUMENT_ID.match(name)) if meta]
    return sorted(metas, key=lambda meta: meta.get("created", ""), reverse=True)


def checked_id(document_id):
    if not DOCUMENT_ID.match(document_id) or not os.path.isdir(folder_of(document_id)):
        raise HTTPException(404, "No such document")

    return document_id


# Page images

render_lock = threading.Lock()  # pdfium is not thread-safe


def render_pages(pdf_path, folder, first=1):
    """Render pages from `first` onwards to PNG, remove stale ones, return the page count."""
    os.makedirs(folder, exist_ok=True)

    with render_lock:
        pdf = pdfium.PdfDocument(pdf_path)

        try:
            count = len(pdf)

            for index in range(first - 1, count):
                # atomic write, never serve a half-written PNG
                path = os.path.join(folder, f"{index + 1}.png")
                pdf[index].render(scale=PAGE_SCALE).to_pil().save(f"{path}.part", format="PNG")
                os.replace(f"{path}.part", path)
        finally:
            pdf.close()

    for name in os.listdir(folder):
        if name.endswith(".png") and int(name[:-4]) > count:
            os.remove(os.path.join(folder, name))

    return count


upgrade_lock = threading.Lock()


def ensure_pages(document_id):
    # Older documents were not fitted to their page count: refit and render them on first view
    with upgrade_lock:
        meta = read_meta(document_id)

        if meta and not meta.get("page_count"):
            document = read_document(document_id)
            document.setdefault("pages", meta.get("pages"))
            pdf = save_format(document, document_name(document_id), "pdf")
            meta["page_count"] = render_pages(pdf, os.path.join(folder_of(document_id), "pages"))
            write_meta(meta)

        return meta


# Writing a document

class Cancelled(Exception):
    pass


class Job:
    def __init__(self, settings):
        self.id = uuid.uuid4().hex[:12]
        self.settings = settings
        self.events = []
        self.finished = False
        self.cancel = threading.Event()
        self.draft = None
        self.page_count = 0

    def emit(self, event):
        self.events.append(event)


jobs = {}
jobs_lock = threading.Lock()


def running_job():
    return next((job for job in jobs.values() if not job.finished), None)


def show_pages(job, first, draft=None):
    """Render pages from `first` onwards and send a pages event. Drafts are not fitted."""
    name = document_name(job.id) + (".draft" if draft else "")

    if draft:
        save_document_pdf(draft, draft["language"], f"{name}.pdf", fit=False)

    job.page_count = render_pages(output_path(f"{name}.pdf"), os.path.join(folder_of(job.id), "pages"), first)
    job.emit({"event": "pages", "count": job.page_count, "from": first})


def run_job(job):
    settings = job.settings
    first_language = next(iter(settings["languages"]))

    def progress(event):
        if job.cancel.is_set():
            raise Cancelled

        print_progress(event)
        job.emit(event)

        if event["event"] == "outline":
            job.draft = {"title": event["title"], "type": settings["type"], "language": first_language,
                         "sections": []}
        elif event["event"] == "section":
            job.draft["sections"].append(event["section"])

            try:
                # Only the last page can change when a section is added
                show_pages(job, max(1, job.page_count), job.draft)
            except Exception:
                traceback.print_exc()  # preview errors shouldn't stop the run

    try:
        document = generate_document(settings["topic"], settings["pages"], settings["languages"],
                                     settings["model"], settings["type"], progress)

        save_document(document, document_name(job.id))
        draft = output_path(f"{document_name(job.id)}.draft.pdf")

        if os.path.exists(draft):
            os.remove(draft)

        # The final PDF is fitted to the page count, so every page is rendered again
        show_pages(job, 1)

        meta = {
            "id": job.id,
            "title": document["title"],
            **settings,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "page_count": job.page_count,
            "stats": document_stats(document),
            "notes": [event["message"] for event in job.events if event["event"] == "warning"],
        }
        write_meta(meta)
        job.emit({"event": "done", "document": meta})
    except Cancelled:
        shutil.rmtree(folder_of(job.id), ignore_errors=True)
        job.emit({"event": "cancelled"})
    except (RuntimeError, ValueError) as e:
        shutil.rmtree(folder_of(job.id), ignore_errors=True)
        job.emit({"event": "error", "message": str(e)})
    except Exception as e:
        traceback.print_exc()
        shutil.rmtree(folder_of(job.id), ignore_errors=True)
        job.emit({"event": "error", "message": f"Something went wrong while writing: {e}"})
    finally:
        job.finished = True


def installed_models():
    try:
        return [name for name, _ in list_models()]
    except RuntimeError:
        return None


# API

@app.get("/api/options")
def options():
    return {
        "languages": [
            {
                "code": code,
                "name": name,
                "native": NATIVE_NAMES[code],
                "iso": ISO_CODES[code],
                "rtl": code in RTL_LANGUAGES,
                "font": FONT_FILES[code],
            }
            for code, name in LANG_CODE_MAP.items()
        ],
        "types": [
            {"key": key, "name": kind["name"], "description": kind["description"],
             "elements": kind["elements"], "unit": kind["unit"]}
            for key, kind in DOCUMENT_TYPES.items()
        ],
        "formats": list(FORMATS),
        "max_pages": MAX_PAGES,
        "default_pages": DEFAULT_PAGES,
        "words_per_page": WORDS_PER_PAGE,
    }


@app.get("/api/status")
def status():
    models = installed_models()

    if models is None:
        return {"ollama": False, "models": [], "default_model": None}

    default = find_model(DEFAULT_MODEL, models) or (models[0] if models else None)
    return {"ollama": True, "models": models, "default_model": default}


def parse_language_shares(text):
    # "hin:60,eng:40" -> {"hin": 60, "eng": 40}
    shares = {}

    for part in text.split(","):
        code, _, percent = part.partition(":")

        try:
            shares[code.strip()] = int(percent or 100)
        except ValueError:
            raise ValueError(f"Expected a whole number for {code.strip()}, got: {percent!r}")

    return shares


def checked_languages(shares):
    if any(percent < 1 for percent in shares.values()):
        raise ValueError("Give every language at least 1%")

    codes = list(shares)
    return parse_document_languages(",".join(codes), list(shares.values()) if len(codes) > 1 else None)


@app.get("/api/plan")
def plan(pages: int, languages: str):
    # How the document will be split between sections and languages
    try:
        pages = parse_pages(pages)
        mix = checked_languages(parse_language_shares(languages))
    except ValueError as e:
        raise HTTPException(400, str(e))

    count = section_count(pages)
    return {"sections": count, "split": allocate_counts(count, mix), "words": pages * WORDS_PER_PAGE}


class JobRequest(BaseModel):
    type: str = "article"
    topic: str
    pages: int = DEFAULT_PAGES
    languages: dict[str, int]
    model: str


@app.post("/api/jobs", status_code=201)
def create_job(request: JobRequest):
    try:
        settings = {
            "type": parse_doc_type(request.type),
            "topic": parse_topic(request.topic),
            "pages": parse_pages(request.pages),
            "languages": checked_languages(request.languages),
        }
    except ValueError as e:
        raise HTTPException(400, str(e))

    if len(settings["topic"]) > MAX_TOPIC_LENGTH:
        raise HTTPException(400, f"Keep the topic under {MAX_TOPIC_LENGTH} characters")

    models = installed_models()

    if models is None:
        raise HTTPException(503, "Ollama is not running. Open the Ollama app, or run: ollama serve")

    settings["model"] = find_model(request.model.strip(), models)

    if not settings["model"]:
        raise HTTPException(400, f"The model '{request.model}' is not downloaded. Run: ollama pull {request.model}")

    with jobs_lock:
        if running_job():
            raise HTTPException(409, "A document is already being generated. Stop it or wait for it to finish.")

        job = Job(settings)
        jobs[job.id] = job

    threading.Thread(target=run_job, args=(job,), daemon=True).start()
    return {"id": job.id}


@app.get("/api/jobs/current")
def current_job():
    # lets a reloaded page reattach to the running job
    job = running_job()
    return {"job": {"id": job.id, "settings": job.settings} if job else None}


def find_job(job_id):
    if job_id not in jobs:
        raise HTTPException(404, "No such job")

    return jobs[job_id]


@app.get("/api/jobs/{job_id}/events")
async def job_events(job_id: str, request: Request):
    job = find_job(job_id)

    # Last-Event-ID is sent on reconnect
    last_seen = request.headers.get("last-event-id", "")
    start = int(last_seen) + 1 if last_seen.isdigit() else 0

    async def stream():
        sent = start
        quiet = 0.0

        while True:
            # Read "finished" before the events, so the last event is never missed
            finished = job.finished
            events = job.events[sent:]

            for event in events:
                yield f"id: {sent}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
                sent += 1

            if finished or await request.is_disconnected():
                return

            quiet = 0.0 if events else quiet + 0.3

            if quiet >= 15:
                yield ": still writing\n\n"  # heartbeat
                quiet = 0.0

            await asyncio.sleep(0.3)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    job = find_job(job_id)

    if not job.finished and not job.cancel.is_set():
        job.cancel.set()
        job.emit({"event": "stopping"})

    return {"ok": True}


@app.get("/api/documents")
def documents():
    return {"documents": saved_documents()[:RECENT_LIMIT]}


@app.get("/api/documents/{document_id}")
def saved_document(document_id: str):
    document_id = checked_id(document_id)
    return {"meta": ensure_pages(document_id), "document": read_document(document_id)}


@app.get("/api/documents/{document_id}/pages/{number}")
def page_image(document_id: str, number: int):
    folder = os.path.join(folder_of(checked_id(document_id)), "pages")

    if not os.path.isdir(folder):
        ensure_pages(document_id)

    path = os.path.join(folder, f"{number}.png")

    if not os.path.isfile(path):
        raise HTTPException(404, "No such page")

    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-cache"})


def download_name(meta, kind):
    # Non-Latin titles fall back to the topic, then to the kind of document
    for text in (meta.get("title", ""), meta.get("topic", "")):
        slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60].strip("-")

        if slug:
            return f"{slug}.{kind}"

    return f"{meta.get('type', 'document')}-{meta['id']}.{kind}"


@app.get("/api/documents/{document_id}/download/{kind}")
def download(document_id: str, kind: str):
    document_id = checked_id(document_id)

    if kind not in FORMATS:
        raise HTTPException(404, f"Downloads are {', '.join(FORMATS)}")

    meta = read_meta(document_id) or {"id": document_id}
    path = os.path.join(folder_of(document_id), f"document.{kind}")

    if not os.path.isfile(path):
        # Documents saved before a format existed get it on first download
        document = read_document(document_id)
        document.setdefault("pages", meta.get("pages"))
        save_format(document, document_name(document_id), kind)

    return FileResponse(path, filename=download_name(meta, kind))


@app.delete("/api/documents/{document_id}")
def delete_document(document_id: str):
    shutil.rmtree(folder_of(checked_id(document_id)))
    return {"ok": True}


ASSETS = ("app.css", "app.js")
ASSET_LINK = re.compile(r'"/static/(app\.(?:css|js))"')


def fingerprint(name):
    with open(os.path.join(STATIC_DIR, name), "rb") as file:
        return hashlib.sha256(file.read()).hexdigest()[:10]


@app.get("/")
def index():
    # Content-hash the asset URLs so a cached app.js never runs against newer HTML
    with open(os.path.join(STATIC_DIR, "index.html"), encoding="utf-8") as file:
        page = file.read()

    hashes = {name: fingerprint(name) for name in ASSETS}
    page = ASSET_LINK.sub(lambda link: f'"/static/{link[1]}?v={hashes[link[1]]}"', page)
    return HTMLResponse(page, headers={"Cache-Control": "no-cache"})


class CheckedFiles(StaticFiles):
    # Revalidate every time (cheap 304s) instead of letting browsers guess freshness
    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/static", CheckedFiles(directory=STATIC_DIR), name="static")
app.mount("/fonts", CheckedFiles(directory=FONT_DIR), name="fonts")


def main():
    parser = argparse.ArgumentParser(description="Open the document generator in your browser.")
    parser.add_argument("--port", type=int, default=8000, help="port to listen on (default: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    args = parser.parse_args()

    url = f"http://127.0.0.1:{args.port}"
    print(f"Synthetic Data Generator is running at {url}  (Ctrl+C to stop)")

    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()

    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()

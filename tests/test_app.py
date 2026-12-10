import json
import re
import shutil
import threading
import time

import pytest
from fastapi.testclient import TestClient

import app

SECTION = {"heading": "Overview", "paragraphs": ["Water evaporates. " * 6], "list": [], "table": None}


@pytest.fixture
def web(output_dir, monkeypatch):
    monkeypatch.setattr(app, "WEB_DIR", str(output_dir / "web"))
    monkeypatch.setattr(app, "list_models", lambda: [("gemma3:latest", 1), ("llama3:latest", 1)])
    monkeypatch.setattr(app, "print_progress", lambda event: None)
    app.jobs.clear()
    client = TestClient(app.app, base_url="http://127.0.0.1")
    client.output_dir = output_dir
    return client


def fake_writer(monkeypatch, gate=None, fail=None):
    def generate(topic, pages, mix, model, doc_type, progress):
        progress({"event": "outline", "title": "The Water Cycle", "speakers": [],
                  "sections": [{"heading": "Overview", "language": "eng", "element": "none"}]})
        progress({"event": "writing", "index": 0, "count": 1, "heading": "Overview"})

        if gate:
            gate.wait(5)

        if fail:
            raise fail

        progress({"event": "warning", "message": 'kept the best of 3 tries for "Overview" (paragraphs too short)'})
        section = {**SECTION, "language": "eng"}
        progress({"event": "section", "index": 0, "section": section})
        return {"title": "The Water Cycle", "topic": topic, "type": doc_type, "pages": pages, "language": "eng",
                "sections": [section]}

    monkeypatch.setattr(app, "generate_document", generate)


def request(**changes):
    body = {"type": "report", "topic": "water cycle", "pages": 1, "languages": {"eng": 100}, "model": "gemma3"}
    return {**body, **changes}


def wait_for(job_id, timeout=5):
    deadline = time.time() + timeout

    while not app.jobs[job_id].finished:
        assert time.time() < deadline, "the job did not finish"
        time.sleep(0.02)


def events(client, job_id, last_seen=None):
    headers = {"Last-Event-ID": str(last_seen)} if last_seen is not None else {}
    body = client.get(f"/api/jobs/{job_id}/events", headers=headers).text
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


def test_options_list_languages_and_types(web):
    options = web.get("/api/options").json()

    urdu = next(l for l in options["languages"] if l["code"] == "urd")
    assert urdu["native"] == "اردو" and urdu["rtl"] and urdu["font"].endswith(".ttf")
    assert [t["key"] for t in options["types"]] == ["article", "report", "story", "qa", "conversation"]
    assert options["formats"] == ["pdf", "docx", "json", "jsonl", "md", "html", "txt"]
    assert options["max_pages"] == 50


def test_status_picks_an_installed_default_model(web, monkeypatch):
    status = web.get("/api/status").json()
    assert status["ollama"] and status["models"] == ["gemma3:latest", "llama3:latest"]
    assert status["default_model"] == "llama3:latest"

    def offline():
        raise RuntimeError("Ollama is not running")

    monkeypatch.setattr(app, "list_models", offline)
    assert web.get("/api/status").json() == {"ollama": False, "models": [], "default_model": None}


def test_plan_shows_how_sections_are_split(web):
    plan = web.get("/api/plan", params={"pages": 3, "languages": "hin:50,eng:50"}).json()
    assert plan == {"sections": 6, "split": {"hin": 3, "eng": 3}, "words": 1200}

    assert web.get("/api/plan", params={"pages": 3, "languages": "hin:60,eng:30"}).status_code == 400
    assert web.get("/api/plan", params={"pages": 51, "languages": "eng"}).status_code == 400


def test_writes_a_document_and_streams_every_step(web, monkeypatch):
    fake_writer(monkeypatch)
    response = web.post("/api/jobs", json=request())
    assert response.status_code == 201

    job_id = response.json()["id"]
    wait_for(job_id)

    steps = events(web, job_id)
    assert [e["event"] for e in steps] == ["outline", "writing", "warning", "section", "pages", "pages", "done"]
    assert steps[4] == {"event": "pages", "count": 1, "from": 1}

    meta = steps[-1]["document"]
    assert meta["title"] == "The Water Cycle" and meta["type"] == "report" and meta["model"] == "gemma3:latest"
    assert meta["languages"] == {"eng": 100} and meta["stats"]["sections"] == 1 and meta["page_count"] == 1
    assert meta["notes"] == ['kept the best of 3 tries for "Overview" (paragraphs too short)']

    # A reconnecting browser only gets what it missed
    assert [e["event"] for e in events(web, job_id, last_seen=4)] == ["pages", "done"]

    page = web.get(f"/api/documents/{job_id}/pages/1")
    assert page.status_code == 200 and page.content.startswith(b"\x89PNG")
    assert web.get(f"/api/documents/{job_id}/pages/2").status_code == 404

    for kind, start in (("pdf", b"%PDF"), ("docx", b"PK"), ("json", b"{"), ("jsonl", b"{"), ("md", b"# The"),
                        ("html", b"<!doctype"), ("txt", b"The Water")):
        file = web.get(f"/api/documents/{job_id}/download/{kind}")
        assert file.status_code == 200 and file.content.startswith(start), kind
        assert f'filename="the-water-cycle.{kind}"' in file.headers["content-disposition"]

    assert not (web.output_dir / "web" / job_id / "document.draft.pdf").exists()

    saved = web.get(f"/api/documents/{job_id}").json()
    assert saved["document"]["sections"][0]["heading"] == "Overview"
    assert [d["id"] for d in web.get("/api/documents").json()["documents"]] == [job_id]


def test_documents_saved_before_new_formats_get_them_on_first_use(web, monkeypatch):
    fake_writer(monkeypatch)
    job_id = web.post("/api/jobs", json=request()).json()["id"]
    wait_for(job_id)

    folder = web.output_dir / "web" / job_id
    (folder / "document.md").unlink()
    shutil.rmtree(folder / "pages")
    meta = json.loads((folder / "meta.json").read_text())
    del meta["page_count"]
    (folder / "meta.json").write_text(json.dumps(meta))

    assert web.get(f"/api/documents/{job_id}/download/md").text.startswith("# The Water Cycle")
    assert web.get(f"/api/documents/{job_id}").json()["meta"]["page_count"] == 1
    assert web.get(f"/api/documents/{job_id}/pages/1").status_code == 200


def test_one_document_at_a_time_and_it_can_be_stopped(web, monkeypatch):
    gate = threading.Event()
    fake_writer(monkeypatch, gate=gate)
    job_id = web.post("/api/jobs", json=request()).json()["id"]

    busy = web.post("/api/jobs", json=request())
    assert busy.status_code == 409

    assert web.get("/api/jobs/current").json()["job"]["id"] == job_id

    web.post(f"/api/jobs/{job_id}/cancel")
    gate.set()
    wait_for(job_id)

    assert [e["event"] for e in events(web, job_id)][-2:] == ["stopping", "cancelled"]
    assert web.get("/api/jobs/current").json()["job"] is None
    assert web.get("/api/documents").json()["documents"] == []
    assert not (web.output_dir / "web" / job_id).exists()


def test_model_errors_reach_the_page(web, monkeypatch):
    fake_writer(monkeypatch, fail=ValueError("The model could not write the section in Hindi"))
    job_id = web.post("/api/jobs", json=request()).json()["id"]
    wait_for(job_id)

    assert events(web, job_id)[-1] == {"event": "error", "message": "The model could not write the section in Hindi"}


@pytest.mark.parametrize("changes, status", [
    ({"topic": "  "}, 400),
    ({"topic": "x" * 201}, 400),
    ({"type": "poem"}, 400),
    ({"pages": 0}, 400),
    ({"languages": {"hin": 60, "eng": 30}}, 400),
    ({"languages": {"hin": 120, "eng": -20}}, 400),
    ({"languages": {"xyz": 100}}, 400),
    ({"model": "mistral"}, 400),
])
def test_rejects_bad_requests(web, changes, status):
    response = web.post("/api/jobs", json=request(**changes))
    assert response.status_code == status and response.json()["detail"]


def test_says_when_ollama_is_off(web, monkeypatch):
    def offline():
        raise RuntimeError("Ollama is not running")

    monkeypatch.setattr(app, "list_models", offline)
    assert web.post("/api/jobs", json=request()).status_code == 503


def test_only_answers_local_pages(web, monkeypatch):
    fake_writer(monkeypatch)

    assert TestClient(app.app, base_url="http://evil.example").get("/api/options").status_code == 400

    other_site = web.post("/api/jobs", json=request(), headers={"Origin": "http://evil.example"})
    assert other_site.status_code == 403

    same_page = web.post("/api/jobs", json=request(), headers={"Origin": "http://127.0.0.1"})
    assert same_page.status_code == 201
    wait_for(same_page.json()["id"])


def test_document_ids_cannot_reach_other_files(web):
    for path in ("/api/documents/..%2F..%2Fconfig", "/api/documents/abc", "/api/documents/0123456789ab/download/pdf"):
        assert web.get(path).status_code == 404

    assert web.delete("/api/documents/..").status_code in (404, 405)


def test_deletes_a_saved_document(web, monkeypatch):
    fake_writer(monkeypatch)
    job_id = web.post("/api/jobs", json=request()).json()["id"]
    wait_for(job_id)

    assert web.delete(f"/api/documents/{job_id}").status_code == 200
    assert web.get("/api/documents").json()["documents"] == []


def test_download_names_fall_back_for_non_latin_titles():
    assert app.download_name({"id": "a" * 12, "title": "जल चक्र", "topic": "water cycle"}, "pdf") == "water-cycle.pdf"
    assert app.download_name({"id": "a" * 12, "title": "जल चक्र", "topic": "जल", "type": "story"}, "json") == f"story-{'a' * 12}.json"


def test_serves_the_page(web):
    page = web.get("/")
    assert page.status_code == 200 and "Generate document" in page.text
    assert web.get("/static/app.js").status_code == 200
    assert web.get("/static/fonts/InterVariable.woff2").status_code == 200
    assert web.get("/fonts/NotoSansTamil-Regular.ttf").status_code == 200


def test_links_assets_so_browsers_fetch_new_versions(web):
    page = web.get("/")
    script = re.search(r'src="(/static/app\.js\?v=[0-9a-f]{10})"', page.text)
    styles = re.search(r'href="(/static/app\.css\?v=[0-9a-f]{10})"', page.text)
    assert script and styles
    assert page.headers["cache-control"] == "no-cache"

    response = web.get(script[1])
    assert response.status_code == 200 and response.headers["cache-control"] == "no-cache"
    # An unchanged file is confirmed without being sent again
    again = web.get(script[1], headers={"If-None-Match": response.headers["etag"]})
    assert again.status_code == 304

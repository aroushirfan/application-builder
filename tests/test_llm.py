"""The model is a small fake server, so the tests need no key and no internet."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from builder import llm
from builder.checker import Block
from builder.writer import Letter

ORIGINAL = "Trail Finder is a Flask app. I wrote 40 tests for it."


@pytest.fixture
def server(monkeypatch):
    state = {"answer": "", "seen": []}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state["seen"].append(self.rfile.read(int(self.headers["Content-Length"])).decode())
            body = json.dumps({"choices": [{"message": {"content": state["answer"]}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{httpd.server_port}")
    yield state
    httpd.shutdown()


def letter():
    return Letter([[Block("claim", ORIGINAL, ["proj.trails"], "letter")]], True, ["Sam Example"])


def test_good_rewrite_is_used(server, profile):
    server["answer"] = "I made Trail Finder with Flask and wrote 40 tests for it."
    one = letter()
    llm.polish(one, profile)
    assert "I made Trail Finder" in one.text


@pytest.mark.parametrize("answer", ["I made Trail Finder with Django and wrote 40 tests.",
                                    "I made Trail Finder with Flask and wrote 900 tests.",
                                    "Trail Finder — a Flask app with 40 tests that I wrote.", ""])
def test_bad_rewrite_is_refused(answer, server, profile):
    server["answer"] = answer
    one = letter()
    notes = llm.polish(one, profile)
    assert ORIGINAL in one.text and "Refused" in notes[0]


def test_contact_details_are_never_sent(server, profile):
    server["answer"] = "x"
    llm.polish(letter(), profile)
    assert server["seen"]
    assert not any(profile.person[k] in s for s in server["seen"] for k in ("name", "phone", "email"))


def test_off_without_a_key(monkeypatch, profile):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert llm.polish(letter(), profile) == []


def test_dead_server_keeps_the_text(monkeypatch, profile):
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:9")
    one = letter()
    assert "did not answer" in llm.polish(one, profile)[0]
    assert ORIGINAL in one.text

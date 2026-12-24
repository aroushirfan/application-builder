import re
from datetime import date

import pytest

from app import ROOT, create_app

TRACKER = "| # | Date applied | Company | Role | Via | CV used | Cover letter | Reply | Follow-up due |\n" \
          "|---|---|---|---|---|---|---|---|---|\n| 7 | 2026-11-10 | Beta | Tester | Direct | x | y | ⏳ | 2026-11-17 |\n"


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setenv("NO_BROWSER", "1")       # the PDF step is tried in the real app, not here
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    tracker = tmp_path / "tracker.md"
    tracker.write_text(TRACKER, encoding="utf-8")
    app = create_app(ROOT / "sample" / "profile.yaml", tmp_path / "out", tracker, today=lambda: date(2026, 12, 24))
    client = app.test_client()
    client.token = re.search(r'name="token" value="([^"]+)"', client.get("/").text)[1]
    client.tracker, client.out = tracker, tmp_path / "out"
    return client


def post(site, url, **data):
    return site.post(url, data={"token": site.token, **data}, follow_redirects=True)


def build(site, good_ad, **more):
    return post(site, "/build", **{"ad": good_ad, "company": "Acme", "title": "Junior Developer",
                                   "why": "Your robots help real people.", **more})


def test_fit_page(site, good_ad):
    page = post(site, "/assess", ad=good_ad).text
    assert "Good fit" in page and "No evidence for" not in page.split("Kubernetes")[0]
    assert "Example Shop" in page


def test_whole_way_to_the_tracker(site, good_ad):
    page = build(site, good_ad).text
    assert "passes the checker" in page
    folder = site.out / "acme-junior-developer"
    assert {p.name for p in folder.iterdir()} == {"ad.txt", "application.json", "application.md", "cv.html", "cv.txt", "letter.txt"}
    shown = post(site, "/application/acme-junior-developer/tracker", via="LinkedIn").text
    assert "| 8 | 2026-12-24 | Acme |" in shown and "2026-12-31" in shown
    assert site.tracker.read_text(encoding="utf-8") == TRACKER          # only shown, not written
    fingerprint = re.search(r'name="fingerprint" value="([^"]+)"', shown)[1]
    done = post(site, "/application/acme-junior-developer/tracker", via="LinkedIn", fingerprint=fingerprint, confirm="yes").text
    assert "Added to the tracker" in done
    assert site.tracker.read_text(encoding="utf-8").count("Acme") == 1
    assert post(site, "/application/acme-junior-developer/tracker", confirm="yes", fingerprint=fingerprint).status_code == 400


def test_letter_without_why_is_not_ready(site, good_ad):
    assert "not ready" in build(site, good_ad, why="").text


def test_lie_added_by_hand_is_caught(site, good_ad):
    build(site, good_ad)
    page = post(site, "/application/acme-junior-developer/letter", letter="Dear Acme team,\n\nI have used Rust for years.").text
    assert "not ready" in page and "Rust" in page


def test_nothing_is_overwritten(site, good_ad):
    build(site, good_ad)
    build(site, good_ad)
    assert (site.out / "acme-junior-developer-2" / "cv.html").exists()


def test_html_in_an_ad_is_shown_as_text(site, good_ad):
    page = post(site, "/assess", ad=good_ad + "\nRequirements\n* Python <script>alert(1)</script> skills").text
    assert "<script>" not in page
    build(site, good_ad, company="<b>Acme</b>")
    assert "<b>Acme</b>" not in site.get("/").text


def test_other_sites_cannot_use_it(site, good_ad):
    assert site.post("/assess", data={"ad": good_ad}).status_code == 403
    assert site.get("/", headers={"Host": "evil.example"}).status_code == 403


@pytest.mark.parametrize("url", ["/application/nope", "/application/..%2f..%2fprivate", "/application/acme-junior-developer/file/ad.txt",
                                 "/application/acme-junior-developer/file/..%2f..%2ftracker.md"])
def test_only_known_files_are_served(site, good_ad, url):
    build(site, good_ad)
    assert site.get(url).status_code == 404


@pytest.mark.parametrize("change", [{"ad": "short"}, {"company": " ", "ad": "x " * 60}, {"link": "javascript:alert(1)"}])
def test_bad_input_gets_a_clear_message(site, good_ad, change):
    data = {"ad": good_ad, "company": "Acme", "title": "Developer", "why": "x", **change}
    answer = post(site, "/build", **data)
    assert answer.status_code == 400 and "That did not work" in answer.text


def test_mistake_in_the_profile_is_explained(tmp_path, good_ad):
    broken = tmp_path / "profile.yaml"
    broken.write_text((ROOT / "sample" / "profile.yaml").read_text(encoding="utf-8").replace("skills: [Git]", "skills: [Rust]"), encoding="utf-8")
    site = create_app(broken, tmp_path / "out", tmp_path / "t.md").test_client()
    site.token = re.search(r'name="token" value="([^"]+)"', site.get("/").text)[1]
    page = post(site, "/assess", ad=good_ad)
    assert page.status_code == 500 and "Rust" in page.text

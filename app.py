"""The web page. Runs only on your own computer.

Start it with   python app.py   and open http://127.0.0.1:5000
"""
import json
import os
import re
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import Flask, abort, redirect, render_template, request, send_from_directory, url_for

from builder import llm, pdf, tracker
from builder.ad_parser import clean, parse
from builder.checker import check_blocks, check_free_text
from builder.gates import check
from builder.matcher import assess
from builder.profile import ProfileError, load
from builder.writer import build_cv, build_letter, cv_text, rank_projects

ROOT = Path(__file__).resolve().parent
FILES = {"cv.html", "cv.pdf", "cv.txt", "letter.txt", "application.md"}
LIMIT = 60_000


def create_app(profile_path=None, out_dir=None, tracker_path=None, today=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 1_000_000
    app.jinja_env.trim_blocks = app.jinja_env.lstrip_blocks = True
    token = secrets.token_urlsafe(24)
    real = ROOT / "private" / "profile.yaml"
    profile_path = Path(profile_path or os.environ.get("BUILDER_PROFILE") or (real if real.exists() else ROOT / "sample" / "profile.yaml"))
    out = Path(out_dir or os.environ.get("BUILDER_OUT") or ROOT / "private" / "applications").resolve()
    tracker_file = Path(tracker_path or os.environ.get("BUILDER_TRACKER") or ROOT / "private" / "tracker.md")
    now = today or date.today

    def profile():
        return load(profile_path)       # read every time, so profile edits work without a restart

    # ---- safety for a local page: no other site may read it or post to it
    @app.before_request
    def guard():
        if request.host.split(":")[0] not in ("127.0.0.1", "localhost"):
            abort(403)
        if request.method == "POST" and not secrets.compare_digest(request.form.get("token", ""), token):
            abort(403, "This form is old. Go back, reload the page and try again.")

    @app.context_processor
    def shared():
        return {"token": token, "is_sample": "sample" in profile_path.parts, "llm_on": llm.enabled(),
                "tracker_file": tracker_file}

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def problem(error):
        return render_template("message.html", title="That did not work", text=error.description), error.code

    @app.errorhandler(ProfileError)
    def bad_profile(error):
        return render_template("message.html", title="Your profile file has a mistake", text=str(error)), 500

    # ---- helpers
    def read_form():
        f = request.form
        text = f.get("ad", "").replace("\r\n", "\n").strip()
        if len(text) < 80:
            abort(400, "Paste the whole ad text first. A link alone is not enough, the tool does not open web pages.")
        if len(text) > LIMIT:
            abort(400, "That text is too long for one ad.")
        me = profile()
        ad = parse(text, title=f.get("title", "")[:120], company=f.get("company", "")[:80])
        gates, deadline = check(ad, clean(text)[1], me.person, now())
        return text, ad, assess(ad, gates, me), deadline, me

    def folder(slug):
        path = out / slug
        if not re.fullmatch(r"[a-z0-9-]{1,90}", slug) or not (path / "application.json").exists():
            abort(404, "There is no such application.")
        return path

    def info_of(path):
        return json.loads((path / "application.json").read_text(encoding="utf-8"))

    def new_folder(ad):
        base = re.sub(r"[^a-z0-9]+", "-", f"{ad.company} {ad.title}".lower()).strip("-")[:70].strip("-") or "application"
        slug, n = base, 2
        while (out / slug).exists():
            slug, n = f"{base}-{n}", n + 1
        (out / slug).mkdir(parents=True)
        return out / slug

    def write_cv(path, ad, fit, me, relocate_to, first):
        """Print, count pages, and drop the least relevant project until it fits on one."""
        pages = None
        for count in (5, 4, 3, 2):
            cv = build_cv(ad, fit, me, relocate_to, projects=count, first=first)
            html = render_template("cv.html", cv=cv, person=me.person, edu=me.education, ad=ad)
            (path / "cv.html").write_text(html, encoding="utf-8")
            pages = pdf.to_pdf(path / "cv.html", path / "cv.pdf")
            if pages in (None, 1):
                break
        (path / "cv.txt").write_text(cv_text(cv, me), encoding="utf-8")
        return cv, pages

    def write_md(path, info, letter):
        lines = [f"# {info['company'] or 'Unknown company'}, {info['title'] or 'unknown role'}", "",
                 f"**Prepared:** {info['date']}", f"**Link:** {info['link'] or 'not given'}",
                 f"**Deadline:** {info['deadline'] or 'not found'}", "**CV:** `cv.html`" + (", `cv.pdf`" if info["pages"] else ""),
                 f"**Fit:** {info['verdict']}. {info['why']}", "", "## Hard gates", ""]
        lines += [f"- {g['level']}. {g['name']}. {g['message']}" for g in info["gates"]] or ["- none found"]
        lines += ["", "## Requirements", "", "| Must | Status | Requirement | Note |", "|---|---|---|---|"]
        lines += ["| " + " | ".join(str(c).replace("|", "\\|") for c in
                                    ("yes" if m["must"] else "", m["status"], m["text"], m["note"])) + " |" for m in info["matches"]]
        lines += ["", "## Before the interview", ""] + [f"- {c}" for c in info["cautions"]]
        lines += ["", "## Cover letter", "", letter]
        (path / "application.md").write_text("\n".join(lines), encoding="utf-8")

    def letter_problems(path, me):
        info = info_of(path)
        text = (path / "letter.txt").read_text(encoding="utf-8")
        ad_text = (path / "ad.txt").read_text(encoding="utf-8")
        return text, check_free_text(text, me, f"{ad_text} {info['company']} {info['title']}", info["signature"])

    # ---- pages
    @app.get("/")
    def home():
        saved = [{**info_of(p.parent), "slug": p.parent.name} for p in out.glob("*/application.json")] if out.exists() else []
        saved.sort(key=lambda a: a["created"], reverse=True)
        return render_template("home.html", saved=saved)

    @app.post("/assess")
    def assess_page():
        text, ad, fit, deadline, me = read_form()
        return render_template("fit.html", ad=ad, raw=text, fit=fit, deadline=deadline, me=me,
                               link=request.form.get("link", ""), ranked=rank_projects(me, fit.wanted))

    @app.post("/build")
    def build_page():
        f = request.form
        text, ad, fit, deadline, me = read_form()
        link = f.get("link", "").strip()
        if link and not re.match(r"https?://\S+$", link):
            abort(400, "The link must start with http:// or https://")
        if not ad.company or not ad.title:
            abort(400, "Type the company and the role first. The tool could not find them in the ad.")
        first = [i for i in dict.fromkeys(f.getlist("project")) if i in {p["id"] for p in me.projects}]
        relocate = f.get("relocate") == "yes"
        place = f.get("relocate_to", "").strip()[:40] if relocate else ""
        letter = build_letter(ad, fit, me, why=f.get("why", "")[:1500], relocate=relocate,
                              greeting=f.get("greeting", "")[:120], first=first)
        notes = llm.polish(letter, me) if f.get("polish") == "yes" else []
        path = new_folder(ad)
        cv, pages = write_cv(path, ad, fit, me, place, first)
        # template text must pass too, a mistake in the profile should show up here
        notes += [f"{p.where}. {p.message}" for p in check_blocks(cv.blocks, me)]
        used = [i for b in cv.blocks + letter.blocks for i in b.evidence]
        info = {"company": ad.company, "title": ad.title, "link": link, "date": now().isoformat(),
                "created": datetime.now().isoformat(), "deadline": deadline.isoformat() if deadline else "",
                "verdict": fit.verdict, "why": fit.why, "pages": pages, "notes": notes, "signature": letter.signature,
                "gates": [vars(g) for g in fit.gates], "matches": [vars(m) for m in fit.matches],
                "cautions": me.cautions_for(used), "tracked": "",
                "sources": [{"where": b.where, "text": b.text, "evidence": b.evidence} for b in letter.blocks if b.evidence]}
        (path / "ad.txt").write_text(text, encoding="utf-8")
        (path / "letter.txt").write_text(letter.text, encoding="utf-8")
        write_md(path, info, letter.text)
        (path / "application.json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
        return redirect(url_for("application", slug=path.name))

    @app.get("/application/<slug>")
    def application(slug):
        path = folder(slug)
        text, problems = letter_problems(path, profile())
        return render_template("application.html", a=info_of(path), slug=slug, letter=text, problems=problems,
                               files=sorted(f for f in FILES if (path / f).exists()), folder=path)

    @app.post("/application/<slug>/letter")
    def save_letter(slug):
        path = folder(slug)
        text = request.form.get("letter", "").replace("\r\n", "\n").strip() + "\n"
        (path / "letter.txt").write_text(text, encoding="utf-8")
        write_md(path, info_of(path), text)
        return redirect(url_for("application", slug=slug))

    @app.get("/application/<slug>/file/<name>")
    def download(slug, name):
        if name not in FILES:
            abort(404, "There is no such file.")
        return send_from_directory(folder(slug), name)

    def row_values(path, info, form):
        letter_ok = not letter_problems(path, profile())[1]
        clip = {k: form.get(k, "").strip()[:200] for k in ("via", "person", "date", "follow")}
        try:
            applied = date.fromisoformat(clip["date"]) if clip["date"] else now()
            follow = date.fromisoformat(clip["follow"]) if clip["follow"] else applied + timedelta(days=7)
        except ValueError:
            abort(400, "Write dates like 2026-12-31.")
        return {"date applied": applied.isoformat(), "company": info["company"], "role": info["title"],
                "via": clip["via"] or "Direct", "cv used": f"`{path.name}/cv.html`",
                "cover letter": f"`{path.name}/letter.txt`" if letter_ok and form.get("with_letter", "yes") == "yes" else "—",
                "person contacted": clip["person"] or "—", "outreach": "—", "reply": "⏳",
                "follow-up due": follow.isoformat()}, clip, letter_ok

    @app.post("/application/<slug>/tracker")
    def tracker_page(slug):
        """Without 'confirm' this only shows the row. With it, the row is written."""
        path = folder(slug)
        info = info_of(path)
        values, clip, letter_ok = row_values(path, info, request.form)
        if info["tracked"]:
            abort(400, f"This application is already in the tracker. {info['tracked']}")
        try:
            if request.form.get("confirm") == "yes":
                row, backup = tracker.write(tracker_file, values, request.form.get("fingerprint", ""))
                info["tracked"] = row
                (path / "application.json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
                return render_template("message.html", title="Added to the tracker", text=row, back=slug,
                                       extra=f"The old version is saved as {backup.name}.")
            return render_template("tracker.html", p=tracker.preview(tracker_file, values), a=info, slug=slug,
                                   clip=clip, letter_ok=letter_ok, form=request.form)
        except tracker.TrackerError as error:
            abort(400, str(error))

    return app


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    print(f"Open http://127.0.0.1:{port}  (stop with Ctrl+C)")
    create_app().run(host="127.0.0.1", port=port, debug=False)

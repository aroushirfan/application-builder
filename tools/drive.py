"""Start the real app and use it over HTTP like a person would, without a browser.

    python tools/drive.py sample/ad.txt

Everything goes to a temporary folder, and the tracker is a copy. It asks the app the
date it should pretend to be only through your clock, so old ads show a passed deadline.
"""
import html
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def call(url, data=None):
    body = urllib.parse.urlencode(data, doseq=True).encode() if data else None
    try:
        with urllib.request.urlopen(url, body, timeout=240) as r:
            return r.status, r.read().decode("utf-8", "replace"), r.url
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), url


def field(page, name):
    m = re.search(rf'name="{name}" value="([^"]*)"', page)
    return html.unescape(m[1]) if m else ""


def text(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def main(ads):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    work = Path(tempfile.mkdtemp(prefix="builder-"))
    source = ROOT / "private" / "tracker.md"
    copy = work / "tracker.md"
    if source.exists():
        shutil.copy2(source, copy)
    else:
        copy.write_text("| # | Date applied | Company | Role | Via |\n|---|---|---|---|---|\n", encoding="utf-8")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    env = {**os.environ, "PORT": str(port), "BUILDER_OUT": str(work / "out"), "BUILDER_TRACKER": str(copy)}
    server = subprocess.Popen([sys.executable, str(ROOT / "app.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                _, home, _ = call(base)
                break
            except urllib.error.URLError:
                time.sleep(0.25)
        token = field(home, "token")
        for path in ads:
            ad = Path(path).read_text(encoding="utf-8")
            code, fit, _ = call(f"{base}/assess", {"token": token, "ad": ad})
            print(f"\n=== {Path(path).name}\nfit page {code}, {text(re.search('<h1>(.*?)</h1>', fit)[1])}. "
                  f"{text(re.search('class=.lead.>(.*?)</p>', fit)[1])}")
            for level, body in re.findall(r'<li class="(block|warn|ok)">(.*?)</li>', fit, re.S):
                print(f"   gate {level}, {text(body)[:170]}")
            chosen = re.findall(r'<option value="([^"]+)" selected', fit)
            data = {"token": token, "ad": ad, "company": field(fit, "company") or "Test Company",
                    "title": field(fit, "title") or "Developer", "project": chosen}
            code, page, url = call(f"{base}/build", data)
            print(f"build {code}, without a reason the letter is {'not ready' if 'not ready</span>' in page else 'READY, WRONG'}")
            code, page, url = call(f"{base}/build", {**data, "why": "I like that your product solves a real problem for people."})
            slug = url.rsplit("/", 1)[-1]
            info = json.loads((work / "out" / slug / "application.json").read_text(encoding="utf-8"))
            print(f"build {code}, with a reason it is {'ready' if 'passes the checker' in page else 'NOT READY'}, "
                  f"PDF pages {info['pages']}, notes {info['notes']}")
            for name in ("cv.html", "cv.pdf", "cv.txt", "letter.txt", "application.md"):
                code, body, _ = call(f"{url}/file/{name}")
                print(f"   {name} {code}, {len(body)} characters")
            code, bad, _ = call(f"{url}/letter", {"token": token, "letter": "I have five years of COBOL — and SAP experience. I use SAP daily."})
            print(f"lie test {code}, {'caught' if 'not ready</span>' in bad else 'MISSED'}")
            before = copy.read_bytes()
            code, show, _ = call(f"{url}/tracker", {"token": token, "via": "Test"})
            same = copy.read_bytes() == before
            code2, done, _ = call(f"{url}/tracker", {"token": token, "via": "Test", "confirm": "yes", "fingerprint": field(show, "fingerprint")})
            added = len(copy.read_bytes().splitlines()) - len(before.splitlines())
            print(f"tracker preview {code}, file untouched {same}. Confirm {code2}, rows added {added}")
        print(f"\nFiles are in {work}")
    finally:
        server.terminate()
        server.wait(10)


if __name__ == "__main__":
    main(sys.argv[1:] or [ROOT / "sample" / "ad.txt"])

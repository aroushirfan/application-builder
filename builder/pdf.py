"""Print a page to PDF with the browser you already have, and count the pages."""
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

PLACES = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
          r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
          r"C:\Program Files\Google\Chrome\Application\chrome.exe",
          "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]


def find_browser():
    if os.environ.get("NO_BROWSER"):
        return None
    for name in ("msedge", "google-chrome", "chromium", "chrome"):
        if found := shutil.which(name):
            return found
    return next((p for p in PLACES if Path(p).exists()), None)


def _finished(path):
    return path.exists() and path.read_bytes().rstrip().endswith(b"%%EOF")


def _close(process):
    """Close the browser we started and its helpers, never a browser you have open."""
    if process.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            process.terminate()
        try:
            process.wait(10)
        except subprocess.TimeoutExpired:
            pass


def to_pdf(html_path, pdf_path):
    """Return the number of pages, or None when there is no browser or it fails."""
    browser = find_browser()
    if not browser:
        return None
    html_path, pdf_path = Path(html_path).resolve(), Path(pdf_path).resolve()
    pdf_path.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile_dir:
        try:
            process = subprocess.Popen(
                [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                 f"--user-data-dir={profile_dir}", "--no-pdf-header-footer",
                 f"--print-to-pdf={pdf_path}", html_path.as_uri()],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return None
        # Edge writes the file in seconds but can stay open for a minute, so watch the file instead
        stop = time.time() + 60
        while time.time() < stop and not _finished(pdf_path):
            if process.poll() is not None and not _finished(pdf_path):
                time.sleep(1)       # one last chance for a slow disk
                break
            time.sleep(0.2)
        _close(process)
    if not _finished(pdf_path):
        return None
    from pypdf import PdfReader
    return len(PdfReader(pdf_path).pages)

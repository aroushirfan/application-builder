"""Print a page to PDF with the browser you already have, and count the pages."""
import os
import shutil
import subprocess
import tempfile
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


def to_pdf(html_path, pdf_path):
    """Return the number of pages, or None when there is no browser or it fails."""
    browser = find_browser()
    if not browser:
        return None
    html_path, pdf_path = Path(html_path).resolve(), Path(pdf_path).resolve()
    pdf_path.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile_dir:
        try:
            subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                            f"--user-data-dir={profile_dir}", "--no-pdf-header-footer",
                            f"--print-to-pdf={pdf_path}", html_path.as_uri()],
                           timeout=60, capture_output=True, check=True)
        except (subprocess.SubprocessError, OSError):
            return None
    if not pdf_path.exists():
        return None
    from pypdf import PdfReader
    return len(PdfReader(pdf_path).pages)

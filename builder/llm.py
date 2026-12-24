"""Optional: ask a language model to smooth a paragraph. Off unless you set a key.

Works with any service that speaks the OpenAI chat format.
    LLM_API_KEY    your key
    LLM_BASE_URL   default https://api.openai.com/v1
    LLM_MODEL      default gpt-5-mini

The model only sees one paragraph that already passed the checker, never your phone,
email or name. Its answer goes through the same checker. If it fails, you keep the original.
"""
import json
import os
import urllib.error
import urllib.request

from .checker import Block, check_block

RULES = ("Rewrite the paragraph so it sounds natural and warm, like a person talking. Keep every fact and number "
         "exactly. Do not add skills, tools, numbers, praise or facts. Simple words. No long dashes and no colons. "
         "About the same length. Answer with the paragraph only.")


def enabled():
    return bool(os.environ.get("LLM_API_KEY"))


def ask(prompt, timeout=40):
    base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    body = {"model": os.environ.get("LLM_MODEL", "gpt-5-mini"),
            "messages": [{"role": "system", "content": RULES}, {"role": "user", "content": prompt}]}
    request = urllib.request.Request(f"{base}/chat/completions", data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {os.environ['LLM_API_KEY']}"})
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return json.load(answer)["choices"][0]["message"]["content"].strip()


def polish(letter, profile):
    """Try to rewrite each paragraph that is only claims. Returns notes about what happened."""
    notes = []
    if not enabled():
        return notes
    private = [profile.person[k] for k in ("name", "phone", "email")]
    for para in letter.paragraphs:
        claims = [b for b in para if b.kind == "claim"]
        if len(claims) != len(para) or not claims:
            continue                # greetings, gaps and your own words stay exactly as they are
        text = " ".join(b.text for b in claims)
        if any(p in text for p in private):
            continue
        ids = [i for b in claims for i in b.evidence]
        try:
            new = " ".join(ask(text).split())
        except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError, TypeError, AttributeError) as error:
            notes.append(f"The language model did not answer ({type(error).__name__}). Kept the template text.")
            return notes
        block = Block("claim", new, ids, claims[0].where + " (rewritten)")
        problems = check_block(block, profile)
        if len(new) > 1.6 * len(text) or len(new) < 0.4 * len(text):
            notes.append("Refused a rewrite because the length changed too much.")
        elif problems:
            notes.append(f"Refused a rewrite. {problems[0].message}")
        else:
            para[:] = [block]
            notes.append("Used a rewrite that passed the checker.")
    return notes

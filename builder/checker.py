"""The checker reads every sentence before you do.

It does not know what is true. It only knows what the profile can back up, and it
refuses anything else. It runs on template text, on LLM text and on your own edits.
"""
import re
from dataclasses import dataclass, field

from .skills import book


@dataclass
class Block:
    """One piece of text plus the evidence it leans on.

    kind: claim  says something about you, needs evidence
          gap    says what you cannot do yet
          why    your own words about the company
          plain  greeting, thanks, signature
    """
    kind: str
    text: str
    evidence: list = field(default_factory=list)
    where: str = ""


@dataclass
class Problem:
    where: str
    message: str
    text: str = ""


I_CLAIM = re.compile(
    r"\b(?:I|we)(?:.ve| have)? (?:also |already |often |mostly |even )*(?:built|build|used|use|know|work(?:ed)? with|wrote|write|"
    r"developed|develop|created|made|designed|led|ran|run|shipped|deployed|tested|automated|implemented|trained|"
    r"speak|am (?:good|skilled|experienced|fluent|confident))\b|"
    r"\bmy (?:\w+ ){0,2}(?:experience|skills?|background|knowledge|expertise)\b|\bI(?:.m| am) (?:an? )?(?:\w+ )?(?:experienced|"
    r"skilled|expert|fluent|proficient|comfortable|confident)\b|\bexperienced (?:in|with)\b|"
    r"\bI have (?:\w+ ){0,3}(?:experience|knowledge|skills)\b", re.I)
NOT_YET = re.compile(r"(haven.t|have not|not yet|new to me|don.t (?:have|know)|do not (?:have|know)|never used|"
                     r"(?:keen|eager|excited|want|like|love|happy) to learn|to learn more about|curious about|interested in)", re.I)
YEARS_CLAIM = re.compile(r"\b(?:I|my)\b.*\b(?:\d+\+?|two|three|four|five|six|several|many) years\b(?! old).*"
                         r"(?:experience|work|develop|programm|using|engineer)", re.I)
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def style_problems(text, profile, where=""):
    """Rules about how things are written, the same for every kind of text."""
    out = []
    if "—" in text or re.search(r"\s–\s", text) or re.search(r"\s--?\s", text):
        out.append(Problem(where, "Remove the long dash. Use a comma or a new sentence.", text))
    if re.search(r":(?=\s|$)", text):
        out.append(Problem(where, "Remove the colon in the sentence.", text))
    for rule in profile.banned:
        if re.search(rule["pattern"], text, re.I):
            out.append(Problem(where, rule["why"], text))
    for s in split_sentences(text):
        m = re.search(r"\b(?:fluent|fluently|native|professional|excellent|perfect)\b(?:\W+\w+){0,3}?\W+(Finnish|Swedish|German|Danish|Norwegian|French|Spanish)\b|"
                      r"\b(Finnish|Swedish|German|Danish|Norwegian|French|Spanish) (?:fluently|very well)\b", s, re.I)
        if m and re.search(r"\b(I|my)\b", s) and not re.search(r"\bnot\b|n.t\b|\byet\b", s):
            language = (m[1] or m[2]).capitalize()
            level = profile.person["languages"].get(language, "none")
            if level[:2] not in ("B2", "C1", "C2", "na"):
                out.append(Problem(where, f"Your {language} level is {level}, so this is too strong.", s))
        if YEARS_CLAIM.search(s) and profile.person["years_professional"] < 1:
            out.append(Problem(where, "This claims years of experience that your profile does not show.", s))
    gpa, scale = profile.person["gpa"], profile.person["gpa_scale"]
    for m in re.finditer(r"\b(?:GPA|grade average|grade point average)\b\D{0,15}(\d[.,]\d+)(?:\s*(?:/|out of)\s*(\d(?:[.,]\d+)?))?", text, re.I):
        if m[1].replace(",", ".") != gpa or (m[2] and float(m[2].replace(",", ".")) != float(scale)):
            out.append(Problem(where, f"The GPA must be {gpa}/{scale}.", text))
    return out


def _numbers(text):
    return {n.replace(",", "").rstrip(".") for n in NUMBER.findall(text)}


def check_block(block, profile):
    out = style_problems(block.text, profile, block.where)
    found = set(book().find(block.text))
    if block.kind == "claim":
        unknown = [i for i in block.evidence if i not in profile.evidence]
        if unknown or not block.evidence:
            out.append(Problem(block.where, f"No such evidence: {unknown or 'none given'}.", block.text))
            return out
        extra = found - profile.skills_of(block.evidence)
        if extra:
            out.append(Problem(block.where, f"The evidence does not show {', '.join(sorted(extra))}.", block.text))
        loose = _numbers(block.text) - _numbers(profile.text_of(block.evidence))
        if loose:
            out.append(Problem(block.where, f"The evidence does not contain the number {', '.join(sorted(loose))}.", block.text))
    elif block.kind == "gap":
        if not NOT_YET.search(block.text):
            out.append(Problem(block.where, "This is about a gap, so it must say you have not used it yet.", block.text))
        for sentence in split_sentences(block.text):
            bad = [s for s in book().find(sentence) if s not in profile.owned]
            if bad and not NOT_YET.search(sentence):
                out.append(Problem(block.where, f"Sounds like you know {', '.join(bad)}.", sentence))
    elif block.kind == "why":
        out += _loose_claims(block.text, profile, block.where)
    return out


def split_sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def _loose_claims(text, profile, where, allowed_numbers=frozenset()):
    """For text without evidence ids. 'You use Rust' is fine, 'I use Rust' needs proof."""
    out = []
    every_number = _numbers(" ".join(e.text for e in profile.evidence.values())) | set(allowed_numbers)
    for s in split_sentences(text):
        if not I_CLAIM.search(s):
            continue
        # judge each half on its own: "I haven't used C# yet, but I know Java"
        for part in re.split(r",? but |; ", s):
            bad = [x for x in book().find(part) if x not in profile.owned]
            if bad and not NOT_YET.search(part):
                out.append(Problem(where, f"Nothing in your profile shows {', '.join(bad)}.", s))
        loose = _numbers(s) - every_number
        if loose:
            out.append(Problem(where, f"The number {', '.join(sorted(loose))} is not in your profile.", s))
    return out


def check_blocks(blocks, profile):
    return [p for b in blocks for p in check_block(b, profile)]


def check_free_text(text, profile, ad_text="", signature=()):
    """Check a letter you edited by hand. Weaker than block checks, because the ids are gone."""
    out = []
    if "[WRITE" in text or re.search(r"\[[^\]]*\]", text):
        out.append(Problem("letter", "There is still a [placeholder] in the letter."))
    for i, para in enumerate([p for p in re.split(r"\n\s*\n", text) if p.strip()], 1):
        lines = [ln for ln in para.split("\n") if ln.strip() and ln.strip() not in signature]
        body = "\n".join(lines)
        where = f"paragraph {i}"
        out += style_problems(body, profile, where)
        out += _loose_claims(body, profile, where, _numbers(ad_text))
    return out

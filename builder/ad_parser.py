"""Turn a pasted job ad into clean text, sections and requirement lines."""
import re
from dataclasses import dataclass, field

# Lines that belong to the LinkedIn page around the ad, not to the ad.
START_MARKERS = re.compile(r"^\W*(about the job|bout the job|job description)\b", re.I | re.M)
END_MARKERS = re.compile(
    r"^\W*(unlock hiring insights|requirements added by the job poster|benefits found in job post|"
    r"about the company$|more jobs|similar jobs|set alert for similar jobs|how to recognize and avoid)",
    re.I | re.M)

MUST_HEAD = re.compile(
    r"(what we.{0,4}re looking for|what we are looking for|what we look for|what are we looking for|"
    r"(?:we are|we.re) looking for|looking for someone who|who you are|who are you|you will bring|you bring|"
    r"what you.{0,4}ll bring|what you bring|your background|your profile|about you\b|requirements|"
    r"qualifications|required skills|must.have|work experience|skills and experience|"
    r"what we expect|we expect|you have\b|you should have|what makes you|we hope you|you might be|"
    r"your skills|what you need|to succeed|skills & experience|what could you bring|we value|we appreciate|we hope for|"
    r"tarvitset|edellyty|odotamme|etsimme|osaamisella|vaadimme|toivomme|sinulla on)", re.I)
NICE_HEAD = re.compile(
    r"(nice.to.have|bonus|seen as an? (advantage|plus|merit)|advantage|desirable|preferred|"
    r"additional experience we value|good to have|considered a plus|extra points|would be a plus|"
    r"we also appreciate|it.s a plus|eduksi|plussaa)", re.I)
OTHER_HEAD = re.compile(
    r"(what you.{0,4}ll (do|be doing|get)|what will you do|you will get|responsibilit|we offer|what we offer|"
    r"offers? you|benefits|why (join|us|work)|about (us|the team|our|the company|[A-Z])|how to apply|"
    r"interested\??$|ready to|how we work|who we are|apply|in this role|your role|the role|tasks|"
    r"our (commitment|recruitment|values)|equal opportunit|what.s next|what happens|the impact|"
    r"join our team|data privacy|global benefits|recruitment process|location|what if you|should get in touch|mitä saat|tarjoamme|kiinnostuitko|näin rekrytointi|"
    r"tietoa meistä)",
    re.I)
NICE_INLINE = re.compile(
    r"(nice to have|a plus\b|an? (?:big |definite )?(?:advantage|bonus|merit|asset)\b|considered an? |"
    r"is an advantage|are an advantage|would be (?:great|nice|beneficial)|\bdesirable\b|"
    r"\bbeneficial\b|not (?:required|mandatory|a must)|eduksi|plussaa|meriitti)", re.I)
MUST_LINE = re.compile(
    r"\b(you have|you are (?!not)|you can|must have|we expect|required|requires?|need to have|"
    r"experience (?:in|with|of)|fluen(?:t|cy)|proficien|knowledge of|degree in|skills in|kokemusta|osaamista|taitoa)\b", re.I)


@dataclass
class Requirement:
    text: str
    must: bool


@dataclass
class Ad:
    text: str
    title: str = ""
    company: str = ""
    requirements: list = field(default_factory=list)
    language: str = "en"
    guessed: bool = False   # True when the ad had no clear requirement section


def clean(raw):
    """Remove markdown links and the web page around the ad."""
    text = raw.replace("\r\n", "\n").replace("\u00a0", " ").replace("\u200b", "")
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"</?pasted_content[^>]*>", "", text)
    head = text
    start = START_MARKERS.search(text)
    if start:
        text = text[start.end():]
    end = END_MARKERS.search(text)
    # ignore an end marker at the very top, it would throw the ad away
    if end and end.start() > 400:
        text = text[:end.start()]
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip(), head


def _is_heading(line):
    bare = line.strip(" *#:_-")
    return bool(bare) and len(bare) < 70 and not re.match(r"^\s*[*•▪·\-–]\s", line) \
        and not bare.endswith((".", ",", ";", "!"))


def _bullet(line):
    return re.match(r"^\s*(?:[*•▪·●○‣➤✔✅\-–]|\d+[.)])\s+(.*)", line)


def _sentences(line):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-ZÅÄÖ])", line) if s.strip()]


NOISE = re.compile(
    r"([?:]$|please (?:contact|call|note|find|turn|visit)|for (?:more|additional) information|any questions|"
    r"equal opportunit|apply (?:now|at the latest|by|through)|\blearn more\b|\bread (?:more|about)\b|"
    r"you have (?:the|an|a unique) opportunity|we would love to hear|we want to hear from you|cover letter|"
    r"^we are an? |^here you can|you can (?:also )?use (?:\d+|part)|opportunities we can|tick all|at our office|visit our)", re.I)


def is_must(line):
    """A line is optional when its first sentence says so."""
    return not NICE_INLINE.search(_sentences(line)[0])


def requirement_lines(text):
    """Walk the ad once, tracking which kind of section we are in."""
    mode, bullets, empty, found = None, 0, False, []
    for line in text.split("\n"):
        if not line.strip():
            continue
        bullet = _bullet(line)
        bare = (bullet.group(1) if bullet else line).strip(" *#_")
        if not bullet and (_is_heading(line) or bare.endswith(":")) and len(bare) < 120:
            # nice-to-have is tested first: "Additional experience we value"
            if NICE_HEAD.search(bare):
                mode, bullets, empty = "nice", 0, True
                continue
            if MUST_HEAD.search(bare):
                mode, bullets, empty = "must", 0, True
                continue
            if mode and empty and not OTHER_HEAD.search(bare):
                continue    # a sub-heading straight after the heading, "Experience of"
            if OTHER_HEAD.search(bare) or _is_heading(line):
                mode = None
                continue
        if bullet:
            bullets += 1
        elif bullets >= 2 and not (MUST_LINE.search(bare) or MUST_HEAD.search(bare)):
            mode = None     # normal text after a bullet list means the list is over
        if mode:
            for part in ([bare] if bullet else _sentences(bare)):
                if len(part) > 8 and not NOISE.search(part):
                    empty = False
                    found.append(Requirement(part, mode == "must" and is_must(part)))
    return found


def fallback_lines(text):
    """No clear section: take single sentences that sound like a requirement."""
    found = []
    for line in text.split("\n"):
        bullet = _bullet(line)
        for part in _sentences(bullet.group(1) if bullet else line):
            part = part.strip(" *")
            if 15 < len(part) < 400 and MUST_LINE.search(part) and not NOISE.search(part):
                found.append(Requirement(part, is_must(part)))
    return found


TITLE_WORDS = re.compile(
    r"(engineer|developer|specialist|analyst|trainee|intern\b|architect|scientist|consultant|programmer|"
    r"builder|designer|kehittäjä|harjoittelija|asiantuntija)", re.I)


def guess_title(head):
    for line in head.split("\n")[:25]:
        bare = line.strip(" *#_").replace("Job Title:", "").strip()
        if 5 < len(bare) < 90 and TITLE_WORDS.search(bare) and not bare.endswith((".", "!", "?")) \
                and not re.search(r"\b(we|our|you|is|are)\b", bare, re.I):
            return bare
    m = re.search(r"\b(?:looking for|hiring|seeking) (?:an? |our next )([A-Za-z][\w /\-]{4,60}?"
                  r"(?:engineer|developer|specialist|trainee|analyst))", head, re.I)
    return m.group(1).strip() if m else ""


def guess_company(head):
    for pattern in (r"^\W*About ([A-Z][\w&.\- ]{1,40})$", r"\bAt ([A-Z][\w&\-]+(?: [A-Z][\w&\-]+)?),? (?:we|you)\b",
                    r"\b([A-Z][\w&\-]+(?: (?:Oy|Oyj|Ltd|AB|Group))) is\b"):
        for m in re.finditer(pattern, head, re.M):
            name = m.group(1).strip()
            if name.lower() not in {"us", "you", "the job", "the company", "the role", "the team", "our team"} \
                    and not name.startswith(("The ", "This ", "Our ")):
                return name
    return ""


def language(text):
    """Very small language check: count common little words."""
    words = re.findall(r"[a-zåäö]+", text.lower())
    counts = {
        "fi": sum(w in {"ja", "on", "tai", "että", "sekä", "meillä", "olet", "sinulla", "voit", "ovat"} for w in words),
        "sv": sum(w in {"och", "att", "är", "som", "för", "dig", "vi", "med", "av", "på"} for w in words),
        "en": sum(w in {"and", "the", "to", "you", "with", "for", "our", "we", "of", "are"} for w in words)}
    best = max(counts, key=counts.get)
    return best if counts[best] else "en"


def parse(raw, title="", company=""):
    text, head = clean(raw)
    requirements = requirement_lines(text)
    guessed = len([r for r in requirements if r.must]) < 2
    if guessed:
        seen = "\n".join(r.text for r in requirements)
        requirements += [r for r in fallback_lines(text) if r.text not in seen]
    return Ad(text=text, title=title.strip() or guess_title(head),
              company=company.strip() or guess_company(head), requirements=requirements,
              language=language(text), guessed=guessed)

"""Compare each requirement with the evidence and say honestly how it looks."""
import re
from dataclasses import dataclass, field

from .skills import book

ANY_OF = re.compile(r"(\bor\b|such as|e\.g\.|\bsimilar\b|\blike\b|at least one|one of|for example|including|\btai\b|kuten)", re.I)
INTEREST = re.compile(r"\b(interest(?:ed)?|curio\w+|willing\w*|eager\w*|motivat\w+|passion\w*|enthusias\w+|desire|kiinnos\w+)\b", re.I)
SOFT = re.compile(
    r"\b(communicat\w*|team\w*|collaborat\w*|problem[- ]solving|analytical|self[- ]\w+|proactiv\w*|initiative|"
    r"independen\w*|mindset|attitude|detail|responsib\w*|ownership|organi[sz]ed?|flexib\w*|adaptab\w*|learn\w*|"
    r"curio\w+|interest\w*|motivat\w+|passion\w*|energy|spirit|reliable|creative|courage|care|comfortable|"
    r"feedback|ask for help|take pride|fast[- ]paced|oma-aloittei\w*)\b", re.I)
DEGREE = re.compile(r"\b(degree|bachelor.?s?|master.?s?|msc|bsc|m\.sc|b\.sc|phd|university-level|graduate[ds]?|tutkinto\w*)\b", re.I)
ENGLISH = re.compile(r"\b(english|englannin)\b", re.I)
OTHER_LANGUAGE = re.compile(r"\b(finnish|suomen|swedish|ruotsin|german|norwegian|danish)\b", re.I)
YEARS = re.compile(r"\b(\d+\s*(?:\+|-|–|—|to)?\s*\d*\s*years?|several years|vuoden)\b", re.I)


@dataclass
class Match:
    text: str
    must: bool
    status: str                     # met, partly, close, gap, soft, gate, check
    note: str
    have: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    near: dict = field(default_factory=dict)      # missing skill -> skill she has that is close
    evidence: list = field(default_factory=list)


LEVEL_NAMES = {"work": "internship", "project": "project", "other": "used", "course": "course"}


def match_one(req, profile):
    text, person = req.text, profile.person
    found = list(book().find(text))
    # "frontend development such as React": the broad word adds nothing when a precise one is there
    have = [s for s in found if s in profile.owned]
    missing = [s for s in found if s not in profile.owned]
    near = {}
    for s in missing:
        close = [n for n in book().near.get(s, []) if n in profile.owned]
        if close:
            near[s] = close[0]
    m = Match(text, req.must, "check", "I could not judge this one. Read it yourself.", have, missing, near)
    for s in have:
        for ev in profile.best_evidence(s, 2):
            if ev.id not in m.evidence:
                m.evidence.append(ev.id)

    if found:
        interest = INTEREST.search(text)
        if have and (not missing or ANY_OF.search(text)):
            m.status = "met"
            level = min((profile.evidence[profile.owned[s][0]].kind for s in have),
                        key=["work", "project", "other", "course"].index)
            m.note = f"{', '.join(have)}. Strongest proof is {LEVEL_NAMES[level]} level."
            if missing:
                m.note += f" You do not have {', '.join(missing)}, but the ad lists options."
        elif have:
            m.status = "partly"
            m.note = f"You have {', '.join(have)}. Missing {', '.join(missing)}."
        elif interest:
            m.status = "soft"
            m.note = f"Asks for interest in {', '.join(missing)}, which is new to you. Only say it if it is true."
        elif near:
            m.status = "close"
            m.note = "Not your skill yet. " + ". ".join(f"{n} is a head start for {s}" for s, n in near.items()) + "."
        else:
            m.status = "gap"
            m.note = f"No evidence for {', '.join(missing)}."
        if YEARS.search(text):
            m.note += " Also asks for years, see the hard gates."
        return m
    if YEARS.search(text) and re.search(r"experience|kokemu", text, re.I) and not re.search(r"stud(?:y|ies)", text, re.I):
        m.status, m.note = "gate", "About years of experience. See the hard gates."
    elif OTHER_LANGUAGE.search(text):
        m.status, m.note = "gate", "About a language. See the hard gates."
    elif DEGREE.search(text):
        masters_only = re.search(r"\b(master.?s|msc|m\.sc|phd)\b", text, re.I) \
            and not re.search(r"bachelor|bsc|b\.sc|equivalent|or similar", text, re.I)
        field_ok = any(f in text.lower() for f in person["degree_fields"])
        if masters_only and person["degree_level"] == "bachelor":
            m.status, m.note = "gap", "Asks for a master's degree. You have a bachelor's."
        elif field_ok:
            m.status, m.note, m.evidence = "met", f"{profile.education['degree']}.", [profile.education["id"]]
        else:
            m.status, m.note = "check", "Asks for a degree in a field I do not recognise as yours."
    elif ENGLISH.search(text):
        m.status, m.note = "met", f"English {person['languages'].get('English', '')}."
        m.evidence = ["person"]
    elif SOFT.search(text):
        m.status, m.note = "soft", "A personal quality. Show it with an example, the tool cannot prove it."
    return m


@dataclass
class Fit:
    verdict: str
    why: str
    matches: list
    gates: list
    counts: dict
    wanted: dict                    # skill -> weight, used to choose CV content
    missing: list


def assess(ad, gates, profile):
    matches = [match_one(r, profile) for r in ad.requirements]
    judged = [m for m in matches if m.must and m.status in ("met", "partly", "close", "gap")]
    counts = {s: sum(m.status == s for m in judged) for s in ("met", "partly", "close", "gap")}
    counts["judged"] = len(judged)
    counts["unsure"] = sum(m.must and m.status == "check" for m in matches)
    score = (counts["met"] + 0.5 * counts["partly"] + 0.25 * counts["close"]) / len(judged) if judged else 0

    blocks = [g for g in gates if g.level == "block"]
    years = any(g.name == "Years of experience" and g.level == "warn" for g in gates)
    said = f"{counts['met']} of {len(judged)} must-haves I could judge are met"
    if blocks:
        verdict = "Probably skip"
        why = f"{blocks[0].name}. {blocks[0].message} ({said}.)"
    elif len(judged) < 2:
        verdict, why = "Not enough to judge", "The ad has few clear requirements. Read it yourself."
    elif score >= 0.75 and not years:
        verdict, why = "Good fit", f"{said} and there is no hard gate in the way."
    elif score >= 0.5:
        verdict, why = "Worth applying", f"{said}." + (" It asks for more years than you have." if years else "")
    else:
        verdict, why = "Stretch", f"Only {said[0].lower() + said[1:]}."

    wanted = {}
    for skill in book().find(ad.text):
        wanted[skill] = 1
    for m in matches:
        for skill in m.have + m.missing:
            wanted[skill] = max(wanted.get(skill, 0), 3 if m.must else 2)
    for skill in book().find(ad.title):
        wanted[skill] = 4
    missing = [s for s, w in sorted(wanted.items(), key=lambda x: -x[1]) if s not in profile.owned and w >= 2]
    return Fit(verdict, why, matches, gates, counts, wanted, missing)

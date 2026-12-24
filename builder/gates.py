"""Hard gates: the things that end an application no matter how good the skills are.

Each gate returns a level:
  block  you do not meet something the ad says is required
  warn   could be a problem, ask or check first
  ok     the ad mentions it and you are fine
"""
import re
from dataclasses import dataclass
from datetime import date

LEVELS = ["", "A1", "A2", "B1", "B2", "C1", "C2"]


@dataclass
class Gate:
    name: str
    level: str
    message: str
    quote: str = ""


def _sentences(text):
    parts = re.split(r"\n+|(?<=[.!?])\s+(?=[A-ZÅÄÖ*])", text)
    return [p.strip(" *•▪-\t") for p in parts if p.strip(" *•▪-\t")]


def _level(value):
    base = (value or "")[:2].upper()
    return LEVELS.index(base) if base in LEVELS else 0


OPTIONAL = re.compile(
    r"(a plus|advantage|bonus|nice to have|merit|asset|beneficial|not (?:a |an )?(?:required|requirement|must|"
    r"necessary|mandatory|needed)|no finnish|don.t (?:need|require)|eduksi|plussaa|desirable|appreciated|helpful|"
    r"(?:do not|don.t|does not) speak|would like|preferabl|ideally)", re.I)
LANG_WORDS = re.compile(
    r"(fluen|native|proficien|professional|excellent|good|strong|written|spoken|skills?\b|speak|command of|"
    r"working language|language|required|must|sujuva|taito|taidon|taitoa|välttämät|erinomai|flytande)", re.I)


def language_gate(text, ad_language, person):
    gates = []
    for lang, words in (("Finnish", r"finnish|suomen|suomea|suomeksi"), ("Swedish", r"swedish|ruotsin|svenska"),
                        ("German", r"\bgerman\b"), ("Danish", r"\bdanish\b"), ("Norwegian", r"\bnorwegian\b")):
        mine = person["languages"].get(lang, "")
        need, soft = None, None
        for s in _sentences(text):
            if not re.search(words, s, re.I) or not LANG_WORDS.search(s) or len(s) > 400:
                continue
            if re.search(r"(finnish|swedish|german) (company|market|consumer|customer|brand|law|tax|startup|society)", s, re.I) \
                    and not re.search(r"fluen|proficien|native|skills", s, re.I):
                continue
            # "Fluent Finnish and English. Swedish would be a plus" is two sentences, so
            # an optional word only softens the language in its own sentence.
            if OPTIONAL.search(re.sub(r"\([^)]*\)", "", s)):
                soft = soft or s
            else:
                need = need or s
        if need:
            enough = _level(mine) >= LEVELS.index("B2")
            either = re.search(r"\b(finnish|suomen)\b.{0,12}\b(or|tai)\b.{0,12}\b(english|englannin)|"
                               r"\benglish\b.{0,12}\bor\b.{0,12}\bfinnish\b", need, re.I)
            if enough or either:
                gates.append(Gate(f"{lang} language", "ok", f"Asked for, you have {mine or 'English as the alternative'}.", need))
            else:
                gates.append(Gate(f"{lang} language", "block",
                                  f"The ad asks for working {lang}. You have {mine or 'none'}.", need))
        elif soft:
            gates.append(Gate(f"{lang} language", "ok", f"{lang} is optional here. You have {mine or 'none'}.", soft))
    if ad_language == "fi" and not any(g.name == "Finnish language" for g in gates):
        gates.append(Gate("Finnish language", "warn",
                          f"The ad is written in Finnish and does not say if English is enough. You have "
                          f"{person['languages'].get('Finnish', 'none')}. Ask before you spend time on it."))
    if ad_language == "sv" and not any(g.name == "Swedish language" for g in gates):
        gates.append(Gate("Swedish language", "warn", "The ad is written in Swedish. Check that English is enough."))
    return gates


NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "ten": 10,
           "yhden": 1, "kahden": 2, "kolmen": 3, "neljän": 4, "viiden": 5}
YEARS = re.compile(
    r"(?P<low>\d+|" + "|".join(NUMBERS) + r")\s*(?P<plus>\+|(?:-|–|—|to)\s*\d+\s*\+?)?\s*(?:\(\d+\)\s*)?"
    r"(?:years?|yrs?|vuoden|vuotta)", re.I)


def experience_gate(text, person):
    have = person["years_professional"]
    best = None
    for s in _sentences(text):
        if not re.search(r"experience|background|track record|kokemus|työkokemu|worked", s, re.I) or len(s) > 500:
            continue
        if re.search(r"\b(we have|our (team|company|experience)|founded|has been|for over|over the (past|last))\b", s, re.I):
            continue
        if re.search(r"not (?:a )?(?:required|requirement)", s, re.I):
            continue
        if re.search(r"\b(several|many) years|usean vuoden|\bsolid (?:professional |industry )?experience\b", s, re.I) \
                and not re.search(r"\d", s):
            solid = "solid" in s.lower() and "years" not in s.lower()
            candidate = (2 if solid else 3, s)
        else:
            m = YEARS.search(s)
            if not m or re.search(r"(up to|less than|under|max(?:imum)?|alle|enintään)\s*$", s[:m.start()], re.I) \
                    or re.search(r"(university|studies|study|degree)", s[m.end():m.end() + 40], re.I):
                continue
            low = m.group("low").lower()
            candidate = (int(low) if low.isdigit() else NUMBERS[low], s)
        # an ad can list several levels, the lowest one is the door that is open
        if best is None or candidate[0] < best[0]:
            best = candidate
    if not best:
        return []
    need, quote = best
    if need <= max(have, 0.5):
        return [Gate("Years of experience", "ok", f"Open from {need} year(s). You have {have} professional.", quote)]
    if need >= 3:
        return [Gate("Years of experience", "block",
                     f"Asks for about {need}+ years. You have {have} professional, plus projects.", quote)]
    return [Gate("Years of experience", "warn",
                 f"Asks for about {need} year(s). You have {have} professional, plus projects. A stretch, not a wall.", quote)]


def simple_gates(text, title, person):
    """Gates that are a pattern plus a fact about the person."""
    gates = []
    sentences = _sentences(text)

    def first(pattern, avoid=None):
        for s in sentences:
            if re.search(pattern, s, re.I) and not (avoid and re.search(avoid, s, re.I)):
                return s
        return None

    s = first(r"(security clearance|security check|background check|turvallisuusselvity|clearance (?:is )?required|"
              r"säkerhetsprövning)")
    if s and not person["eu_citizen"]:
        gates.append(Gate("Security clearance", "warn",
                          "A clearance can be harder or slower for a non-EU citizen. Ask early if it rules you out.", s))
    s = first(r"((finnish|eu|eea|nato|european union|swedish|us) (?:member state )?(citizen|national)|"
              r"citizenship (?:is |of )|suomen kansalai)", r"regardless|irrespective|without regard|discriminat")
    if s and not person["eu_citizen"]:
        gates.append(Gate("Citizenship", "block", "The ad asks for a citizenship you do not have.", s))
    s = first(r"(no (?:visa )?sponsor|(?:not|cannot|can.t|unable to|don.t) (?:be able to )?(?:provide |offer )?(?:visa )?"
              r"sponsor|valid work permit|existing (?:right|permission) to work|right to work|work authori[sz]ation|"
              r"eligible to work|legally (?:entitled|authori[sz]ed))")
    if s:
        gates.append(Gate("Work permit", "warn", person["permit_note"], s))
    if not person["is_student"]:
        s = first(r"(currently (?:enrolled|studying|a student)|must be (?:a )?(?:student|enrolled)|student status|"
                  r"you are (?:a |an )?(?:[\w\-]+ )?student\b|valid study right|opiskelupaik|olet opiskelija|"
                  r"(?:last|final|second|third)[- ]year (?:[\w\-]+ )?student|"
                  r"(?:pursuing|working towards) (?:a|your|an) .{0,30}degree|combined with your studies|"
                  r"students? (?:only|with at least)|for students\b)",
                  r"students? (?:and|or) (?:recent )?(?:graduates|alumni)|or recent(?:ly)? graduat|graduates? and students|"
                  r"studied|completed|nearly completed|graduated|close to graduation")
        if s:
            soft = re.search(r"can be combined|combined with your studies", s, re.I)
            gates.append(Gate("Students only", "warn" if soft else "block",
                              "This looks meant for current students, and you have graduated. "
                              + ("Ask if graduates can apply." if soft else "Check before applying."), s))
    if re.search(r"\b(senior|lead|principal|head of|staff engineer|architect|manager|director)\b", title, re.I):
        gates.append(Gate("Seniority", "block", f"The title is \"{title}\", which is above early career."))
    return gates


PLACES = ["Tampere", "Turku", "Oulu", "Vaasa", "Jyväskylä", "Lahti", "Kuopio", "Joensuu", "Lappeenranta", "Pori",
          "Salo", "Rovaniemi", "Kokkola", "Seinäjoki", "Stockholm", "Tukholma", "Gothenburg", "Malmö", "Lund",
          "Copenhagen", "Oslo", "Tallinn", "Berlin", "Munich", "London", "Amsterdam", "Dublin", "Paris", "Zurich"]


def location_gate(text, head, person):
    area = f"{head[:1500]}\n{text}"
    if any(re.search(rf"\b{re.escape(home)}", area, re.I) for home in person["home_area"]):
        return []
    if re.search(r"\b(fully remote|remote[- ]first|100% remote|working model: remote|work from anywhere)\b", area, re.I):
        return []
    hits = [(m.start(), p) for p in PLACES if (m := re.search(rf"\b{p}", area))]
    if not hits:
        return []
    place = min(hits)[1]
    return [Gate("Location", "warn", f"Looks based in {place}, outside your home area. "
                                     "Only say you will relocate if you mean it.")]


MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
     "december"])}


def find_deadline(text, today):
    """Find 'apply by ...' dates. Without a year, pick the closest one that makes sense."""
    for s in _sentences(text):
        if not re.search(r"(apply|application|deadline|latest|viimeistään|mennessä|closes|by the end|until)", s, re.I):
            continue
        day = month = year = None
        if m := re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?(?: of)? (" + "|".join(MONTHS) + r")\b,?\s*(20\d\d)?", s, re.I):
            day, month, year = int(m[1]), MONTHS[m[2].lower()], m[3]
        elif m := re.search(r"\b(" + "|".join(MONTHS) + r")\s+(\d{1,2})(?:st|nd|rd|th)?\b,?\s*(20\d\d)?", s, re.I):
            day, month, year = int(m[2]), MONTHS[m[1].lower()], m[3]
        elif m := re.search(r"\b(\d{1,2})\.(\d{1,2})\.(20\d\d)?", s):
            day, month, year = int(m[1]), int(m[2]), m[3]
        if not day:
            continue
        try:
            if year:
                return date(int(year), month, day)
            found = date(today.year, month, day)
            # "January 18th" read in December means next January
            return found.replace(year=today.year + 1) if (today - found).days > 180 else found
        except ValueError:
            continue
    return None


def check(ad, head, person, today=None):
    today = today or date.today()
    gates = (language_gate(ad.text, ad.language, person) + experience_gate(ad.text, person)
             + simple_gates(ad.text, ad.title, person) + location_gate(ad.text, head, person))
    deadline = find_deadline(ad.text, today)
    if deadline and deadline < today:
        gates.append(Gate("Deadline", "block", f"The deadline was {deadline.isoformat()}."))
    elif deadline:
        left = (deadline - today).days
        gates.append(Gate("Deadline", "ok", f"{deadline.isoformat()}, {left} day(s) left."))
    order = {"block": 0, "warn": 1, "ok": 2}
    return sorted(gates, key=lambda g: order[g.level]), deadline

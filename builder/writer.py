"""Choose the content for one ad and put it into a CV and a letter.

Nothing here writes new facts. It picks sentences from the profile, orders them, and
keeps the evidence ids next to every sentence so the checker can look them up.
"""
import re
from dataclasses import dataclass, field

from .checker import Block
from .skills import BROAD, book

MAX_PROJECTS, MIN_PROJECTS = 6, 3


# ---------- choosing
def _worth(skills, wanted, profile, covered=()):
    """How much a set of skills says about this ad. Rare skills count more than Python,
    which is in nearly every project. A skill already shown counts a quarter."""
    total = 0
    for s in book().expand(skills):
        if s in wanted:
            projects = sum(s in book().expand(p["skills"]) for p in profile.projects) or 1
            total += wanted[s] * (0.5 + 1.5 / projects) * (0.25 if s in covered else 1)
    return total


def rank_projects(profile, wanted, first=()):
    """Best project for the ad first. Ids in `first` are your own choice and always win."""
    chosen = [p for i in first for p in profile.projects if p["id"] == i]
    left, order, covered = list(profile.projects), [], set()
    while left:
        def score(p):
            # a project with a long skill list should not win only because the list is long
            return _worth(p["skills"], wanted, profile, covered) / len(p["skills"]) ** 0.4 + p.get("base", 0) * 0.3
        best = chosen.pop(0) if chosen else max(left, key=score)
        left.remove(best)
        order.append(best)
        covered |= book().expand(best["skills"]) & set(wanted)
    return order


def pick_bullets(item, wanted, profile, limit):
    bullets = item["bullets"]
    score = {b["id"]: b.get("base", 0) + _worth(b.get("skills", []), wanted, profile) for b in bullets}
    keep = sorted(bullets, key=lambda b: -score[b["id"]])[:limit]
    return [b for b in bullets if b in keep]


def pick_skill_lines(profile, wanted, limit=17):
    groups = {}
    lines = []
    for i, line in enumerate(profile.skill_lines):
        hit = sum(wanted.get(s, 0) for s in line["skills"])
        if hit or not line.get("only_if_asked"):
            lines.append((hit, -i, line))
    keep = sorted(lines, key=lambda x: (-x[0], -x[1]))[:limit]
    for hit, _, line in keep:
        groups.setdefault(line["group"], []).append((hit, line))
    ordered = sorted(groups.items(), key=lambda g: -max(h for h, _ in g[1]))
    return [(name, [ln for _, ln in items]) for name, items in ordered]


def pick_summary(profile, wanted, extra=2):
    optional = [s for s in profile.summary if not s.get("always")]
    best = sorted(optional, key=lambda s: -_worth(s.get("skills", []), wanted, profile))[:extra]
    best = [s for s in best if _worth(s.get("skills", []), wanted, profile) > 0]
    if len(best) < extra:
        best += [s for s in optional if s not in best][:extra - len(best)]
    return [s for s in profile.summary if s.get("always") or s in best]


# ---------- CV
@dataclass
class CV:
    headline: str
    contact_line: str
    summary: list
    skills: list
    experience: list
    projects: list
    blocks: list = field(default_factory=list)


def headline(ad, profile, wanted):
    """Ad title plus the three skills it asks for most that you can prove."""
    def order(s):
        return (s in BROAD, -wanted[s], list(wanted).index(s))
    names = [s for s in sorted(wanted, key=order) if s in profile.owned and s not in ad.title]
    title = re.sub(r"\s*[—–:|(].*$", "", ad.title).strip() or "Software Engineer"
    return " · ".join([title] + ([", ".join(names[:3])] if names else []))


def build_cv(ad, fit, profile, relocate_to="", projects=5, first=()):
    wanted = fit.wanted
    p = profile.person
    cv = CV(headline=headline(ad, profile, wanted),
            contact_line=" · ".join([p["location"], p["work_right_line"]]
                                    + ([f"open to relocating to {relocate_to}"] if relocate_to else [])),
            summary=pick_summary(profile, wanted), skills=pick_skill_lines(profile, wanted),
            experience=[{**e, "bullets": pick_bullets(e, wanted, profile, 4)} for e in profile.experience],
            projects=[{**x, "bullets": pick_bullets(x, wanted, profile, 2 if i < 2 else 1)}
                      for i, x in enumerate(rank_projects(profile, wanted, first)[:min(projects, MAX_PROJECTS)])])
    b = cv.blocks
    proven = [s for s in book().find(cv.headline.partition(" · ")[2]) if s in profile.owned]
    if proven:
        b.append(Block("claim", cv.headline.partition(" · ")[2], [i for s in proven for i in profile.owned[s][:1]], "CV headline"))
    b += [Block("claim", s["text"], s["evidence"], "CV summary") for s in cv.summary]
    for _, lines in cv.skills:
        for ln in lines:
            ids = [i for s in ln["skills"] for i in profile.owned[s]] + [profile.education["id"]]
            b.append(Block("claim", ln["text"], ids, "CV skills"))
    for it in cv.experience + cv.projects:
        where = f"CV, {it.get('org') or it['name']}"
        b.append(Block("claim", it["stack"], [it["id"]], where))
        b += [Block("claim", x["text"], [x["id"]], where) for x in it["bullets"]]
    return cv


def cv_text(cv, profile):
    """The same CV as plain text, for forms that ask you to paste it."""
    p, e = profile.person, profile.education
    out = [p["name"], cv.headline, cv.contact_line, f"{p['phone']} | {p['email']}", f"{p['github']} | {p['linkedin']}", "",
           "SUMMARY", " ".join(s["text"] for s in cv.summary), "", "SKILLS"]
    out += [f"{group}. " + ", ".join(ln["text"] for ln in lines) for group, lines in cv.skills]
    out += ["", "EXPERIENCE"]
    for x in cv.experience:
        out += [f"{x['title']}, {x['org']}, {x['place']}", x["dates"], x["stack"]] + [f"- {b['text']}" for b in x["bullets"]] + [""]
    out += ["PROJECTS"]
    for x in cv.projects:
        out += [f"{x['name']} ({x['team']})", x["stack"]] + [f"- {b['text']}" for b in x["bullets"]] + [""]
    out += ["EDUCATION", f"{e['degree']}, {e['school']}", f"{e['dates']}, {e['status']}, GPA {p['gpa']}/{p['gpa_scale']}",
            f"{e['highlight']} ({e['credits']})", "", "LANGUAGES", "; ".join(p["language_lines"])]
    return "\n".join(out) + "\n"


# ---------- letter
@dataclass
class Letter:
    paragraphs: list            # list of lists of Block
    ready: bool
    signature: list

    @property
    def blocks(self):
        return [b for para in self.paragraphs for b in para]

    @property
    def text(self):
        body = "\n\n".join(" ".join(b.text for b in para) for para in self.paragraphs)
        return body + "\n\nBest regards,\n" + "\n".join(self.signature) + "\n"


def _article(word):
    return "an" if word[:1].lower() in "aeio" else "a"


def _join(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " or " + names[-1]


def gap_block(fit, profile):
    """Name at most two real gaps from the must-haves, then say what is close to them."""
    names, near = [], {}
    for m in fit.matches:
        if m.must and m.status in ("partly", "close", "gap"):
            for s in m.missing:
                if s not in names:
                    names.append(s)
                    if s in m.near:
                        near[s] = m.near[s]
    names = sorted(names, key=lambda s: s not in near)[:2]
    if not names:
        return None
    close = list(dict.fromkeys(near[s] for s in names if s in near))
    ending = f"but I know {' and '.join(book().say[c] for c in close)}, so I have a good place to start." if close \
        else f"but I'm keen to learn {'it' if len(names) == 1 else 'them'}."
    return Block("gap", f"I haven't worked with {_join([book().say[n] for n in names])} yet, {ending}", [], "letter, gap")


def build_letter(ad, fit, profile, why="", relocate=False, greeting="", first=()):
    company = ad.company or "this company"
    title = re.sub(r"\s*[—–:|(].*$", "", ad.title).strip() or "developer"
    ranked = rank_projects(profile, fit.wanted, first)
    first, second = ranked[0], ranked[1]
    why = why.strip()
    opener = why or (f"[WRITE THIS YOURSELF. One or two true sentences on why {company} and this work. "
                     "The tool cannot know this, and it is the part people read.]")

    def about(item, lead):
        lt = item["letter"]
        return Block("claim", f"{lead} {lt['noun']}. {lt['text']}", [lt["id"]], f"letter, {item['name'].split(',')[0]}")

    lp = profile.letter
    paragraphs = [
        [Block("plain", greeting.strip() or (f"Dear {ad.company} team," if ad.company else "Dear hiring team,"), [], "letter")],
        [Block("why", f"I'd love to join you as {_article(title)} {title}.", [], "letter, opening"),
         Block("why", opener, [], "letter, why")],
        [Block("claim", lp["degree"]["text"], [lp["degree"]["id"]], "letter, degree"),
         about(first, "The project closest to this role is")],
        [about(second, "I'd also like to show you")]]
    last = [Block("claim", e["letter"]["text"], [e["letter"]["id"]], "letter, internship") for e in profile.experience[:1]]
    gap = gap_block(fit, profile)
    if gap:
        last.append(gap)
    paragraphs.append(last)
    closing = [Block("claim", lp["growth"]["text"], [lp["growth"]["id"]], "letter, growth")]
    if relocate:
        closing.append(Block("claim", lp["relocate"]["text"], [lp["relocate"]["id"]], "letter, relocate"))
    closing.append(Block("plain", "Thank you for reading my application. I'd be glad to talk or show you any of these projects.",
                         [], "letter"))
    paragraphs.append(closing)
    p = profile.person
    signature = [p["name"], p["phone"], p["email"], re.sub(r"^https?://(www\.)?", "", p["github"])]
    return Letter(paragraphs, bool(why), signature)

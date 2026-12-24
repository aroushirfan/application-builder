"""Load the one profile file and give every claim an evidence id."""
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .skills import book


@dataclass
class Evidence:
    id: str
    label: str              # what a person sees, "Travel Concierge"
    kind: str               # work, project, course or other
    text: str               # every word we are allowed to lean on
    skills: set = field(default_factory=set)


class ProfileError(ValueError):
    pass


class Profile:
    def __init__(self, data):
        self.data = data
        self.person = data["person"]
        self.banned = data.get("rules", {}).get("banned", [])
        self.education = data["education"]
        self.experience = data.get("experience", [])
        self.projects = data.get("projects", [])
        self.skill_lines = data.get("skill_lines", [])
        self.summary = data.get("summary", [])
        self.letter = data.get("letter", {})
        self.evidence = {}
        self._index()
        self.owned = {}                 # skill -> [evidence ids], strongest first
        for ev in self.evidence.values():
            for skill in book().expand(ev.skills):
                self.owned.setdefault(skill, []).append(ev.id)
        rank = {"work": 0, "project": 1, "other": 2, "course": 3}
        for ids in self.owned.values():
            ids.sort(key=lambda i: (rank[self.evidence[i].kind], "." in i[5:]))
        self._validate()

    # ---- building the index
    def _add(self, id_, label, kind, text, skills):
        if id_ in self.evidence:
            raise ProfileError(f"The id {id_} is used twice.")
        unknown = set(skills) - set(book().names)
        if unknown:
            raise ProfileError(f"{id_} lists skills that are not in data/skills.yaml: {sorted(unknown)}")
        self.evidence[id_] = Evidence(id_, label, kind, text, set(skills))

    def _index(self):
        p, e = self.person, self.education
        self._add("person", "About you", "other",
                  " ".join(str(p.get(k, "")) for k in ("name", "location", "work_right_line"))
                  + " " + " ".join(f"{k} {v}" for k, v in p["languages"].items()), [])
        self._add(e["id"], e["school"], "course",
                  " ".join(str(v) for k, v in e.items() if k not in ("id", "courses"))
                  + f" GPA {p['gpa']}/{p['gpa_scale']} " + " ".join(f"{k} {v}" for k, v in p["languages"].items()), [])
        for c in e.get("courses", []):
            self._add(c["id"], f"Course, {c['name']}", "course", c["name"], c["skills"])
        for kind, items in (("work", self.experience), ("project", self.projects)):
            for it in items:
                label = f"{it['title']}, {it['org']}" if kind == "work" else it["name"].split(",")[0]
                whole = " ".join([label, it.get("name", ""), it.get("team", ""), it.get("dates", ""), it["stack"],
                                  it.get("link", "")] + [b["text"] for b in it["bullets"]]
                                 + [it["letter"].get("noun", ""), it["letter"]["text"]])
                self._add(it["id"], label, kind, whole, it["skills"])
                # parts of an item can lean on the whole item
                for part in it["bullets"] + [it["letter"]]:
                    self._add(part["id"], label, kind, whole, it["skills"])
        for o in self.data.get("other_evidence", []):
            self._add(o["id"], o["text"], "other", o["text"], o["skills"])

    def _validate(self):
        for line in self.skill_lines:
            missing = set(line["skills"]) - set(self.owned)
            if missing:
                raise ProfileError(f"Skill line {line['id']} claims {sorted(missing)} without evidence.")
        for s in self.summary:
            for id_ in s["evidence"]:
                if id_ not in self.evidence:
                    raise ProfileError(f"Summary {s['id']} points to unknown evidence {id_}.")

    # ---- questions other modules ask
    def skills_of(self, ids):
        names = set()
        for i in ids:
            names |= self.evidence[i].skills
        return book().expand(names)

    def text_of(self, ids):
        return " ".join(self.evidence[i].text for i in ids)

    def best_evidence(self, skill, limit=3):
        """Top evidence for a skill, one entry per project, as Evidence objects."""
        seen, best = set(), []
        for id_ in self.owned.get(skill, []):
            ev = self.evidence[id_]
            if ev.label not in seen:
                seen.add(ev.label)
                best.append(ev)
        return best[:limit]

    def cautions_for(self, ids):
        notes = []
        for it in self.experience + self.projects:
            if any(i == it["id"] or i.startswith(it["id"] + ".") for i in ids):
                notes += [f"{it.get('name', it.get('org')).split(',')[0]}. {c}" for c in it.get("cautions", [])]
        return notes


_cache = {}


def load(path):
    """Read the profile. The same file is not read twice until you change it."""
    path = Path(path)
    stamp = (str(path.resolve()), path.stat().st_mtime_ns)
    if stamp not in _cache:
        _cache.clear()
        _cache[stamp] = _read(path)
    return _cache[stamp]


def _read(path):
    try:
        return Profile(yaml.safe_load(path.read_text(encoding="utf-8")))
    except KeyError as missing:
        raise ProfileError(f"{path.name} is missing the field {missing}.") from missing

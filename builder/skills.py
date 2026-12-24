"""Find known skill names in text.

One regular expression per skill, built from data/skills.yaml. Word edges are
written by hand because "\\b" does not work next to symbols as in C# or .NET.
"""
import re
from functools import lru_cache
from pathlib import Path

import yaml

SKILLS_FILE = Path(__file__).resolve().parent.parent / "data" / "skills.yaml"


# Finnish glues case endings onto names: "Reactilla", "TypeScriptillä", "MCP:n".
FINNISH_ENDING = r"(?::?(?:i?ll[aä]|i?ss[aä]|i?st[aä]|i?lle|i?lt[aä]|ien|in|en|n|t[aä]|i?[aä])|-\w+)?"


# Wide words that are true for many people. Good for matching, weak in a headline.
BROAD = {"Full-stack development", "Backend development", "Frontend development", "Mobile development", "Databases",
         "Automated testing", "Git", "Code review", "Cloud platforms", "Technical documentation", "Data analysis",
         "Object-oriented programming", "Software design", "Data modelling", "Generative AI", "Excel",
         "Agile/Scrum", "Networking", "AI coding tools"}


class SkillBook:
    def __init__(self, raw):
        self.near = {}
        self.implies = {}
        self.say = {n: i.get("say", n) for n, i in raw.items()}     # how to write it inside a sentence
        self._patterns = []
        for name, info in raw.items():
            self.near[name] = info.get("near") or []
            self.implies[name] = info.get("implies") or []
            for alias in info["alias"]:
                exact = alias.startswith("=")
                word = alias[1:] if exact else alias
                # longest alias first, so "React Native" wins over "React"
                self._patterns.append((len(word), name, re.compile(
                    r"(?<![\w.#+-])" + re.escape(word) + FINNISH_ENDING + r"(?![\w#+])(?!\.\w)",
                    0 if exact else re.IGNORECASE)))
        self._patterns.sort(key=lambda p: -p[0])
        self.names = list(raw)
        unknown = {s for lists in (self.near, self.implies)
                   for names in lists.values() for s in names} - set(self.names)
        if unknown:
            raise ValueError(f"skills.yaml points to unknown skills: {sorted(unknown)}")

    def find(self, text):
        """Return {skill: the words that matched}, in the order they appear."""
        found, taken = [], [False] * len(text)
        for _, name, pattern in self._patterns:
            for m in pattern.finditer(text):
                if any(taken[m.start():m.end()]):
                    continue
                taken[m.start():m.end()] = [True] * (m.end() - m.start())
                found.append((m.start(), name, m.group(0)))
        result = {}
        for _, name, words in sorted(found):
            result.setdefault(name, words)
        return result

    def expand(self, names):
        """Add everything the given skills imply (Next.js implies React, and so on)."""
        todo, done = list(names), set()
        while todo:
            name = todo.pop()
            if name not in done:
                done.add(name)
                todo.extend(self.implies.get(name, []))
        return done


@lru_cache(maxsize=1)
def book():
    return SkillBook(yaml.safe_load(SKILLS_FILE.read_text(encoding="utf-8")))

# Application builder, details for developers

The simple version is in the [README](../README.md).

Paste a job ad. Get an honest answer about the fit, a one-page CV, a letter draft and a tracker row.
It runs on your own computer and sends nothing anywhere unless you turn on the optional language model. You read everything and you apply yourself.

## What makes it different

Most CV tools rewrite your text to match the ad. This one can only use sentences from your own profile file.
Every sentence carries an evidence id, and a checker refuses skills or numbers that the evidence does not show.

1. **Hard gates first.** Language level, years, students only, citizenship, clearance, permit, place, seniority and deadline.
2. **Then the requirements,** one by one, with the project that proves each one. It shows counts, not a match percentage.
3. **CV** in one template, with the most relevant projects first. It drops the last project until the PDF fits one page. You also get plain text.
4. **Letter** that says one real gap out loud. It stays "not ready" until you write why you want this job.
5. **Tracker row** that you see before it is written. The old file is kept as a backup.

Why it works this way is in [docs/research.md](research.md).

## Run it

Windows PowerShell, from this folder.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python app.py
```

Open http://127.0.0.1:5000. Without your own profile it uses a made-up person, so you can try it with `sample/ad.txt`.

## Use your own facts

Copy `sample/profile.yaml` to `private/profile.yaml` and change everything. The `private` folder is never committed.
The app refuses to start a page if a skill line has no evidence or if a skill name is misspelled.

| Setting | What it does | Default |
|---|---|---|
| `BUILDER_PROFILE` | your profile file | `private/profile.yaml`, else the sample |
| `BUILDER_OUT` | where applications are saved | `private/applications` |
| `BUILDER_TRACKER` | your tracker, a Markdown table that starts with a `#` column | `private/tracker.md` |
| `PORT` | port | 5000 |
| `LLM_API_KEY` | turns on optional rewriting | off |
| `LLM_BASE_URL`, `LLM_MODEL` | any service with the OpenAI chat format | OpenAI, `gpt-5-mini` |

With a key, letter paragraphs go to that provider when you tick the box. Your name, phone and email are not sent.
A rewrite that fails the checker is thrown away.

## Test it

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python tools\drive.py sample\ad.txt
```

The second command starts the real app, uses it over HTTP and prints what happened. It works on a copy of the tracker.

## What it does badly

- It matches words, not meaning. A skill that is not in `data/skills.yaml` is marked "read it".
- "Used in one project" and "used every day" both count as yes. The note tells you how strong the proof is.
- Vague ads give no verdict. Finnish ads work partly. Other languages do not.
- Gates are patterns. An unusual sentence can slip through, so still read the ad.
- After you edit the letter by hand, the check is looser, because the evidence ids are gone. It catches first-person claims about skills you do not have, not every untrue sentence. "I led a team of ten" or "I am an expert" in a skill you do have would pass.
- It cannot tell whether a letter is good. That is your job.

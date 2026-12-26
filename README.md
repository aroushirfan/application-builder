# Application Builder

Paste a job ad and get an honest answer. **Do I fit this job, and what am I missing?** Then it helps you make a one-page CV and a letter.

![A job ad pasted into the page](docs/1-paste-the-ad.png)

## The problem
Many AI tools make your CV sound better by adding things that are not true. This one can't. It may only use facts that you wrote down yourself, and it refuses to add a skill or a number that you can't prove.

## What it does
1. **Finds deal breakers first**, like "fluent Finnish needed" or a deadline that has passed.
2. **Checks each wish in the ad** and says yes or no, with the reason.
3. **Makes a one-page CV** with your best matching projects at the top.
4. **Starts a letter for you.** It stays "not ready" until you write in your own words why you want the job.
5. **Keeps a list** of where you have applied.

![The answer, with yes or no for each thing the ad asks for](docs/2-honest-answer.png)

It never applies for you, and it sends nothing to the internet unless you turn on the extra AI help.

## Try it
You need [Python](https://www.python.org/downloads/) and Windows. Open PowerShell in this folder and paste these lines one by one.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python app.py
```

Open http://127.0.0.1:5000 and paste the text from `sample/ad.txt`. It starts with a made-up person called Sam.

**To use your own facts,** make a folder called `private`, copy `sample/profile.yaml` into it, and change the text. Git ignores that folder, so it does not get uploaded with the code.

## Is it finished?
It works. These things could be better:
- It looks for words, not meaning, so an unusual sentence can fool it. Always read the ad yourself.
- It is made for ads in English. Finnish ads only work partly.
- It can't tell if a letter is good. That is your job.

More for developers is in [docs/DETAILS.md](docs/DETAILS.md), and the reading behind it is in [docs/research.md](docs/research.md).

Built in December 2026 with Claude Code.

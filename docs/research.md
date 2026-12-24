# Research notes that shaped the design

Read on 24 December 2026. Short on purpose. Each finding says what the tool does about it.
"Checked" means the page itself was opened. "Search summary" means only a search
summary was read, so treat it as weaker.

## 1. How people and systems actually read an application

| Finding | Source | What the tool does |
|---|---|---|
| Recruiters skim a CV for about 7.4 seconds. Simple layouts with clear section headings did well. Clutter, multiple columns and long sentences did badly. | Ladders 2018 study, reported by [HR Dive](https://www.hrdive.com/news/eye-tracking-study-shows-recruiters-look-at-resumes-for-74-seconds/541582/) (checked). Vendor study, small sample. | One page, fixed headings, few bullets. The most relevant project goes first. |
| 23 of 25 recruiters said their system does not auto-reject for format or content. All of them used knockout questions (work permit, licence, location) when a job had them. | [Enhancv interviews](https://enhancv.com/blog/does-ats-reject-resumes/) (checked). Small sample, and Enhancv sells CV tools. | Hard gates are checked first and shown above everything else. There is no "ATS score". |
| Two-column CVs keep their text, but some older extraction methods scramble the reading order. | [Enhancv, 357 tests](https://enhancv.com/blog/two-column-resume-ats-test/) (checked). Vendor again. Search summaries disagree about Workday. | Keeps the green two-column template, and also saves a plain one-column `cv.txt` to paste into forms. |

## 2. What AI did to cover letters

| Finding | Source | What the tool does |
|---|---|---|
| After a cover letter tool launched on a large job platform, the link between a well-matched letter and getting a callback fell by 51%. Employers looked more at work history instead. Time spent editing the AI draft went together with hiring success. | [Cui, Dias and Ye, arXiv 2509.25054](https://arxiv.org/abs/2509.25054) (abstract checked) | Letters lead with real projects. The draft is an editable box, not a finished product. |
| ChatGPT improved the standard parts of letters but not the motivation, which recruiters often care about most. It did not lead to more interviews. | Tilburg University study, reported by [IO+](https://ioplus.nl/en/posts/ai-improves-cover-letters-not-hiring-chances) (checked) | The tool never invents motivation. "Why this company" must be typed by the applicant, and the letter is marked "not ready" until it is. |

## 3. What existing tools do

- [Resume Matcher](https://github.com/srbhr/Resume-Matcher) (README checked) is the best known open
  source one. You keep one master resume, paste an ad, and review the AI's suggested changes. The
  safeguard is that a human reviews it. That is a good flow, so this tool copies the "one master
  profile" idea.
- A few newer projects refuse claims they cannot trace to evidence (search summary). One author wrote
  that the first guard was too strict and flagged normal rewording, and the second was too loose. So
  the checker here looks at **concrete** things only: skills, numbers, links and a list of banned
  phrases. It does not try to judge style or meaning.
- Auto-apply bots send large numbers of applications (search summary). LinkedIn
  [does not permit](https://www.linkedin.com/help/linkedin/answer/a1341387) third-party tools that
  automate activity on its site (checked). **This tool has no submit feature and opens no job sites.**

## 4. Decisions that followed

1. Gates first, then must-haves, then nice-to-haves. Show counts ("5 of 7"), never a fake "87% match".
2. Every sentence in the CV and letter carries an evidence id from one profile file.
3. A checker runs on everything, whether a template, an LLM or a person wrote it.
4. Works with no API key. An LLM may only rephrase, and a rejected rewrite falls back to the original.
5. Nothing is written to the tracker without a preview and a confirmation.

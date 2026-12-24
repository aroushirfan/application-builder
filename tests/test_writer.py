from datetime import date

from builder.ad_parser import parse
from builder.checker import check_blocks
from builder.gates import check
from builder.matcher import assess
from builder.writer import build_cv, build_letter, cv_text, rank_projects


def make(text, profile, title="Junior Developer", company="Acme"):
    ad = parse(text, title=title, company=company)
    gates, _ = check(ad, "Helsinki", profile.person, date(2026, 12, 24))
    return ad, assess(ad, gates, profile)


def test_everything_written_passes_the_checker(good_ad, profile):
    ad, fit = make(good_ad, profile)
    cv = build_cv(ad, fit, profile)
    letter = build_letter(ad, fit, profile, why="Your robots help real people.")
    assert check_blocks(cv.blocks + letter.blocks, profile) == []


def test_the_ad_decides_the_first_project(profile):
    _, java = make("Requirements\n* Java and Spring Boot\n* Jenkins pipelines\n", profile)
    _, iot = make("Requirements\n* MQTT and embedded devices\n* Raspberry Pi\n", profile)
    assert rank_projects(profile, java.wanted)[0]["id"] == "proj.library"
    assert rank_projects(profile, iot.wanted)[0]["id"] == "proj.plant"


def test_device_skills_only_when_asked(good_ad, profile):
    ad, fit = make(good_ad, profile)
    assert "MQTT" not in str(build_cv(ad, fit, profile).skills)
    ad, fit = make("Requirements\n* MQTT and embedded devices\n", profile)
    assert "MQTT" in str(build_cv(ad, fit, profile).skills)


def test_letter_without_a_reason_is_not_ready(good_ad, profile):
    ad, fit = make(good_ad, profile)
    letter = build_letter(ad, fit, profile)
    assert not letter.ready and "[WRITE THIS YOURSELF" in letter.text
    assert build_letter(ad, fit, profile, why="I use your app.").ready


def test_gap_is_admitted(good_ad, profile):
    ad, fit = make(good_ad, profile)
    text = build_letter(ad, fit, profile, why="x").text
    assert "I haven't worked with Kubernetes yet" in text and "Docker" in text


def test_relocation_only_when_ticked(good_ad, profile):
    ad, fit = make(good_ad, profile)
    assert "relocate" not in build_letter(ad, fit, profile).text
    assert "relocate" in build_letter(ad, fit, profile, relocate=True).text


def test_plain_text_cv_has_the_important_parts(good_ad, profile):
    ad, fit = make(good_ad, profile)
    text = cv_text(build_cv(ad, fit, profile), profile)
    for part in ("Sam Example", "SKILLS", "EXPERIENCE", "PROJECTS", "EDUCATION", "GPA 4.10/5.0"):
        assert part in text


def test_your_own_project_choice_wins(good_ad, profile):
    ad, fit = make(good_ad, profile)
    cv = build_cv(ad, fit, profile, first=["proj.plant"])
    assert cv.projects[0]["id"] == "proj.plant"
    assert len({p["id"] for p in cv.projects}) == len(cv.projects)
    assert "Plant Watcher" in build_letter(ad, fit, profile, first=["proj.plant"]).paragraphs[2][1].text

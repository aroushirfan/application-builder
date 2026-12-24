from datetime import date

import pytest

from builder.ad_parser import Requirement, parse
from builder.gates import check
from builder.matcher import assess, match_one


def one(text, profile):
    return match_one(Requirement(text, True), profile)


@pytest.mark.parametrize("text,status", [
    ("Experience with Python and SQL", "met"),
    ("A framework such as Angular, Vue or React", "met"),
    ("Experience with Python and Terraform", "partly"),
    ("Experience with PostgreSQL", "close"),
    ("Experience with SAP", "gap"),
    ("Interest in Rust", "soft"),
    ("Good teamwork", "soft"),
    ("Fluent English", "met"),
    ("Fluent Finnish", "gate"),
    ("3+ years of experience", "gate"),
    ("Bachelor's degree in Computer Science", "met"),
    ("Master's degree in Computer Science", "gap"),
    ("Something nobody has heard of", "check"),
])
def test_status(text, status, profile):
    assert one(text, profile).status == status


def test_evidence_is_named_and_real(profile):
    m = one("Experience with Python", profile)
    assert m.evidence[0] == "exp.shop"
    assert all(i in profile.evidence for i in m.evidence)


def test_missing_skills_are_always_said_out_loud(profile):
    m = one("A framework such as Angular or React", profile)
    assert m.missing == ["Angular"] and "Angular" in m.note


def fit(text, profile, title="Junior Developer"):
    ad = parse(text, title=title)
    gates, _ = check(ad, "Helsinki", profile.person, date(2026, 12, 24))
    return assess(ad, gates, profile)


def test_good_ad(good_ad, profile):
    r = fit(good_ad, profile)
    assert r.verdict == "Good fit"
    assert r.counts["met"] == 5 and r.counts["judged"] == 6
    assert "Kubernetes" in r.missing


def test_a_hard_gate_beats_a_perfect_skill_match(good_ad, profile):
    r = fit(good_ad.replace("* Kubernetes in production", "* Fluent Finnish"), profile)
    assert r.verdict == "Probably skip" and "Finnish" in r.why


def test_wrong_field_is_a_stretch(profile):
    r = fit("Requirements\n* SAP experience\n* C++ skills\n* Terraform skills\n* Python skills\n", profile)
    assert r.verdict == "Stretch"


def test_vague_ad_is_not_judged(profile):
    assert fit("Join us, we are fun.", profile).verdict == "Not enough to judge"

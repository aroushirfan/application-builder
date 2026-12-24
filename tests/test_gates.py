from datetime import date

import pytest

from builder.ad_parser import parse
from builder.gates import check, find_deadline

TODAY = date(2026, 12, 24)


def levels(text, person, title="Developer", head="Helsinki"):
    ad = parse(text, title=title)
    gates, _ = check(ad, head, person, TODAY)
    return {g.name: g.level for g in gates}


@pytest.mark.parametrize("text,expected", [
    ("You have fluent Finnish and English skills.", "block"),
    ("Professional fluency in English and Finnish", "block"),
    ("Written and spoken proficiency in Finnish and English. (Other languages are considered a plus).", "block"),
    ("Finnish language skills are considered an advantage.", "ok"),
    ("Working language is English, Finnish is not required.", "ok"),
    ("Fluent in Finnish or English.", "ok"),
    ("Sujuvaa suomen kielen taitoa.", "block"),
    ("We are a leading Finnish company.", None),
])
def test_finnish(text, expected, person):
    assert levels(text, person).get("Finnish language") == expected


def test_ad_written_in_finnish_is_a_warning(person):
    text = "Etsimme kehittäjää, joka on innostunut ja oppii uutta. Meillä voit kasvaa, ja sinulla on tukea."
    assert levels(text, person)["Finnish language"] == "warn"


@pytest.mark.parametrize("text,expected", [
    ("At least 5+ years of experience in backend development.", "block"),
    ("Several years of hands-on software experience", "block"),
    ("Vähintään neljän vuoden kokemusta kehityksestä.", "block"),
    ("1-4 years of software development experience.", "warn"),
    ("0-2 years of experience", "ok"),
    ("Up to 3 years of experience is fine", None),
    ("We have over 20 years of experience in elevators.", None),
    ("Trainee, 0-2 years of experience\nMid level, 3+ years of experience", "ok"),
])
def test_years(text, expected, person):
    assert levels(text, person).get("Years of experience") == expected


@pytest.mark.parametrize("text,expected", [
    ("You must be a student with a valid study right.", "block"),
    ("Part-time work that can be combined with your studies.", "warn"),
    ("Open for students and recent graduates.", None),
    ("You have completed or nearly completed your degree.", None),
])
def test_students_only(text, expected, person):
    assert levels(text, person).get("Students only") == expected


def test_clearance_citizenship_and_permit(person):
    got = levels("A security clearance will be performed. You must be a Finnish citizen. "
                 "We cannot provide visa sponsorship.", person)
    assert got["Security clearance"] == "warn"
    assert got["Citizenship"] == "block"
    assert got["Work permit"] == "warn"


def test_equal_opportunity_text_is_not_a_citizenship_rule(person):
    assert "Citizenship" not in levels("We hire regardless of age or EU citizenship status.", person)


def test_seniority_and_location(person):
    got = levels("We build robots.", person, title="Senior Developer", head="Tampere, Finland")
    assert got["Seniority"] == "block" and got["Location"] == "warn"
    assert "Location" not in levels("Offices in Helsinki and Tampere.", person, head="")


def test_deadlines():
    assert find_deadline("Apply by January 18th.", TODAY) == date(2027, 1, 18)
    assert find_deadline("Apply by 5 November.", TODAY) == date(2026, 11, 5)
    assert find_deadline("Hae viimeistään 17.1.2027.", TODAY) == date(2027, 1, 17)
    assert find_deadline("We were founded on 3 May 1990.", TODAY) is None


def test_passed_deadline_blocks(person):
    assert levels("Apply by 5 November.", person)["Deadline"] == "block"

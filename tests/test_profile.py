import copy

import pytest

from builder.profile import Profile, ProfileError


def test_owned_skills_come_only_from_evidence(profile):
    assert "Python" in profile.owned
    assert "PostgreSQL" not in profile.owned


def test_work_beats_project_beats_course(profile):
    assert profile.owned["Python"][0] == "exp.shop"
    assert profile.evidence[profile.owned["Machine learning"][0]].kind == "course"


def test_skill_line_without_evidence_is_refused(profile):
    data = copy.deepcopy(profile.data)
    data["skill_lines"].append({"id": "line.fake", "group": "AI", "text": "Rust", "skills": ["Rust"]})
    with pytest.raises(ProfileError, match="Rust"):
        Profile(data)


def test_unknown_skill_name_is_refused(profile):
    data = copy.deepcopy(profile.data)
    data["projects"][0]["skills"].append("Pyhton")
    with pytest.raises(ProfileError, match="Pyhton"):
        Profile(data)


def test_same_id_twice_is_refused(profile):
    data = copy.deepcopy(profile.data)
    data["projects"][1]["id"] = data["projects"][0]["id"]
    with pytest.raises(ProfileError, match="twice"):
        Profile(data)

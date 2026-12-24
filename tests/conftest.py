import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from builder.profile import load  # noqa: E402


@pytest.fixture(scope="session")
def profile():
    return load(ROOT / "sample" / "profile.yaml")


@pytest.fixture(scope="session")
def person(profile):
    return profile.person


GOOD_AD = """Junior Software Developer
Acme Robotics is looking for a Junior Software Developer to join our team in Helsinki.

What you will do
* Build tools for our customers

What we expect
* Bachelor's degree in Computer Science or a related field
* Experience with Python and REST APIs
* Good skills in SQL
* Experience with a web framework such as Angular or React
* Kubernetes in production
* Good communication skills in English

Nice to have
* Experience with Docker

What we offer
* Lunch benefit and a nice office
"""


@pytest.fixture
def good_ad():
    return GOOD_AD

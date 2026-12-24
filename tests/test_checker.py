import pytest

from builder.checker import Block, check_block, check_free_text


def problems(text, profile, kind="claim", ids=("proj.trails",)):
    return [p.message for p in check_block(Block(kind, text, list(ids)), profile)]


def test_true_sentence_passes(profile):
    assert problems("I built a Flask app with 40 tests.", profile) == []


@pytest.mark.parametrize("text,word", [
    ("I built it with Django.", "Django"),
    ("I built it in Java.", "Java"),                 # true elsewhere, but not in this project
    ("I wrote 400 tests.", "400"),
    ("It was a paid internship.", "internship"),
    ("I am a code ninja.", "word"),
    ("I built it — alone.", "dash"),
    ("I built it – alone.", "dash"),
    ("My favourite: hiking.", "colon"),
    ("My GPA was 4.9.", "4.10"),
])
def test_bad_sentences_are_refused(text, word, profile):
    assert any(word in m for m in problems(text, profile)), problems(text, profile)


def test_evidence_id_must_exist(profile):
    assert problems("I like trails.", profile, ids=["proj.invented"])
    assert problems("I like trails.", profile, ids=[])


def test_links_and_times_are_not_colons(profile):
    assert problems("See https://github.com/example at 10:30.", profile, kind="plain") == []


def test_gap_must_admit_the_gap(profile):
    assert problems("I haven't used Terraform yet, but I know Docker.", profile, "gap", []) == []
    assert problems("I work with Terraform.", profile, "gap", [])


def test_free_text_company_facts_are_fine_but_own_claims_need_proof(profile):
    assert check_free_text("You build great tools in Rust and Go, and I like that.", profile) == []
    assert check_free_text("I have built services in Rust.", profile)
    assert check_free_text("I haven't used Rust yet, but I know Python.", profile) == []
    assert check_free_text("I know Python, but I have used Rust every day.", profile)


def test_free_text_placeholder_and_numbers(profile):
    assert check_free_text("[WRITE THIS YOURSELF]", profile)
    assert check_free_text("I wrote 9000 tests.", profile)


@pytest.mark.parametrize("text,ok", [
    ("I speak fluent Finnish.", False), ("My Finnish is not fluent yet, I am at A2.", True),
    ("Fluent in English, and I am learning Finnish.", True), ("You need fluent Finnish speakers.", True),
    ("I have five years of experience in software.", False), ("I have learned a lot in four years at school.", True),
])
def test_language_and_years_are_not_stretched(text, ok, profile):
    assert (check_free_text(text, profile) == []) is ok


def test_known_weak_spot(profile):
    """No skill and no odd number, so this passes. A person has to read the letter."""
    assert check_free_text("I led a team of ten people.", profile) == []

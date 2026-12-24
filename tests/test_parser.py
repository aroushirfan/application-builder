from builder.ad_parser import parse


def texts(ad, must):
    return [r.text for r in ad.requirements if r.must is must]


def test_sections_become_musts_and_nices(good_ad):
    ad = parse(good_ad)
    assert ad.title == "Junior Software Developer"
    assert len(texts(ad, True)) == 6
    assert texts(ad, False) == ["Experience with Docker"]
    assert not any("Lunch" in r.text or "Build tools" in r.text for r in ad.requirements)


def test_typed_title_and_company_win(good_ad):
    ad = parse(good_ad, title="Developer", company="Acme")
    assert (ad.title, ad.company) == ("Developer", "Acme")


def test_optional_words_only_change_their_own_line():
    ad = parse("What we expect\n* Fluent Finnish and English. Swedish is a plus.\n* Rust is considered a plus\n")
    assert [r.must for r in ad.requirements] == [True, False]


def test_company_text_after_a_list_is_not_a_requirement():
    ad = parse("Requirements\n* Python skills\n* SQL skills\nWe were founded in 1990 and build elevators.\n")
    assert len(ad.requirements) == 2


def test_sub_heading_right_after_heading():
    ad = parse("What we expect from you\n\nExperience of\n\n* Python\n* Terraform and cloud\n")
    assert any("Terraform" in r.text for r in ad.requirements)


def test_finnish_headings():
    ad = parse("Etsimme kehittäjää, joka on hyvä ja sinulla on intoa.\n\nTehtävässä tarvitset:\n\n"
               "* Kokemusta Pythonista\n\nEduksi katsomme:\n\n* Kokemusta Dockerista\n")
    assert ad.language == "fi"
    assert texts(ad, False) == ["Kokemusta Dockerista"]


def test_no_clear_requirements_is_flagged():
    ad = parse("Join us! We are a fun company. You have experience with Python.")
    assert ad.guessed

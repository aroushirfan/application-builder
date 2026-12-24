from builder.skills import book


def test_finds_skills_and_their_other_names():
    found = book().find("We use Postgres, k8s, TypeScript and Node.")
    assert {"PostgreSQL", "Kubernetes", "TypeScript"} <= set(found)


def test_java_is_not_javascript():
    assert "Java" not in book().find("Good JavaScript skills")


def test_go_only_as_a_language():
    assert "Go" in book().find("Languages such as Go, Python or Rust")
    assert "Go" not in book().find("Go to our website and go for it")


def test_finnish_endings():
    found = book().find("Teet sovelluksia TypeScriptillä, Reactilla ja Dockerin avulla")
    assert {"TypeScript", "React", "Docker"} <= set(found)


def test_implied_skills_go_one_way():
    assert "Python" in book().expand({"Flask"})
    assert "Flask" not in book().expand({"Python"})


def test_near_is_never_the_same_as_having():
    b = book()
    for skill, close in b.near.items():
        for c in close:
            assert skill not in b.expand({c}), f"{c} must not count as {skill}"

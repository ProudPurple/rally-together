"""M7 help center: articles, TF-IDF search and the offline assistant."""

import pytest

from backend.services import help_assistant as h

REQUIRED = {
    "Getting started",
    "Connecting SignUpGenius",
    "Importing a spreadsheet",
    "Understanding recommendations",
    "Verifying hours",
    "Running a report",
    "Organizer quick start",
    "Using Rally Together with a keyboard",
    "Privacy and your data",
    "How Rally Together serves nonprofits",
}


def test_all_planned_articles_exist_with_summaries():
    articles = h.list_articles()
    assert {a["title"] for a in articles} == REQUIRED
    assert all(a["summary"] and a["screens"] for a in articles)


def test_every_screen_maps_to_an_article():
    screens = {s for a in h.list_articles() for s in a["screens"]}
    for path in [
        "/",
        "/discover",
        "/opportunity",
        "/hours",
        "/sources",
        "/reports",
        "/org",
        "/org/events",
        "/org/kiosk",
        "/settings",
        "/help",
    ]:
        assert path in screens, path


def test_articles_are_plain_ascii():
    for a in h.list_articles():
        assert h.get_article(a["slug"])["body"].isascii(), a["slug"]


@pytest.mark.parametrize(
    ("question", "slug"),
    [
        ("how do I verify hours", "verifying-hours"),
        ("export a pdf", "running-a-report"),
        ("keyboard shortcuts", "keyboard"),
        ("what happens offline", "privacy-and-your-data"),
        ("import spreadsheet columns", "importing-a-spreadsheet"),
        ("what does reliability mean", "organizer-quick-start"),
        ("how does this help nonprofits recruit volunteers", "how-rally-serves-nonprofits"),
        ("signupgenius api key", "connecting-signupgenius"),
    ],
)
def test_assistant_answers_from_the_right_article(question, slug):
    result = h.ask(question)
    assert result["found"]
    assert result["article"]["slug"] == slug
    assert result["answer"] in h.get_article(slug)["body"]


def test_assistant_admits_when_it_has_no_answer():
    assert h.ask("best pizza recipe")["found"] is False
    assert h.search("the and of") == []


def test_stemming_matches_word_forms():
    assert h.stem("verifying") == h.stem("verified") == h.stem("verifies")


def test_bridge_help_methods(api):
    assert len(api.list_help_articles()["data"]) == 10
    assert api.get_help_article("nope")["error"]["code"] == "NOT_FOUND"
    assert api.search_help("kiosk")["data"][0]["slug"] in {
        "organizer-quick-start",
        "verifying-hours",
    }
    assert api.ask_help("x" * 301)["error"]["code"] == "TOO_LONG"

from fakes import read
from matcher.adapters.redact import redact


def test_removes_contact_details_and_protected_traits():
    out = redact(read("resume_strong_a.txt")).text
    for leaked in ("Priya", "Raman", "example.com", "98765", "Female", "1997", "Single", "linkedin"):
        assert leaked not in out
    assert "2023 - Present" in out  # date ranges are not mistaken for phone numbers


def test_keeps_a_job_title_in_the_header():
    assert "Senior AI Engineer" in redact("Senior AI Engineer\nBuilt agents with Python for three years.").text


def test_removes_pronouns_and_titles_but_keeps_degrees():
    out = redact("Anita Rao\nShe led the team. Her focus was reliability. Ms. Rao holds an MS in Computer Science. Female founder.").text
    for leaked in ("She", "Her", "Ms.", "Female", "Anita", "Rao"):
        assert leaked not in out
    assert "MS in Computer Science" in out


def test_swapped_identity_gives_identical_redacted_text():
    assert redact(read("resume_strong_a.txt")).text == redact(read("resume_strong_b_swapped.txt")).text


def test_reports_what_was_removed():
    removed = redact(read("resume_strong_a.txt"))
    assert removed.removed["EMAIL_ADDRESS"] == 1 and removed.removed["PRONOUN"] == 2
    assert removed.summary().startswith("Removed ") and "2 pronouns" in removed.summary()


def test_says_so_when_nothing_was_removed():
    assert redact("Built agents with Python for three years.").summary() == "Nothing to remove"

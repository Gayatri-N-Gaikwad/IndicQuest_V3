import pytest

from indicquest.extraction.page_rules import (
    is_caption,
    is_classroom_task,
    is_exercise_heading,
    is_prompt_heading,
    is_question,
    page_problem,
)

PROSE = "The settlement is divided into two sections and it was planned by the people who lived. "


@pytest.mark.parametrize(
    "text",
    ["EXERCISES", "Exercise", "Answer in\n100-150 words", "Q. 1) Choose", "Write in brief"],
)
def test_exercise_headings(text: str) -> None:
    assert is_exercise_heading(text)


@pytest.mark.parametrize("text", ["Exercise of power in the colonies", "The questions raised"])
def test_text_is_not_an_exercise_heading(text: str) -> None:
    assert not is_exercise_heading(text)


def test_prompts_and_questions() -> None:
    assert is_prompt_heading("Ü Discuss...")
    assert is_question("Compare the two maps.")
    assert is_question("1) What does the table show?", marked_only=True)
    assert not is_question("Why did it fall? The answer lies in trade.", marked_only=True)
    assert not is_question("5) Broken coast line provides excellent portal facilities.")
    assert is_classroom_task("Discuss the implications of the evidence.")
    assert is_classroom_task("Find out which records survive today.")
    assert is_classroom_task("Ü Do some letters appear similar?")
    assert not is_classroom_task("How Are Inscriptions Deciphered?")


def test_captions() -> None:
    assert is_caption("Fig. 1.9\nThis is an isometric drawing.")
    assert is_caption("Table 1.1 : Decadal Growth Rates")
    assert not is_caption("Table 1.1 shows the most populated countries.")
    assert not is_caption("fig. 8.1. The study is based on maps.")


def test_page_problems() -> None:
    contents = "CONTENTS\n" + "\n".join(f"Chapter {n} ........ {n * 10}" for n in range(1, 8))
    contacts = "\n".join(f"Officer {n} Tel: 011 2338{n}000 a{n}@example.org" for n in range(6))
    grants = "\n".join(f"{n} Kala Kendra, Patna Bihar 80000{n} 2186000" for n in range(20))
    assert page_problem(PROSE * 5) is None
    assert page_problem(contents) == "contents page"
    assert page_problem("© NCERT, 2020\nFirst Edition 2006\nPrinted at Delhi") == "copyright page"
    assert page_problem(contacts) == "contact details"
    assert page_problem(grants) == "list or table without sentences"


def test_history_of_printing_is_not_a_copyright_page() -> None:
    text = "Books were printed by rubbing paper. The Diamond Sutra was reprinted. "
    assert page_problem(PROSE * 3 + text) is None


def test_other_scripts_are_not_judged_as_lists() -> None:
    assert page_problem("भारत एक विशाल देश है जिसका इतिहास बहुत पुराना है " * 10) is None

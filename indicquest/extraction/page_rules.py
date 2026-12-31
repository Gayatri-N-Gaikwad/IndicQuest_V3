"""Text patterns that tell teaching content from exercises, lists and contact details.

The patterns describe how textbooks and reports are written in general, not one book.
Add a common heading here only if it appears in more than one publisher's books.
"""

from __future__ import annotations

import re

# Share of very common English words. Running text has about 25-45%; lists of names,
# addresses or amounts have less than 10%.
LIST_COMMON_WORD_SHARE = 0.10
MIN_WORDS_TO_JUDGE = 40
MAX_CAPTION_WORDS = 60
MAX_TABLE_TITLE_WORDS = 25
MAX_TASK_WORDS = 40
MIN_CONTACTS = 4
WORDS_PER_CONTACT = 60

_COMMON_WORDS = frozenset(
    "the of and to in a is was were are that it for as with by on from this be at or which "
    "have has had an not but their its his her they he she we you can these those also into "
    "been than more such between after when who during would will there other all one two "
    "some most many about through over under so if while both each".split()
)
# "Ü" is how an arrow symbol comes out when the PDF does not name its symbol font.
_SYMBOL = r"[^\w\s\"'“‘(\[₹$]|Ü(?=\s)"
_BOX_HEADING = re.compile(
    r"(?:source|box)\s+(?:[A-Z]|\d{1,2}(?:\.\d{1,2})?)(?:\s+.{1,80})?|new words|glossary",
    re.IGNORECASE,
)
_PROMPT_HEADING = re.compile(
    r"activit(?:y|ies)|discuss|project|think about it|try this|give it a try|find out|"
    r"can you (?:tell|do it)|use your brain power|let[’']?s recall|do this",
    re.IGNORECASE,
)
_EXERCISE_HEADING = re.compile(
    r"exercises?|(?:review |practice |model )?questions|write in brief|"
    r"answer in(?: about)? [\d–-]+ words|"
    r"answer the following(?: questions?)?(?: in(?: about)? [\d–-]+ words)?|"
    r"write (?:a )?(?:short )?(?:essay|notes?)\b.{0,60}|map work|project \((?:any|choose) one\)|"
    r"check your progress(?: exercises?)?(?: ?[-–]? ?\d+)?|"
    r"(?:\d+(?:\.\d+)* )?(?:suggested readings?.{0,20}|answers? to check your progress.{0,12})|"
    r"(?:if you would like to know more|for more information).{0,40}",
    re.IGNORECASE,
)
_NUMBERED_QUESTION = re.compile(r"Q\.\s*\d{1,2}\s*[.):]")
_LIST_NUMBER = re.compile(r"(?:Q\.?\s*)?(?:\(?(?:\d{1,2}|[ivx]{1,4}|[a-h])\)|\d{1,2}\s*\.)\s")
_INSTRUCTION = re.compile(
    r"(?:Answer|Choose|Collect|Compare|Complete|Describe|Discuss|Draw|Examine|Explain|Fill|"
    r"Find|Give|Identify|Imagine|List|Look|Make|Match|Name|Observe|Prepare|Read|Show|Study|"
    r"Suggest|Summarise|Summarize|Tell|Visit|Why|What|Which|How|Write)\b"
)
_DIRECTIVE = re.compile(
    r"(?:Answer|Choose|Collect|Compare|Complete|Describe|Discuss|Draw|Examine|Explain|Fill|"
    r"Find|Give|Identify|Imagine|List|Look|Make|Match|Name|Observe|Prepare|Read|Show|Study|"
    r"Suggest|Summarise|Summarize|Take|Tell|Visit|Write)\b",
    re.IGNORECASE,
)
# Case-sensitive on purpose: "fig. 8.1. The study is..." is body text.
_CAPTION = re.compile(r"(?:P\.\s*)?(?:Fig(?:ure)?\s*\.?\s*\d+|(?:Plate|Map)\s+\d+)\b|Sketch map")
_TABLE_TITLE = re.compile(r"Table\s*[\d.]+\s*(?:[:–-]|(?=[A-Z]))")
_CONTACT = re.compile(
    r"[\w.]+(?:@|\[at\])[\w.\[\]]+|\b(?:Tel|Phone|Fax)\b|\b0\d{2,4}[- ]?\d{6,8}\b"
)
_CONTENTS_LINE = re.compile(r"(?:\.{4,}|…{2,}|\s)\s*(?:\d{1,3}|[ivxlc]{1,7})\s*$")
_COPYRIGHT = re.compile(
    r"all rights reserved|\bISBN\b|©|no part of this publication", re.IGNORECASE
)
_IMPRINT = re.compile(r"first (?:edition|published)|printed (?:at|by|on)|reprinted|price", re.I)


def is_box_heading(text: str) -> bool:
    """Report whether the text is only a heading such as "Source 2" or "New words"."""
    return bool(_BOX_HEADING.fullmatch(_plain(text)))


def is_prompt_heading(text: str) -> bool:
    """Report whether the text is only a heading above classroom questions."""
    return bool(_PROMPT_HEADING.fullmatch(_plain(text)))


def is_exercise_heading(text: str) -> bool:
    """Report whether a block opens the questions at the end of a chapter."""
    plain = _plain(text)
    return bool(_EXERCISE_HEADING.fullmatch(plain) or _NUMBERED_QUESTION.match(plain))


def is_question(text: str, marked_only: bool = False) -> bool:
    """Report whether a block asks the reader to answer or do something.

    Args:
        text: Block text.
        marked_only: Count only questions with a list number or behind the arrow symbol
            used for them. Use this for running text, where an author may also ask one.
    """
    stripped = " ".join(text.split())
    plain = _plain(stripped)
    has_questions = is_only_questions(stripped)
    marked = stripped.startswith(("Ü", "➢", "→"))
    if marked or (has_questions and _LIST_NUMBER.match(plain)):
        return True
    if marked_only:
        return False
    return is_classroom_task(stripped)


def is_classroom_task(text: str) -> bool:
    """Recognize an actual task line without treating a question-form heading as one."""
    stripped = " ".join(text.split())
    plain = _plain(stripped)
    marked = stripped.startswith(("Ü", "➢", "→"))
    numbered = bool(_LIST_NUMBER.match(plain + " "))
    if marked:
        return True
    if is_only_questions(stripped) and (marked or numbered):
        return True
    # Keep the closing punctuation, which _plain removes, to recognize the questions below.
    task = stripped[stripped.find(plain) :]
    if number := _LIST_NUMBER.match(task):
        task = task[number.end() :]
    if not _DIRECTIVE.match(task) or len(task.split()) > MAX_TASK_WORDS:
        return False
    if numbered:
        return True
    # "Find Girnar on Map 2. The lake was built by ..." is mostly information, not a task.
    statements = [
        sentence
        for sentence in re.split(r"(?<=[.!?])\s+(?=[^\W\d_])", task)
        if not _DIRECTIVE.match(sentence) and not sentence.rstrip().endswith("?")
    ]
    return sum(len(sentence.split()) for sentence in statements) <= len(task.split()) / 2


def is_exercise_item(text: str) -> bool:
    """Report whether a block could be part of an exercise: a numbered item or a question."""
    return is_question(text) or bool(_LIST_NUMBER.match(_plain(text) + " "))


def is_only_questions(text: str) -> bool:
    """Return true only when every complete sentence in the block is a question."""
    sentences = re.split(r"(?<=[!?])\s+|(?<!\d)\.\s+", text.strip())
    sentences = [sentence.strip() for sentence in sentences if sentence.strip()]
    return bool(sentences) and all(re.search(r"\?[\"'’”)\]]*$", sentence) for sentence in sentences)


def is_table_title(text: str) -> bool:
    """Report whether a block is the title of a table, such as "Table 1.1 : Growth"."""
    text = " ".join(text.split())
    return bool(_TABLE_TITLE.match(text)) and len(text.split()) <= MAX_TABLE_TITLE_WORDS


def is_caption(text: str) -> bool:
    """Report whether a block is the caption of a figure or map, or a table title."""
    text = " ".join(text.split())
    words = len(text.split())
    return bool(_CAPTION.match(text) and words <= MAX_CAPTION_WORDS) or is_table_title(text)


def is_figure_label(text: str) -> bool:
    """Report whether a line holds only a figure number, such as "Fig. 4.3"."""
    return bool(re.fullmatch(r"Fig(?:ure)?\s*\.?\s*\d+(?:\.\d+)?[a-z]?\s*[.:]?", text.strip()))


def is_number_table(text: str) -> bool:
    """Report whether a block is mostly numbers, with no sentence around them."""
    words = re.findall(r"[^\W\d_]+|\d[\d.,]*", text)
    numbers = sum(word[0].isdigit() for word in words)
    return len(words) >= 8 and numbers >= len(words) / 3 and common_word_share(text) < 0.12


def is_broken_formula_line(text: str) -> bool:
    """Detect a short damaged equation line without treating prose dashes as math."""
    plain = " ".join(text.split())
    tokens = plain.split()
    if len(tokens) > 16:
        return False
    damaged_operator = bool(
        re.search(r"=\s*(?:[×÷*/]|[�\ufffd])|(?:[×÷*/])\s*=", plain)
        or re.search(r"=\s*[�\ufffd]\s*\d", plain)
    )
    formula_tokens = all(
        re.fullmatch(r"(?:[A-Za-z]{1,2}|[=×÷*/+\-−–]|[�\ufffd]\w*|[–−-][A-Za-z])", token)
        for token in tokens
    )
    damaged_fragment = formula_tokens and any(
        re.search(r"(?:[–−-]|[�\ufffd])[A-Za-z]", token) for token in tokens
    )
    return damaged_operator or damaged_fragment


def common_word_share(text: str) -> float:
    """Return the share of words such as "the" and "of", which only sentences need."""
    words = re.findall(r"[^\W\d_]+|\d+", text)
    return sum(word.lower() in _COMMON_WORDS for word in words) / len(words) if words else 0.0


def has_contacts(text: str) -> bool:
    """Report whether the text is dense with phone numbers and e-mail addresses."""
    contacts = len(_CONTACT.findall(text))
    return contacts >= MIN_CONTACTS and contacts * WORDS_PER_CONTACT >= len(text.split())


def page_problem(text: str) -> str | None:
    """Return why a whole page is not teaching content, or None to keep it.

    Args:
        text: Page text without running headers.
    """
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    entries = sum(bool(_CONTENTS_LINE.search(line)) for line in lines)
    has_title = any(_plain(line).casefold() in {"contents", "index"} for line in lines[:6])
    if entries >= 5 and entries >= len(lines) * (0.2 if has_title else 0.6):
        return "contents page"
    if _COPYRIGHT.search(text) and _IMPRINT.search(text):
        return "copyright page"
    if has_contacts(text):
        return "contact details"
    if _is_list(text):
        return "list or table without sentences"
    return None


def _is_list(text: str) -> bool:
    letters = [char for char in text if char.isalpha()]
    if len(text.split()) < MIN_WORDS_TO_JUDGE or not letters:
        return False
    # The common words are English, so do not judge text in another script.
    is_latin = sum(char.isascii() for char in letters) > len(letters) / 2
    return is_latin and common_word_share(text) < LIST_COMMON_WORD_SHARE


def _plain(text: str) -> str:
    """Return the text on one line, without leading symbols and closing punctuation."""
    text = " ".join(text.split())
    return re.sub(rf"^(?:(?:{_SYMBOL})\s*)+", "", text).rstrip(" .:!?…")

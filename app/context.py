"""Deterministic routing and memory selection, independently inspectable by users."""
import re
from .domain import TOPICS


STOP = set("a an and are as at be by can could do for from had has have how i in is it me my of on or our please should so that the their this to was we were what when where which who why will with would you your like".split())


def tokens(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in STOP}


def select_facts(text, facts, enabled=True, limit=6):
    """Only relevant explicit facts enter the prompt; IDs form the recorded receipt."""
    if not enabled:
        return []
    query = tokens(text)
    ranked = [(len(query & tokens(row["fact"])), row) for row in facts]
    ranked.sort(key=lambda pair: -pair[0])
    return [row for score, row in ranked if score > 0][:limit]


def policy_question(text):
    s = text.lower()
    if len(s) > 900 or re.search(r"\b(?:how (?:do|does|should)|what is|explain|write|draft|design|example|generally|in general|other companies|at \w+|for \w+ company)\b", s):
        return False
    topics = [t for t, pattern in TOPICS.items() if re.search(r"\b(?:" + pattern + r")\b", s)]
    return bool(len(topics) == 1 and re.search(r"\b(?:who|approv\w*|authoriz\w*|signs? off|responsible)\b", s))

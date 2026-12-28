# Copyright (c) 2026, ONE-F-M and Contributors
# See license.txt
"""Score every quiz question once, however many times the portal sent it.

The portal keeps the learner's answers in localStorage and appends one entry
each time a `check_answer` call returns. On a quiz with "Show Answers" the
Check button stays live until that call comes back, so a double tap on a slow
connection stores the same question twice. Upstream `quiz_summary` adds up
every entry it is given, which produced "117% correct, 7 out of 6" (WI-006607).

The portal is fixed too, but a learner can still be on a cached build, so the
server is the place that has to guarantee one answer per question.
"""

import json

import frappe
from lms.lms.doctype.lms_quiz.lms_quiz import quiz_summary as upstream_quiz_summary


@frappe.whitelist()
def quiz_summary(quiz: str, results: str | list | None = None):
	if results:
		if isinstance(results, str):
			results = json.loads(results)
		results = json.dumps(drop_repeated_answers(results))

	return upstream_quiz_summary(quiz, results)


def drop_repeated_answers(results: list) -> list:
	"""Keep the learner's last answer to each question, in the order first asked.

	The last entry wins because it is the most recent `check_answer` result.
	A dict keeps its keys in first-insertion order, and reassigning a key does
	not move it, so the paper reads in the order the learner saw it.
	"""
	latest = {}
	for row in results:
		latest[row.get("question_name")] = row

	return list(latest.values())

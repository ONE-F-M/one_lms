"""Remove the answer that was counted twice on one quiz submission (WI-006607).

HD-1998263: a double tap on Check stored one answer twice, and
`quiz_summary` scored both copies. Submission `l65ih1phq4` (Processa Module 2
Quiz: Process Scope) holds 7 result rows for a 6 question quiz, with
QTS-2026-05533 at idx 2 and 3, so it reads 7 out of 6, 116%. The learner
answered all six correctly: the real result is 6 out of 6, 100%. Pass or fail
does not change, and no lesson progress or certificate depends on the score.

Only this submission is touched. 77 older submissions also repeat a question,
but most of them come from a double tap on Next in the old portal that skipped
the next question, so the learner never saw it and there is no true score to
restore. Training owns any review of those; see the WI-006607 notes.

The rows are removed directly and the totals written with `db.set_value`, so
the submission's controller does not run: no "you have got a score of" alert to
the learner, and the quiz gate is not re-evaluated for a past attempt.

Idempotent: a second run finds no repeated question and does nothing.
"""

import frappe
from frappe import _
from frappe.utils import cint

from one_lms.overrides.lms_quiz import drop_repeated_answers

SUBMISSIONS = ["l65ih1phq4"]


def execute():
	for submission in SUBMISSIONS:
		remove_duplicate_answers(submission)


def remove_duplicate_answers(submission: str, apply: bool = True) -> dict | None:
	"""Keep the last answer to each question and rescore the submission.

	`apply=False` is a dry run: it returns the plan and writes nothing.
	"""
	if not frappe.db.exists("LMS Quiz Submission", submission):
		return None

	rows = frappe.get_all(
		"LMS Quiz Result",
		filters={"parent": submission, "parenttype": "LMS Quiz Submission"},
		fields=["name", "question_name", "marks", "idx"],
		order_by="idx asc",
	)
	kept = drop_repeated_answers(rows)
	kept_names = {row.name for row in kept}
	removed = [row.name for row in rows if row.name not in kept_names]
	if not removed:
		return None

	score_out_of = cint(frappe.db.get_value("LMS Quiz Submission", submission, "score_out_of"))
	score = sum(cint(row.marks) for row in kept)
	percentage = cint(score / score_out_of * 100) if score_out_of else 0

	plan = {
		"submission": submission,
		"removed_rows": removed,
		"score": score,
		"score_out_of": score_out_of,
		"percentage": percentage,
	}
	if not apply:
		return plan

	result = frappe.qb.DocType("LMS Quiz Result")
	frappe.qb.from_(result).delete().where(result.name.isin(removed)).run()
	for idx, row in enumerate(kept, start=1):
		if row.idx != idx:
			frappe.db.set_value("LMS Quiz Result", row.name, "idx", idx, update_modified=False)

	frappe.db.set_value(
		"LMS Quiz Submission", submission, {"score": score, "percentage": percentage}
	)
	frappe.get_doc("LMS Quiz Submission", submission).add_comment(
		"Info",
		_("Removed {0} repeated answer(s); score corrected to {1} out of {2} (WI-006607).").format(
			len(removed), score, score_out_of
		),
	)
	return plan

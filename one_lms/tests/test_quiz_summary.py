# Copyright (c) 2026, ONE-F-M and Contributors
# See license.txt

import json

import frappe
from frappe.tests.utils import FrappeTestCase

from one_lms.overrides.lms_quiz import drop_repeated_answers, quiz_summary
from one_lms.patches.v15_0.remove_duplicate_quiz_answer import remove_duplicate_answers


class QuizFixture(FrappeTestCase):
	"""A learner and a two question quiz, one mark each, Show Answers on."""

	def setUp(self):
		suffix = frappe.generate_hash(length=6)
		self.member = f"_test_quiz_summary_{suffix}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": self.member,
				"first_name": "Quiz Summary Test",
				"send_welcome_email": 0,
				"roles": [{"role": "LMS Student"}],
			}
		).insert(ignore_permissions=True)

		self.questions = [self._create_question(f"_Test Q{i} {suffix}") for i in (1, 2)]
		quiz = frappe.get_doc(
			{
				"doctype": "LMS Quiz",
				"title": f"_Test Quiz Summary {suffix}",
				"passing_percentage": 80,
				"show_answers": 1,
				"max_attempts": 0,
				"questions": [{"question": q, "marks": 1} for q in self.questions],
			}
		)
		quiz.insert(ignore_permissions=True)
		self.quiz = quiz.name

		# See test_quiz_gate: primes the one_fm get_user_permissions patch.
		frappe.cache().hset("user_permissions", self.member, {})
		frappe.set_user(self.member)

	def tearDown(self):
		frappe.set_user("Administrator")

	def _create_question(self, title):
		question = frappe.get_doc(
			{
				"doctype": "LMS Question",
				"question": title,
				"type": "Choices",
				"option_1": "A",
				"is_correct_1": 1,
				"option_2": "B",
			}
		)
		question.insert(ignore_permissions=True)
		return question.name

	def _answer(self, question, correct=True, answer="A"):
		return {"question_name": question, "answer": answer, "is_correct": [1 if correct else 0]}

	def _submission(self, summary):
		return frappe.get_doc("LMS Quiz Submission", summary["submission"])


class TestQuizSummary(QuizFixture):
	"""A question the portal sent twice is scored once (WI-006607).

	Production case: a 6 question quiz came back as "7 out of 6, 117%" because
	a double tap on Check stored one answer twice.
	"""

	def test_a_question_sent_twice_is_scored_once(self):
		q1, q2 = self.questions
		results = [self._answer(q1), self._answer(q1), self._answer(q2)]

		summary = quiz_summary(self.quiz, json.dumps(results))

		self.assertEqual(summary["score"], 2)
		self.assertEqual(summary["score_out_of"], 2)
		self.assertEqual(summary["percentage"], 100)

		submission = self._submission(summary)
		self.assertEqual(submission.score, 2)
		self.assertEqual(submission.percentage, 100)
		self.assertEqual([row.question_name for row in submission.result], [q1, q2])

	def test_repeated_answers_never_push_the_score_past_total_marks(self):
		q1, q2 = self.questions
		results = [self._answer(q1)] * 3 + [self._answer(q2)] * 3

		summary = quiz_summary(self.quiz, json.dumps(results))

		self.assertLessEqual(summary["score"], summary["score_out_of"])
		self.assertLessEqual(self._submission(summary).percentage, 100)

	def test_a_repeated_wrong_answer_does_not_cost_twice(self):
		"""A duplicate can also push a learner down, below the pass mark."""
		q1, q2 = self.questions
		results = [self._answer(q1), self._answer(q2, False, "B"), self._answer(q2, False, "B")]

		summary = quiz_summary(self.quiz, json.dumps(results))

		self.assertEqual(summary["score"], 1)
		self.assertEqual(len(self._submission(summary).result), 2)

	def test_a_clean_paper_is_scored_as_before(self):
		q1, q2 = self.questions
		results = [self._answer(q1), self._answer(q2, False, "B")]

		summary = quiz_summary(self.quiz, json.dumps(results))

		self.assertEqual(summary["score"], 1)
		self.assertEqual(summary["percentage"], 50)

	def test_the_portal_route_reaches_the_override(self):
		method = "lms.lms.doctype.lms_quiz.lms_quiz.quiz_summary"
		overrides = frappe.get_hooks("override_whitelisted_methods").get(method)
		self.assertEqual(overrides[-1], "one_lms.overrides.lms_quiz.quiz_summary")


class TestRemoveDuplicateQuizAnswerPatch(QuizFixture):
	"""The data patch for submissions saved before the fix (HD-1998263)."""

	def _saved_with_duplicate(self):
		"""A submission as the unfixed code saved it: Q1 twice, 3 out of 2."""
		q1, q2 = self.questions
		frappe.set_user("Administrator")
		submission = frappe.get_doc(
			{
				"doctype": "LMS Quiz Submission",
				"quiz": self.quiz,
				"member": self.member,
				"score": 0,
				"score_out_of": 2,
				"percentage": 0,
				"passing_percentage": 80,
				"result": [
					{"question_name": q, "answer": "A", "is_correct": 1, "marks": 1, "marks_out_of": 1}
					for q in (q1, q1, q2)
				],
			}
		).insert(ignore_permissions=True)
		self.assertEqual((submission.score, submission.percentage), (3, 150))
		return submission.name

	def test_dry_run_writes_nothing(self):
		name = self._saved_with_duplicate()

		plan = remove_duplicate_answers(name, apply=False)

		self.assertEqual((plan["score"], plan["percentage"], len(plan["removed_rows"])), (2, 100, 1))
		self.assertEqual(frappe.db.count("LMS Quiz Result", {"parent": name}), 3)
		self.assertEqual(frappe.db.get_value("LMS Quiz Submission", name, "score"), 3)

	def test_duplicate_row_is_removed_and_score_corrected(self):
		name = self._saved_with_duplicate()
		q1, q2 = self.questions

		remove_duplicate_answers(name)

		submission = frappe.get_doc("LMS Quiz Submission", name)
		self.assertEqual((submission.score, submission.score_out_of, submission.percentage), (2, 2, 100))
		self.assertEqual([(row.idx, row.question_name) for row in submission.result], [(1, q1), (2, q2)])
		self.assertTrue(
			frappe.db.exists(
				"Comment",
				{"reference_doctype": "LMS Quiz Submission", "reference_name": name, "comment_type": "Info"},
			)
		)

	def test_second_run_changes_nothing(self):
		name = self._saved_with_duplicate()
		remove_duplicate_answers(name)
		modified = frappe.db.get_value("LMS Quiz Submission", name, "modified")

		self.assertIsNone(remove_duplicate_answers(name))
		self.assertEqual(frappe.db.get_value("LMS Quiz Submission", name, "modified"), modified)

	def test_missing_submission_is_skipped(self):
		self.assertIsNone(remove_duplicate_answers("does-not-exist"))


class TestDropRepeatedAnswers(FrappeTestCase):
	def test_keeps_the_last_answer_in_first_asked_order(self):
		results = [
			{"question_name": "Q1", "answer": "A"},
			{"question_name": "Q2", "answer": "A"},
			{"question_name": "Q1", "answer": "B"},
		]

		self.assertEqual(
			drop_repeated_answers(results),
			[{"question_name": "Q1", "answer": "B"}, {"question_name": "Q2", "answer": "A"}],
		)

	def test_leaves_unique_answers_alone(self):
		results = [{"question_name": "Q1"}, {"question_name": "Q2"}]
		self.assertEqual(drop_repeated_answers(results), results)

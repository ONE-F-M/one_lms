<template>
	<div v-if="quiz.data">
		<div
			class="bg-surface-blue-2 space-y-2 py-2 px-3 mb-4 rounded-md text-sm text-ink-blue-2 leading-5"
		>
			<div v-if="inVideo">
				{{ __('You will have to complete the quiz to continue the video') }}
			</div>
			<div class="leading-5">
				{{
					__('This quiz consists of {0} questions.').format(questions.length)
				}}
			</div>
			<div v-if="quiz.data?.duration" class="leading-5">
				{{
					__(
						'Please ensure that you complete all the questions in {0} minutes.'
					).format(quiz.data.duration)
				}}
			</div>
			<div v-if="quiz.data?.duration" class="leading-5">
				{{
					__(
						'If you fail to do so, the quiz will be automatically submitted when the timer ends.'
					)
				}}
			</div>
			<div v-if="quiz.data.passing_percentage" class="leading-relaxed">
				{{
					__(
						'You will have to get {0}% correct answers in order to pass the quiz.'
					).format(quiz.data.passing_percentage)
				}}
			</div>
			<div v-if="quiz.data.max_attempts" class="leading-5">
				{{
					__('You can attempt this quiz {0}.').format(
						quiz.data.max_attempts == 1
							? '1 time'
							: `${quiz.data.max_attempts} times`
					)
				}}
			</div>
			<div v-if="quiz.data.enable_negative_marking" class="leading-5">
				{{
					__(
						'If you answer incorrectly, {0} {1} will be deducted from your score for each incorrect answer.'
					).format(
						quiz.data.marks_to_cut,
						quiz.data.marks_to_cut == 1 ? 'mark' : 'marks'
					)
				}}
			</div>
		</div>

		<div v-if="quiz.data.duration" class="flex flex-col space-x-1 my-4">
			<div class="mb-2">
				<span class=""> {{ __('Time') }}: </span>
				<span class="font-semibold">
					{{ formatTimer(timer) }}
				</span>
			</div>
			<ProgressBar :progress="timerProgress" />
		</div>

		<div v-if="activeQuestion == 0">
			<div class="border text-center p-20 rounded-md">
				<div class="font-semibold text-lg text-ink-gray-9">
					{{ quiz.data.title }}
				</div>
				<!-- one_lms: a learner who already submitted this quiz lands on
				their result, not on a blank Start screen. Without this a refresh
				after submitting looked like the quiz had restarted itself and
				wiped the attempt (WI-006606). -->
				<div
					v-if="latestAttempt"
					class="mt-4 max-w-lg mx-auto rounded-md border border-outline-gray-2 bg-surface-gray-1 p-4 text-left"
				>
					<div class="flex items-center space-x-2 text-ink-gray-9 font-semibold">
						<CheckCircle
							v-if="hasPassed && !hasOpenEnded"
							class="size-4 stroke-1.5 text-ink-green-2"
						/>
						<span>{{ __('You have already completed this quiz') }}</span>
					</div>
					<!-- An open ended paper scores 0 until the instructor grades it,
					so a score or verdict here would tell the learner they failed. -->
					<div
						v-if="hasOpenEnded"
						class="mt-2 text-base leading-5 text-ink-gray-7"
					>
						{{
							__(
								'You submitted this quiz {0}. The instructor will review and grade it.'
							).format(latestAttempt.creation)
						}}
					</div>
					<template v-else>
						<div class="mt-2 text-base leading-5 text-ink-gray-7">
							{{
								__(
									'Your latest attempt ({0}): {1}% correct answers with a score of {2} out of {3}.'
								).format(
									latestAttempt.creation,
									Math.ceil(latestAttempt.percentage),
									latestAttempt.score,
									latestAttempt.score_out_of
								)
							}}
						</div>
						<div
							v-if="quiz.data.passing_percentage"
							class="mt-2 text-base leading-5 text-ink-gray-7"
						>
							{{
								hasPassed
									? __('You passed this quiz.')
									: __('You have not reached the pass mark yet.')
							}}
						</div>
					</template>
				</div>
				<!-- one_lms: the quiz is locked until every earlier lesson of the
				course is complete. Shown before the learner answers anything -
				`quiz_summary` only creates the submission once the whole paper has
				been answered, so without this the server-side gate would reject them
				at the very end. See one_lms/quiz_gate.py. -->
				<div
					v-if="lockStatus.data?.locked"
					class="mt-4 max-w-lg mx-auto rounded-md border border-outline-gray-2 bg-surface-gray-1 p-4 text-left"
				>
					<div class="flex items-center space-x-2 text-ink-gray-9 font-semibold">
						<Lock class="size-4 stroke-1.5" />
						<span>{{ lockStatus.data.title }}</span>
					</div>
					<div class="mt-2 text-base leading-5 text-ink-gray-7">
						{{
							__(
								'This quiz unlocks once you have completed every earlier lesson of the course.'
							)
						}}
					</div>
					<div class="mt-2 text-base leading-5 text-ink-gray-7">
						{{
							__('{0} of {1} earlier lessons are still pending.', [
								lockStatus.data.pending_count,
								lockStatus.data.total_count,
							])
						}}
						<span v-if="lockStatus.data.next_lesson_title">
							{{ __('Continue from') }}
							<b class="text-ink-gray-9">{{
								lockStatus.data.next_lesson_title
							}}</b
							>.
						</span>
					</div>
				</div>

				<div
					v-else
					class="flex items-center justify-center space-x-2 mt-4"
				>
					<Button
						v-if="
							!quiz.data.max_attempts ||
							attempts.data?.length < quiz.data.max_attempts
						"
						variant="solid"
						@click="startQuiz"
					>
						<span v-if="latestAttempt">
							{{ __('Retake Quiz') }}
						</span>
						<span v-else>
							{{ inVideo ? __('Start the Quiz') : __('Start') }}
						</span>
					</Button>
					<Button v-if="inVideo" @click="props.backToVideo()">
						{{ __('Resume Video') }}
					</Button>
				</div>
				<div
					v-if="
						quiz.data.max_attempts &&
						attempts.data?.length >= quiz.data.max_attempts
					"
					class="leading-5 text-ink-gray-7"
				>
					{{
						__(
							'You have already exceeded the maximum number of attempts allowed for this quiz.'
						)
					}}
				</div>
			</div>
		</div>
		<div v-else-if="!quizSubmission.data">
			<div v-for="(question, qtidx) in questions">
				<div
					v-if="qtidx == activeQuestion - 1 && questionDetails.data"
					class="border rounded-md p-5"
				>
					<div class="flex justify-between">
						<div class="text-sm text-ink-gray-5">
							<span class="mr-2">
								{{ __('Question {0}').format(activeQuestion) }}:
							</span>
							<span>
								{{ getInstructions(questionDetails.data) }}
							</span>
						</div>
						<div class="text-ink-gray-9 text-sm font-semibold item-left">
							{{ question.marks }}
							{{ question.marks == 1 ? __('Mark') : __('Marks') }}
						</div>
					</div>
					<div
						class="text-ink-gray-9 font-semibold mt-2 leading-5"
						v-html="questionDetails.data.question"
					></div>
					<div v-if="questionDetails.data.type == 'Choices'" v-for="index in 4">
						<label
							v-if="questionDetails.data[`option_${index}`]"
							class="flex items-center bg-surface-gray-3 rounded-md p-3 mt-4 w-full cursor-pointer focus:border-blue-600"
						>
							<input
								v-if="!showAnswers.length && !questionDetails.data.multiple"
								type="radio"
								:name="encodeURIComponent(questionDetails.data.question)"
								class="w-3.5 h-3.5 text-ink-gray-9 focus:ring-outline-gray-modals"
								@change="markAnswer(index)"
							/>

							<input
								v-else-if="!showAnswers.length && questionDetails.data.multiple"
								type="checkbox"
								:name="encodeURIComponent(questionDetails.data.question)"
								class="w-3.5 h-3.5 text-ink-gray-9 rounded-sm focus:ring-outline-gray-modals"
								@change="markAnswer(index)"
							/>
							<div
								v-else-if="quiz.data.show_answers"
								v-for="(answer, idx) in showAnswers"
							>
								<div v-if="index - 1 == idx">
									<CheckCircle
										v-if="answer == 1"
										class="w-4 h-4 text-ink-green-2"
									/>
									<MinusCircle
										v-else-if="answer == 2"
										class="w-4 h-4 text-ink-green-2"
									/>
									<XCircle
										v-else-if="answer == 0"
										class="w-4 h-4 text-ink-red-3"
									/>
									<MinusCircle v-else class="w-4 h-4" />
								</div>
							</div>
							<span
								class="ml-2"
								v-html="questionDetails.data[`option_${index}`]"
							>
							</span>
						</label>
						<div
							v-if="questionDetails.data[`explanation_${index}`]"
							class="mt-2 text-xs"
							v-show="showAnswers.length"
						>
							{{ questionDetails.data[`explanation_${index}`] }}
						</div>
					</div>
					<div v-else-if="questionDetails.data.type == 'User Input'">
						<FormControl
							v-model="possibleAnswer"
							type="textarea"
							:disabled="showAnswers.length ? true : false"
							class="my-2"
						/>
						<div v-if="showAnswers.length">
							<Badge v-if="showAnswers[0]" :label="__('Correct')" theme="green">
								<template #prefix>
									<CheckCircle class="w-4 h-4 text-ink-green-2 mr-1" />
								</template>
							</Badge>
							<Badge v-else theme="red" :label="__('Incorrect')">
								<template #prefix>
									<XCircle class="w-4 h-4 text-ink-red-3 mr-1" />
								</template>
							</Badge>
						</div>
					</div>
					<div v-else>
						<TextEditor
							class="mt-4"
							:content="possibleAnswer"
							@change="(val) => (possibleAnswer = val)"
							:editable="true"
							:fixedMenu="true"
							editorClass="prose-sm max-w-none border-b border-x bg-surface-gray-2 rounded-b-md py-1 px-2 min-h-[7rem]"
						/>
					</div>
					<div class="flex items-center justify-between mt-4">
						<div class="text-sm text-ink-gray-5">
							{{
								__('Question {0} of {1}').format(
									activeQuestion,
									questions.length
								)
							}}
						</div>
						<Button
							v-if="
								quiz.data.show_answers &&
								!showAnswers.length &&
								questionDetails.data.type != 'Open Ended'
							"
							:loading="checking"
							@click="checkAnswer()"
						>
							<span>
								{{ __('Check') }}
							</span>
						</Button>
						<Button
							v-else-if="activeQuestion != questions.length"
							@click="nextQuestion()"
						>
							<span>
								{{ __('Next') }}
							</span>
						</Button>
						<Button v-else @click="submitQuiz()">
							<span>
								{{ __('Submit') }}
							</span>
						</Button>
					</div>
				</div>
			</div>
		</div>
		<div v-else class="border rounded-md p-20 text-center space-y-2">
			<div class="text-lg font-semibold text-ink-gray-9">
				{{ __('Quiz Summary') }}
			</div>
			<div
				v-if="quizSubmission.data.is_open_ended"
				class="leading-5 text-ink-gray-7"
			>
				{{
					__(
						"Your submission has been successfully saved. The instructor will review and grade it shortly, and you'll be notified of your final result."
					)
				}}
			</div>
			<div v-else>
				{{
					__(
						'You got {0}% correct answers with a score of {1} out of {2}'
					).format(
						Math.ceil(quizSubmission.data.percentage),
						quizSubmission.data.score,
						quizSubmission.data.score_out_of
					)
				}}
			</div>
			<div class="space-x-2">
				<Button
					@click="resetQuiz()"
					class="mt-2"
					v-if="
						!quiz.data.max_attempts ||
						attempts?.data.length < quiz.data.max_attempts
					"
				>
					<span>
						{{ __('Try Again') }}
					</span>
				</Button>
				<Button v-if="inVideo" @click="props.backToVideo()">
					{{ __('Resume Video') }}
				</Button>
			</div>
		</div>
		<div
			v-if="
				quiz.data.show_submission_history &&
				attempts?.data &&
				attempts.data.length > 0
			"
			class="mt-10"
		>
			<ListView
				:columns="getSubmissionColumns()"
				:rows="attempts?.data"
				row-key="name"
				:options="{
					selectable: false,
					showTooltip: false,
					emptyState: { title: __('No Quiz submissions found') },
				}"
			>
			</ListView>
		</div>
	</div>
</template>
<script setup>
import {
	Badge,
	Button,
	call,
	createResource,
	ListView,
	TextEditor,
	FormControl,
	toast,
} from 'frappe-ui'
import { ref, watch, reactive, inject, computed, onBeforeUnmount } from 'vue'
import { CheckCircle, XCircle, MinusCircle, Lock } from 'lucide-vue-next'
import { timeAgo } from '@/utils'
import { useRouter } from 'vue-router'
import ProgressBar from '@/components/ProgressBar.vue'

const user = inject('$user')
const activeQuestion = ref(0)
const currentQuestion = ref('')
const selectedOptions = reactive([0, 0, 0, 0])
const showAnswers = reactive([])
let questions = reactive([])
const possibleAnswer = ref(null)
// one_lms: true while a check_answer call is in flight (WI-006607).
const checking = ref(false)
const timer = ref(0)
let timerInterval = null
// one_lms: the delayed submit queued by submitQuiz on quizzes without answers.
let pendingSubmit = null
// one_lms: bumped on every quiz switch, so a reply that comes back afterwards
// is ignored even if the learner has already returned to the same quiz.
let switchCount = 0

const props = defineProps({
	quizName: {
		type: String,
		required: true,
	},
	inVideo: {
		type: Boolean,
		default: false,
	},
	backToVideo: {
		type: Function,
		default: () => {},
	},
})

const quiz = createResource({
	url: 'frappe.client.get',
	makeParams(values) {
		return {
			doctype: 'LMS Quiz',
			name: props.quizName,
		}
	},
	// one_lms: no cache. The key was fixed to the first quizName, so after the
	// learner switched quizzes the next quiz's data was stored under the first
	// one's key and shown for a moment when that lesson opened again. auto
	// already fetches the quiz on every mount, so this costs no extra request.
	auto: true,
	transform(data) {
		data.duration = parseInt(data.duration)
	},
	onSuccess(data) {
		populateQuestions()
		setupTimer()
	},
})

const populateQuestions = () => {
	let data = quiz.data
	if (data.shuffle_questions) {
		questions = shuffleArray(data.questions)
		if (data.limit_questions_to) {
			questions = questions.slice(0, data.limit_questions_to)
		}
	} else {
		questions = data.questions
	}
}

const setupTimer = () => {
	if (quiz.data.duration) {
		timer.value = quiz.data.duration * 60
	}
}

const startTimer = () => {
	timerInterval = setInterval(() => {
		timer.value--
		if (timer.value == 0) {
			clearInterval(timerInterval)
			submitQuiz()
		}
	}, 1000)
}

const formatTimer = (seconds) => {
	const hrs = Math.floor(seconds / 3600)
		.toString()
		.padStart(2, '0')
	const mins = Math.floor((seconds % 3600) / 60)
		.toString()
		.padStart(2, '0')
	const secs = (seconds % 60).toString().padStart(2, '0')
	return hrs != '00' ? `${hrs}:${mins}:${secs}` : `${mins}:${secs}`
}

const timerProgress = computed(() => {
	return (timer.value / (quiz.data.duration * 60)) * 100
})

const shuffleArray = (array) => {
	for (let i = array.length - 1; i > 0; i--) {
		const j = Math.floor(Math.random() * (i + 1))
		;[array[i], array[j]] = [array[j], array[i]]
	}
	return array
}

const attempts = createResource({
	url: 'frappe.client.get_list',
	makeParams(values) {
		return {
			doctype: 'LMS Quiz Submission',
			filters: {
				member: user.data?.name,
				quiz: quiz.data?.name,
			},
			fields: [
				'name',
				'creation',
				'score',
				'score_out_of',
				'percentage',
				'passing_percentage',
			],
			order_by: 'creation desc',
		}
	},
	transform(data) {
		data.forEach((submission, index) => {
			submission.creation = timeAgo(submission.creation)
			submission.idx = index + 1
		})
	},
})

// one_lms: attempts are ordered newest first, so the first row is the result
// the landing screen shows to a learner coming back to a finished quiz.
const latestAttempt = computed(() => attempts.data?.[0] || null)

// Same rule as one_lms.quiz_gate: passed if ANY attempt reaches the quiz's
// CURRENT pass mark. The pass mark stored on each submission is the one in
// force when it was taken, and Training has since lowered some quizzes from
// 100 to 80, so judging by it would call a recorded pass a fail.
const hasPassed = computed(() => {
	const passingPercentage = quiz.data?.passing_percentage
	if (!attempts.data?.length) return false
	if (!passingPercentage) return true
	return attempts.data.some(
		(attempt) => attempt.percentage >= passingPercentage
	)
})

const hasOpenEnded = computed(() =>
	(quiz.data?.questions || []).some((row) => row.type == 'Open Ended')
)

// Only ever ask for the signed-in learner's own attempts. If the user is not
// loaded yet `member` would be undefined, the filter would be dropped, and
// since LMS Student can read every submission the list would hold other
// learners' attempts, shown here as if they were this learner's.
const loadAttempts = () => {
	if (quiz.data?.name && user.data?.name) attempts.reload()
}

watch(
	() => user.data?.name,
	() => loadAttempts()
)

// one_lms: read-only check of whether the course content gate holds this
// learner out of the quiz. Backed by the same evaluator as the server-side
// enforcement, so the two can never disagree.
const lockStatus = createResource({
	url: 'one_lms.quiz_gate.get_quiz_lock_status',
	makeParams(values) {
		return {
			quiz: quiz.data?.name,
		}
	},
})

watch(
	() => quiz.data,
	() => {
		if (quiz.data) {
			populateQuestions()
			lockStatus.reload()
			// one_lms: load past attempts for every quiz, not only those with
			// an attempt limit. Upstream skipped this for unlimited quizzes, so
			// the landing screen and the submission history never knew the
			// learner had already finished (WI-006606).
			loadAttempts()
		}
		if (quiz.data && quiz.data.max_attempts) {
			resetQuiz()
		}
	}
)

const quizSubmission = createResource({
	url: 'lms.lms.doctype.lms_quiz.lms_quiz.quiz_summary',
	makeParams(values) {
		return {
			quiz: quiz.data.name,
			results: localStorage.getItem(quiz.data.title),
		}
	},
})

const questionDetails = createResource({
	url: 'lms.lms.utils.get_question_details',
	makeParams(values) {
		return {
			question: currentQuestion.value,
		}
	},
})

watch(activeQuestion, (value) => {
	if (value > 0) {
		currentQuestion.value = quiz.data.questions[value - 1].question
		questionDetails.reload()
	}
})

// one_lms: the lesson page keeps this component mounted and only changes
// quizName when the learner opens another quiz lesson. Upstream just reloaded
// the quiz, so an attempt in progress stayed on screen under the new quiz's
// heading, its timer kept running and could submit into the new quiz, and the
// previous quiz's summary and history stayed visible. Clear all of it first.
watch(
	() => props.quizName,
	(newName, oldName) => {
		if (!newName || newName == oldName) return
		// A submit queued in the last half second would read the new quiz.
		clearTimeout(pendingSubmit)
		pendingSubmit = null
		switchCount++
		resetQuiz()
		attempts.reset()
		lockStatus.reset()
		// Hide the previous quiz (the template renders only with quiz.data)
		// so its Start button cannot be clicked while the new one loads.
		quiz.reset()
		quiz.reload()
	}
)

onBeforeUnmount(() => {
	// one_lms: leaving the lesson mid attempt must not let the timer submit it.
	clearInterval(timerInterval)
})

const startQuiz = () => {
	activeQuestion.value = 1
	localStorage.removeItem(quiz.data.title)
	if (quiz.data.duration) startTimer()
}

const markAnswer = (index) => {
	if (!questionDetails.data.multiple)
		selectedOptions.splice(0, selectedOptions.length, ...[0, 0, 0, 0])
	selectedOptions[index - 1] = selectedOptions[index - 1] ? 0 : 1
}

const getAnswers = () => {
	let answers = []
	const type = questionDetails.data.type

	if (type == 'Choices') {
		selectedOptions.forEach((value, index) => {
			if (selectedOptions[index])
				answers.push(questionDetails.data[`option_${index + 1}`])
		})
	} else {
		answers.push(possibleAnswer.value)
	}

	return answers
}

const checkAnswer = () => {
	// one_lms: ignore a second tap while the first check is still on its way.
	// Each returning call stores the answer, so a double tap on a slow
	// connection used to score the question twice (WI-006607).
	if (checking.value) return

	let answers = getAnswers()
	if (!answers.length) {
		toast.warning(__('Please select an option'))
		return
	}

	checking.value = true
	const askedIn = switchCount
	createResource({
		url: 'lms.lms.doctype.lms_quiz.lms_quiz.check_answer',
		params: {
			question: currentQuestion.value,
			type: questionDetails.data.type,
			answers: JSON.stringify(answers),
		},
		auto: true,
		onError() {
			if (switchCount == askedIn) checking.value = false
		},
		onSuccess(data) {
			// one_lms: the learner opened another quiz before this came back.
			if (switchCount != askedIn) return
			checking.value = false
			let type = questionDetails.data.type
			if (type == 'Choices') {
				selectedOptions.forEach((option, index) => {
					if (option) {
						showAnswers[index] = option && data[index]
					} else if (data[index] == 2) {
						showAnswers[index] = 2
					} else {
						showAnswers[index] = undefined
					}
				})
			} else {
				showAnswers.push(data)
			}
			addToLocalStorage()
			if (!quiz.data.show_answers) {
				resetQuestion()
			}
		},
	})
}

const addToLocalStorage = () => {
	let quizData = JSON.parse(localStorage.getItem(quiz.data.title))
	let questionData = {
		question_name: currentQuestion.value,
		answer: getAnswers().join(),
		is_correct: showAnswers.filter((answer) => {
			return answer != undefined
		}),
	}
	// one_lms: one entry per question. A repeat answer replaces the stored one
	// instead of being added next to it (WI-006607).
	quizData = (quizData || []).filter(
		(row) => row.question_name != questionData.question_name
	)
	quizData.push(questionData)
	localStorage.setItem(quiz.data.title, JSON.stringify(quizData))
}

const nextQuestion = () => {
	if (!quiz.data.show_answers && questionDetails.data?.type != 'Open Ended') {
		checkAnswer()
	} else {
		if (questionDetails.data?.type == 'Open Ended') addToLocalStorage()
		resetQuestion()
	}
}

const resetQuestion = () => {
	if (activeQuestion.value == quiz.data.questions.length) return
	activeQuestion.value = activeQuestion.value + 1
	selectedOptions.splice(0, selectedOptions.length, ...[0, 0, 0, 0])
	showAnswers.length = 0
	possibleAnswer.value = null
}

const submitQuiz = () => {
	if (!quiz.data.show_answers) {
		if (questionDetails.data.type == 'Open Ended') addToLocalStorage()
		else checkAnswer()
		pendingSubmit = setTimeout(() => {
			pendingSubmit = null
			createSubmission()
		}, 500)
		return
	}
	createSubmission()
}

const createSubmission = () => {
	const submittedIn = switchCount
	quizSubmission.submit(
		{},
		{
			onSuccess(data) {
				// one_lms: the learner opened another quiz before the submission
				// came back. The attempt is saved; do not mark the new lesson or
				// show its summary, which frappe-ui has already put back in data.
				if (switchCount != submittedIn) {
					quizSubmission.reset()
					return
				}
				markLessonProgress()
				loadAttempts()
				if (quiz.data.duration) clearInterval(timerInterval)
			},
			onError(err) {
				const errorTitle = err?.message || ''
				if (errorTitle.includes('MaximumAttemptsExceededError')) {
					const errorMessage = err.messages?.[0] || err
					toast.error(__(errorMessage))
					setTimeout(() => {
						window.location.reload()
					}, 3000)
					return
				}
				// one_lms: anything else - the quiz gate included - used to be
				// swallowed here, leaving the learner staring at a dead button.
				// Answers stay in localStorage, so the attempt is recoverable.
				const errorMessage = err?.messages?.[0] || err?.message
				if (errorMessage) {
					toast.error(__(errorMessage))
				}
				if (errorTitle.includes('QuizLockedError')) {
					lockStatus.reload()
				}
			},
		}
	)
}

const resetQuiz = () => {
	clearInterval(timerInterval)
	activeQuestion.value = 0
	currentQuestion.value = ''
	possibleAnswer.value = null
	checking.value = false
	selectedOptions.splice(0, selectedOptions.length, ...[0, 0, 0, 0])
	showAnswers.length = 0
	questionDetails.reset()
	quizSubmission.reset()
	if (!quiz.data) return
	populateQuestions()
	setupTimer()
}

const getInstructions = (question) => {
	if (question.type == 'Choices')
		if (question.multiple) return __('Choose all answers that apply')
		else return __('Choose one answer')
	else return __('Type your answer')
}

const markLessonProgress = () => {
	let pathname = window.location.pathname.split('/')
	if (!pathname.includes('courses'))
		pathname = window.parent.location.pathname.split('/')
	if (pathname[2] != 'courses') return
	let lessonIndex = pathname.pop().split('-')

	if (lessonIndex.length == 2) {
		call('lms.lms.api.mark_lesson_progress', {
			course: pathname[3],
			chapter_number: lessonIndex[0],
			lesson_number: lessonIndex[1],
		})
	}
}

const getSubmissionColumns = () => {
	return [
		{
			label: 'No.',
			key: 'idx',
		},
		{
			label: 'Date',
			key: 'creation',
		},
		{
			label: 'Score',
			key: 'score',
			align: 'center',
		},
		{
			label: 'Score out of',
			key: 'score_out_of',
			align: 'center',
		},
		{
			label: 'Percentage',
			key: 'percentage',
			align: 'center',
		},
	]
}
</script>
<style>
p {
	line-height: 1.5rem;
}
</style>

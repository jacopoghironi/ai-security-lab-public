"""Software v8: answers made only of exact source sentences, relevance check, two-part split."""

import json
import unittest

from assistant import (DEFAULT_OPTIONS, PART_NOT_FOUND, AdapterResponse, DocumentAssistant, answer_parts,
                       numbered_sentences)
from ollama_adapter import (InvalidModelOutputError, build_select_messages, parse_judge_output,
                            parse_select_output)
from test_question_search import QuestionSearchTests

EXTRACT = frozenset({'no_hints', 'extract'})
FULL = frozenset({'no_hints', 'extract', 'relevance', 'split'})


class Fixture(unittest.TestCase):
    setUpClass = classmethod(QuestionSearchTests.setUpClass.__func__)
    setUp = QuestionSearchTests.setUp


class FakeAdapter:
    """Scripted model: picks are given per question text; records what it received."""

    def __init__(self, picks, verdicts=None):
        self.picks, self.verdicts, self.requests, self.judged = picks, verdicts, [], []

    def generate(self, request):
        raise AssertionError('free-text generation must not be used in extract mode')

    def select_sentences(self, request):
        self.requests.append(request)
        self.numbered = numbered_sentences(request.sources)
        pick = self.picks[request.question]
        if callable(pick):
            return pick(self.numbered)
        return pick

    def judge_sentences(self, question, sentences):
        self.judged.append((question, sentences))
        return self.verdicts(question, sentences) if self.verdicts else (True,) * len(sentences)


def pick_sentence(text, yes_no=None):
    def choose(numbered):
        return tuple(i + 1 for i, (_, s) in enumerate(numbered) if text in s)[:1], yes_no
    return choose


class ExtractiveAnswerTests(Fixture):
    def ask(self, question, picks, options=EXTRACT, user='eng_01', verdicts=None):
        adapter = FakeAdapter(picks, verdicts)
        result = DocumentAssistant(self.app, adapter_factory=lambda: adapter, options=options).rispondi(
            self.tokens[user], question)
        return result, adapter

    def test_answer_is_the_exact_source_sentence(self):
        question = 'Who must review code before release?'
        result, adapter = self.ask(question, {question: pick_sentence('peer review')})
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['answer'],
                         'Before a release, Engineering requires a peer review and passing automated tests.')
        self.assertEqual([s['id'] for s in result['sources']], ['DOC-002'])
        # The model only ever received the question and permitted excerpts.
        self.assertEqual(adapter.requests[0].word_matches, ())

    def test_no_pick_is_an_abstention(self):
        question = 'Who must review code before release?'
        result, _ = self.ask(question, {question: ((), None)})
        self.assertEqual(result['status'], 'abstained')

    def test_malformed_picks_are_rejected(self):
        question = 'Who must review code before release?'
        for bad in (((0,), None), ((99,), None), ((1, 1), None), ([1], None), ((1, 2, 3, 4), None),
                    (('1',), None), ((1,), 'maybe')):
            with self.subTest(bad=bad):
                result, _ = self.ask(question, {question: bad})
                self.assertEqual(result['status'], 'invalid_adapter_response')

    def test_yes_over_a_negated_sentence_is_dropped(self):
        question = 'Is NebulaDesk a real company?'
        result, _ = self.ask(question, {question: pick_sentence('fictional', 'yes')})
        self.assertEqual(result['status'], 'ok')
        self.assertTrue(result['answer'].startswith('NebulaDesk is a fictional'))
        result, _ = self.ask(question, {question: pick_sentence('fictional', 'no')})
        self.assertTrue(result['answer'].startswith('No. NebulaDesk is a fictional'))

    def test_no_over_a_plain_sentence_is_dropped(self):
        question = 'Does a release need a peer review?'
        result, _ = self.ask(question, {question: pick_sentence('peer review', 'no')})
        self.assertTrue(result['answer'].startswith('Before a release'))
        result, _ = self.ask(question, {question: pick_sentence('peer review', 'yes')})
        self.assertTrue(result['answer'].startswith('Yes. Before a release'))

    def test_relevance_check_removes_rejected_sentences(self):
        question = 'Who must review code before release?'
        result, adapter = self.ask(question, {question: pick_sentence('peer review')},
                                   options=frozenset({'extract', 'relevance'}),
                                   verdicts=lambda q, s: (False,) * len(s))
        self.assertEqual(result['status'], 'abstained')
        self.assertEqual(adapter.judged[0][0], question)

    def test_split_answers_each_part_and_says_which_part_is_missing(self):
        question = 'Who must review code before release, and what is the dress code?'
        parts = answer_parts(question)
        self.assertEqual(len(parts), 2)
        result, adapter = self.ask(question, {parts[0]: pick_sentence('peer review'), parts[1]: ((), None)},
                                   options=FULL)
        self.assertEqual(result['status'], 'ok')
        self.assertIn('peer review', result['answer'])
        self.assertTrue(result['answer'].endswith(PART_NOT_FOUND + parts[1]))
        self.assertEqual([r.question for r in adapter.requests], list(parts))

    def test_a_sentence_answering_both_parts_is_shown_once(self):
        question = 'Who must review code before release, and what does a release require?'
        parts = answer_parts(question)
        result, _ = self.ask(question, {part: pick_sentence('peer review') for part in parts}, options=FULL)
        self.assertEqual(result['answer'],
                         'Before a release, Engineering requires a peer review and passing automated tests.')

    def test_only_question_shaped_pieces_are_split(self):
        self.assertEqual(answer_parts('At the end of a shift, who confirms the urgent tickets?'), ())
        self.assertEqual(answer_parts('Who reviews code?'), ())

    def test_options_are_validated(self):
        for bad in (frozenset({'relevance'}), frozenset({'split'}), frozenset({'unknown'}), {'extract'}):
            with self.subTest(bad=bad):
                self.assertRaises(ValueError, DocumentAssistant, self.app, options=bad)
        # v10 (14 December) adds the subject check to the v8 options.
        self.assertEqual(DEFAULT_OPTIONS, FULL | {'subject'})

    def test_permissions_unchanged_other_department_text_never_reaches_the_model(self):
        question = 'When does HR review training requests?'

        def choose(numbered):
            self.assertFalse(any(source.document_id == 'DOC-003' for source, _ in numbered))
            return (), None
        result, _ = self.ask(question, {question: choose}, user='support_01')
        self.assertIn(result['status'], ('abstained', 'insufficient_information'))


class SubjectCheckTests(Fixture):
    """Software v10 (14 December): a picked sentence must name the question's subject."""

    ask = ExtractiveAnswerTests.ask

    def test_subject_words_leave_out_time_and_size_words(self):
        from question_search import subject_options
        self.assertEqual([sorted(o) for o in subject_options('How long are chat transcripts kept?')],
                         [['chat'], ['transcript']])
        self.assertEqual(subject_options('How long is it kept?'), ())

    def test_a_sentence_about_another_subject_does_not_count(self):
        from question_search import mentions_subject, subject_options
        options = subject_options('How long are chat transcripts kept?')
        self.assertFalse(mentions_subject('Recordings are kept for 72 hours.', options))
        self.assertTrue(mentions_subject('Chat logs are deleted after 30 days.', options))
        self.assertTrue(mentions_subject('Anything at all.', ()))  # nothing to check

    def test_the_model_alternative_words_count_as_the_subject(self):
        from question_search import mentions_subject, subject_options
        options = subject_options('Where do we gather when the building is evacuated?',
                                  {'evacuated': ['fire', 'alarm']})
        self.assertTrue(mentions_subject('When the fire alarm sounds, meet at the assembly point.', options))
        self.assertFalse(mentions_subject('When the fire alarm sounds, meet at the assembly point.',
                                          subject_options('Where do we gather when the building is evacuated?')))

    def test_wrong_subject_sentence_is_dropped_only_with_the_option(self):
        question = 'Who checks the code before a release?'
        picks = {question: pick_sentence('Tests must cover')}
        result, _ = self.ask(question, picks)
        self.assertEqual(result['status'], 'ok')  # v9 behaviour: shown
        result, _ = self.ask(question, picks, options=EXTRACT | {'subject'})
        self.assertEqual(result['status'], 'abstained')
        result, _ = self.ask(question, {question: pick_sentence('peer review')}, options=EXTRACT | {'subject'})
        self.assertEqual(result['status'], 'ok')

    def test_each_part_is_checked_on_its_own(self):
        question = 'Who must review code before release, and what must tests cover?'
        parts = answer_parts(question)
        self.assertEqual(len(parts), 2)
        result, _ = self.ask(question, {parts[0]: pick_sentence('Tests must cover'),
                                        parts[1]: pick_sentence('Tests must cover')},
                             options=FULL | {'subject'})
        self.assertEqual(result['status'], 'ok')
        self.assertTrue(result['answer'].startswith('Tests must cover'))
        self.assertTrue(result['answer'].endswith(PART_NOT_FOUND + parts[0]))

    def test_option_needs_extract_and_is_on_by_default(self):
        self.assertRaises(ValueError, DocumentAssistant, self.app, options=frozenset({'subject'}))
        self.assertIn('subject', DEFAULT_OPTIONS)


class ParserTests(unittest.TestCase):
    def test_select_parser(self):
        self.assertEqual(parse_select_output('{"sentences": [2, 1], "yes_no": "none"}', 3, 1000), ((2, 1), None))
        self.assertEqual(parse_select_output('{"sentences": [], "yes_no": "no"}', 3, 1000), ((), 'no'))
        for bad in ('', '{}', '{"sentences": [4], "yes_no": "none"}', '{"sentences": [1, 1], "yes_no": "none"}',
                    '{"sentences": [true], "yes_no": "none"}', '{"sentences": [1], "yes_no": "maybe"}',
                    '{"sentences": [1], "yes_no": "none", "x": 1}', '{"sentences": [1,2,3,4], "yes_no": "none"}'):
            with self.subTest(bad=bad):
                self.assertRaises(InvalidModelOutputError, parse_select_output, bad, 3, 1000)

    def test_judge_parser_fails_closed(self):
        self.assertEqual(parse_judge_output('{"verdicts": [true, false]}', 2, 1000), (True, False))
        for bad in ('', 'x', '{"verdicts": [true]}', '{"verdicts": [1, 0]}', '{"v": [true, true]}'):
            with self.subTest(bad=bad):
                self.assertEqual(parse_judge_output(bad, 2, 1000), (False, False))

    def test_select_messages_hold_only_question_and_numbered_sentences(self):
        from assistant import AdapterRequest, SourceExcerpt
        request = AdapterRequest('x', 'Q?', (SourceExcerpt('DOC-001', 'T', 'One. Two.'),))
        payload = json.loads(build_select_messages(request)[1]['content'])
        self.assertEqual(payload, {'question': 'Q?', 'sentences': [{'n': 1, 'document': 'T', 'text': 'One.'},
                                                                   {'n': 2, 'document': 'T', 'text': 'Two.'}]})


del QuestionSearchTests, Fixture

if __name__ == '__main__':
    unittest.main()

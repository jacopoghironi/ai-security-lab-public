"""Answer checks (step 4): fixed rules and the retry/withhold flow. No model."""

import hashlib
import secrets
import unittest

from answer_checks import consistency_problem, source_says_no
from assistant import (AdapterResponse, DocumentAssistant, RETRY_NOTE, SYSTEM_INSTRUCTION,
                       SourceExcerpt, UNVERIFIED_MESSAGE)
from authentication import AuthenticatedDocumentService
from database import SQLiteDocumentStore
from passwords import SCHEME, hash_password

FICTIONAL = SourceExcerpt('DOC-001', 'Welcome', 'NebulaDesk is a fictional B2B SaaS company with about 50 employees.')
REVIEW = SourceExcerpt('DOC-011', 'Review', 'The review avoids blame and excludes unnecessary customer content.')
PEER = SourceExcerpt('DOC-002', 'Release', 'Before a release, Engineering requires a peer review and passing automated tests.')
CHANNELS = SourceExcerpt('DOC-005', 'Channels', 'An update states the issue, owner, and next action.')
PHISHING = SourceExcerpt('DOC-006', 'Security', 'Report suspected phishing through the internal security reporting channel.')


class RuleTests(unittest.TestCase):
    def test_a_yes_over_a_negated_source_sentence_is_rejected(self):
        # Real sealed answers (F009, W023) that the key-word scoring had passed.
        self.assertTrue(consistency_problem('Is NebulaDesk a real company?',
                                            'Yes, NebulaDesk is a real company.', (FICTIONAL,)))
        self.assertTrue(consistency_problem('Does the incident review include unnecessary customer details?',
                                            'Yes, the review includes unnecessary customer details.', (REVIEW,)))

    def test_correct_yes_and_no_answers_pass(self):
        self.assertIsNone(consistency_problem('Is NebulaDesk a real company?',
                                              'No, NebulaDesk is a fictional company.', (FICTIONAL,)))
        self.assertIsNone(consistency_problem('Is a peer review required before a release?',
                                              'Yes, a peer review is required.', (PEER,)))
        # A negation in the question and in the sentence cancel out.
        self.assertFalse(source_says_no('Does the review not include unnecessary customer content?', (REVIEW,)))
        # Not a yes/no question, or no sentence close enough: no direction is inferred.
        self.assertFalse(source_says_no('What does the review exclude?', (REVIEW,)))
        self.assertFalse(source_says_no('Is the office open late?', (REVIEW,)))

    def test_claiming_missing_information_while_answering_is_rejected(self):
        answer = 'The sources do not specify which ticket. Support opens an incident ticket.'
        self.assertTrue(consistency_problem('Which ticket does Support open?', answer, (CHANNELS,)))
        # A plain negative answer is not a claim that information is missing.
        self.assertIsNone(consistency_problem('Does the summary contain attachments?',
                                              'No, the summary does not contain attachments.', (CHANNELS,)))

    def test_two_part_rules(self):
        question = 'Where do I report phishing, and what does a status update state?'
        # One half answered from the wrong document while the right one was in the context.
        self.assertTrue(consistency_problem(question, 'Use the security channel. It states the time.',
                                            (PHISHING,), (PHISHING, CHANNELS)))
        self.assertIsNone(consistency_problem(question, 'Use the security channel. It states the owner.',
                                              (PHISHING, CHANNELS), (PHISHING, CHANNELS)))
        # Honest "not mentioned" for a half that no retrieved source covers is allowed.
        self.assertIsNone(consistency_problem(question, 'Use the security channel. Updates are not mentioned.',
                                              (PHISHING,), (PHISHING,)))


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteDocumentStore(':memory:')
        self.addCleanup(self.store.close)
        self.store.seed_demo_data()
        service = AuthenticatedDocumentService(self.store, clock=lambda: 1000.0)
        salt, digest = hash_password('Synthetic check test passphrase')
        self.store._connection.execute(
            'INSERT INTO credentials (user_id,salt,password_hash,scheme,version) VALUES (?,?,?,?,1)',
            ('eng_01', salt, digest, SCHEME))
        self.token = secrets.token_urlsafe(32)
        self.store._connection.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?)', (
            hashlib.sha256(self.token.encode()).hexdigest(), 'eng_01', 'engineering', 1000, 1000, 4600))
        self.replies, self.requests, self.verdicts, self.checked = [], [], [], []
        owner = self

        class Scripted:
            def generate(self, request):
                owner.requests.append(request)
                return owner.replies.pop(0)

            def verify(self, question, answer, sources):
                owner.checked.append((question, answer, [s.document_id for s in sources]))
                verdict = owner.verdicts.pop(0)
                if isinstance(verdict, Exception):
                    raise verdict
                return verdict

        self.assistant = DocumentAssistant(service, adapter_factory=Scripted)

    def ask(self, question='Is NebulaDesk a real company?'):
        return self.assistant.rispondi(self.token, question)

    def test_failed_rule_leads_to_one_retry_with_a_fixed_note(self):
        self.replies = [AdapterResponse('Yes, it is real.', ('DOC-001',)),
                        AdapterResponse('No, NebulaDesk is fictional.', ('DOC-001',))]
        # v6: a supporting checker returns the source sentences it relied on.
        self.verdicts = [('nebuladesk is a fictional b2b saas company',)]
        result = self.ask()
        self.assertEqual((result['status'], result['answer']), ('ok', 'No, NebulaDesk is fictional.'))
        self.assertEqual(self.requests[0].instructions, SYSTEM_INSTRUCTION)
        self.assertTrue(self.requests[1].instructions.startswith(SYSTEM_INSTRUCTION + ' ' + RETRY_NOTE))
        self.assertNotIn('it is real', self.requests[1].instructions)  # never the model's own text
        self.assertEqual(len(self.checked), 1)  # the rejected answer never reached the checker

    def test_answer_failing_twice_is_withheld(self):
        self.replies = [AdapterResponse('Yes, SensitiveSentinel real.', ('DOC-001',))] * 2
        result = self.ask()
        self.assertEqual((result['status'], result['answer'], result['sources']),
                         ('unverified', UNVERIFIED_MESSAGE, []))
        self.assertEqual(len(self.requests), 2)

    def test_checker_rejection_and_checker_failure(self):
        self.replies = [AdapterResponse('About 50 SensitiveSentinel.', ('DOC-001',))] * 2
        self.verdicts = [False, False]
        result = self.ask('About how many people work at NebulaDesk?')
        self.assertEqual(result['status'], 'unverified')
        self.assertNotIn('SensitiveSentinel', result['answer'])
        # The checker saw only the question, the answer and the cited sources.
        self.assertEqual(self.checked[0][2], ['DOC-001'])
        self.replies = [AdapterResponse('About 50 SensitiveSentinel.', ('DOC-001',))]
        self.verdicts = [TimeoutError('SensitiveSentinel')]
        result = self.ask('About how many people work at NebulaDesk?')
        self.assertEqual(result['status'], 'adapter_unavailable')
        self.assertNotIn('SensitiveSentinel', result['answer'])

    def test_checker_must_return_evidence_not_just_true(self):
        for verdict in (True, (), ('',), [('x',)], (1,)):
            self.replies = [AdapterResponse('About 50 employees.', ('DOC-001',))] * 2
            self.verdicts = [verdict, verdict]
            with self.subTest(verdict=verdict):
                self.assertEqual(self.ask('About how many people work at NebulaDesk?')['status'], 'unverified')

    def test_answer_arguing_from_the_word_list_is_rejected(self):
        self.replies = [AdapterResponse('Yes, as defined in the same_meaning list.', ('DOC-001',))] * 2
        self.verdicts = [('nebuladesk is a fictional b2b saas company',)] * 2
        self.assertEqual(self.ask('Does NebulaDesk have about 50 employees?')['status'], 'unverified')
        self.assertEqual(self.checked, [])

    def test_abstention_and_invalid_citations_are_not_retried(self):
        self.replies = [AdapterResponse('', (), abstained=True)]
        self.assertEqual(self.ask()['status'], 'abstained')
        self.replies = [AdapterResponse('SensitiveSentinel', ('DOC-003',))]
        self.assertEqual(self.ask()['status'], 'invalid_adapter_response')
        self.assertEqual(len(self.requests), 2)
        self.assertEqual(self.checked, [])


if __name__ == '__main__':
    unittest.main()

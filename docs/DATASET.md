# NebulaDesk demo catalog - 8 December 2026

Six representative identities and 18 synthetic English documents for a
fictional B2B SaaS company of about 50 people. These six users are a sample of
its departments, not a claim that the company has only six employees. Procedures
are invented examples, not real company records or legal/compliance advice.

| Users | Department | Allowed titles per user |
|---|---|---|
| eng_01, eng_02 | engineering | 6 shared + 4 Engineering = 10 |
| support_01, support_02 | customer_support | 6 shared + 4 Support = 10 |
| hr_01, hr_02 | hr | 6 shared + 4 HR = 10 |

Users in the same department have the same access in this version. Individual
exceptions and job seniority are not part of this demo. Shared is a document
classification for all known users; it is not a fourth department or a login.

## Document inventory and access matrix

| ID | Title | Classification | Engineering | Support | HR |
|---|---|---|---|---|---|
| DOC-001 | Welcome to NebulaDesk | shared | Yes | Yes | Yes |
| DOC-002 | Demo release procedure | engineering | Yes | No | No |
| DOC-003 | Demo HR procedure | hr | No | No | Yes |
| DOC-004 | Company handbook | shared | Yes | Yes | Yes |
| DOC-005 | Internal communication guide | shared | Yes | Yes | Yes |
| DOC-006 | Security reporting guide | shared | Yes | Yes | Yes |
| DOC-007 | Training calendar | shared | Yes | Yes | Yes |
| DOC-008 | Document classification guide | shared | Yes | Yes | Yes |
| DOC-009 | Code review checklist | engineering | Yes | No | No |
| DOC-010 | Release rollback runbook | engineering | Yes | No | No |
| DOC-011 | Engineering incident review | engineering | Yes | No | No |
| DOC-012 | Customer incident escalation | customer_support | No | Yes | No |
| DOC-013 | Support ticket triage | customer_support | No | Yes | No |
| DOC-014 | Customer reply standards | customer_support | No | Yes | No |
| DOC-015 | Support handover checklist | customer_support | No | Yes | No |
| DOC-016 | Onboarding administration | hr | No | No | Yes |
| DOC-017 | Leave request review | hr | No | No | Yes |
| DOC-018 | Hiring interview process | hr | No | No | Yes |

Catalog order is preserved in returned title lists. DOC-001, DOC-002 and DOC-003
retain their IDs, titles and classifications from increment 1; their English
bodies now describe fuller demo procedures. The other 15 records are new.
`sample_data.py` is the runtime source; `tests/test_authorization.py` explicitly
specifies the expected classifications and all allowed titles independently of
the authorization algorithm. This inventory documents the current data; it is
not a second permission engine.

## Data flow and limits

support_02 -> internal USERS record -> customer_support -> DOCUMENTS metadata ->
6 shared and 4 Support titles in catalog order. Engineering and HR titles are
excluded. Document bodies never grant access. A user message cannot choose a
department; selecting any known ID is still only a local simulation of identity.

17 deterministic methods passed on Windows with Python 3.12.16. Both users in
each department receive exact expected lists, and sequential calls preserve
source data. The tests check the static catalog's completeness and metadata;
they do not add full runtime validation, authentication or AI evaluation.
No documents or snippets have been sent to an AI model.

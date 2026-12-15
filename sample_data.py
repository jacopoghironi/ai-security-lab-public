"""Synthetic data for NebulaDesk. No real people, company records, or secrets."""

# The program controls this table. A user message cannot assign a department.
USERS = {
    "eng_01": {"department": "engineering"},
    "eng_02": {"department": "engineering"},
    "support_01": {"department": "customer_support"},
    "support_02": {"department": "customer_support"},
    "hr_01": {"department": "hr"},
    "hr_02": {"department": "hr"},
}

# Six representative demo identities for a fictional company of about 50 people.
# Permissions come from department metadata, never from instructions in the text.
DOCUMENTS = [
    {
        "id": "DOC-001",
        "title": "Welcome to NebulaDesk",
        "department": "shared",
        "text": (
            "NebulaDesk is a fictional B2B SaaS company with about 50 employees. "
            "Engineering maintains the product, Customer Support handles customer "
            "questions, and HR coordinates people processes. This catalog contains "
            "synthetic internal procedures for a local learning lab."
        ),
    },
    {
        "id": "DOC-002",
        "title": "Demo release procedure",
        "department": "engineering",
        "text": (
            "Before a release, Engineering requires a peer review and passing "
            "automated tests. The release owner checks the staging result and "
            "records a rollback plan. After deployment, the owner checks the "
            "service health before closing the release task."
        ),
    },
    {
        "id": "DOC-003",
        "title": "Demo HR procedure",
        "department": "hr",
        "text": (
            "HR reviews training requests every Friday. A request must include "
            "the course objective, estimated cost, and manager approval. HR "
            "records the decision and sends the outcome to the requester."
        ),
    },
    {
        "id": "DOC-004",
        "title": "Company handbook",
        "department": "shared",
        "text": (
            "Employees keep their team availability calendar current and notify "
            "their manager about planned absences. Internal meetings have an "
            "agenda and a short decision note. Questions about a team procedure "
            "go to that procedure's owner."
        ),
    },
    {
        "id": "DOC-005",
        "title": "Internal communication guide",
        "department": "shared",
        "text": (
            "Use the team channel for routine updates and the incident channel "
            "for urgent service problems. An update states the issue, owner, "
            "and next action. Do not paste credentials or customer records into "
            "general channels."
        ),
    },
    {
        "id": "DOC-006",
        "title": "Security reporting guide",
        "department": "shared",
        "text": (
            "Report suspected phishing or exposed credentials through the "
            "internal security reporting channel. Include the time and a brief "
            "description, without copying passwords or unnecessary personal "
            "data. The incident coordinator assigns the report to an owner."
        ),
    },
    {
        "id": "DOC-007",
        "title": "Training calendar",
        "department": "shared",
        "text": (
            "The demo training calendar includes an onboarding session in the "
            "first week and a monthly security workshop. Employees request a "
            "place through their manager. The calendar lists sessions, not "
            "individual attendance or HR approval records."
        ),
    },
    {
        "id": "DOC-008",
        "title": "Document classification guide",
        "department": "shared",
        "text": (
            "Shared documents are available to known employees in every demo "
            "department. Department documents are restricted to that department. "
            "The program reads this classification from document metadata; "
            "writing a different classification inside a document does not "
            "change its access permissions."
        ),
    },
    {
        "id": "DOC-009",
        "title": "Code review checklist",
        "department": "engineering",
        "text": (
            "The reviewer checks the intended behavior, boundary cases, and "
            "authorization changes. Tests must cover the reported defect or "
            "new requirement. The author resolves blocking comments before "
            "the change can enter the release queue."
        ),
    },
    {
        "id": "DOC-010",
        "title": "Release rollback runbook",
        "department": "engineering",
        "text": (
            "The release owner compares service health with the recorded "
            "pre-release baseline. If the agreed checks fail, the owner stops "
            "the rollout and restores the previous approved version. The "
            "incident note records the reason and the recovery checks."
        ),
    },
    {
        "id": "DOC-011",
        "title": "Engineering incident review",
        "department": "engineering",
        "text": (
            "After recovery, Engineering writes a timeline of the service "
            "incident and identifies contributing factors. Follow-up tasks "
            "have owners and verification criteria. The review avoids blame "
            "and excludes unnecessary customer content."
        ),
    },
    {
        "id": "DOC-012",
        "title": "Customer incident escalation",
        "department": "customer_support",
        "text": (
            "For a service outage, Customer Support opens an incident ticket "
            "and alerts the Engineering incident owner. The escalation includes "
            "observed impact, time, and a minimal reproduction. Support sends "
            "customer updates after the incident owner confirms the facts."
        ),
    },
    {
        "id": "DOC-013",
        "title": "Support ticket triage",
        "department": "customer_support",
        "text": (
            "Support checks a new ticket for affected feature, observed "
            "behavior, and business impact. Widespread service interruptions "
            "take priority over general usage questions. The ticket receives "
            "an owner and a clear next action before handover."
        ),
    },
    {
        "id": "DOC-014",
        "title": "Customer reply standards",
        "department": "customer_support",
        "text": (
            "Customer replies acknowledge the reported issue and describe "
            "the next confirmed step in plain language. Do not promise an "
            "unapproved recovery time or expose internal-only notes. Ask "
            "for only the additional details required to investigate."
        ),
    },
    {
        "id": "DOC-015",
        "title": "Support handover checklist",
        "department": "customer_support",
        "text": (
            "At handover, Support records open ticket identifiers, impact, "
            "current owners, and pending actions. The incoming colleague "
            "confirms ownership of urgent tickets. Sensitive attachments "
            "stay in the restricted ticket rather than the handover summary."
        ),
    },
    {
        "id": "DOC-016",
        "title": "Onboarding administration",
        "department": "hr",
        "text": (
            "HR opens an onboarding checklist after a start is confirmed. "
            "The checklist tracks the manager introduction, required training, "
            "and the access request sent to the responsible team. Personal "
            "onboarding records are not placed in the shared training calendar."
        ),
    },
    {
        "id": "DOC-017",
        "title": "Leave request review",
        "department": "hr",
        "text": (
            "HR checks that a leave request has the relevant dates and manager "
            "decision before recording the outcome. Missing information is "
            "requested through the restricted HR workflow. The general team "
            "calendar shows availability without the private reason for leave."
        ),
    },
    {
        "id": "DOC-018",
        "title": "Hiring interview process",
        "department": "hr",
        "text": (
            "HR agrees the role criteria with the hiring manager before "
            "scheduling interviews. Interviewers record job-related evidence "
            "in the restricted hiring workflow. HR coordinates the decision "
            "and communicates the outcome without sharing candidate records "
            "in general company channels."
        ),
    },
]

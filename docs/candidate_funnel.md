# Candidate Enrollment Funnel

## 1. Purpose

This document defines the lifecycle of a candidate from initial identification to final enrollment or dropout.

The funnel will be used by the targeting engine, campaign agent, communication channels, and enrollment agent to track candidate progress consistently.

The MVP will use a backend-controlled state machine. The LLM may interpret candidate replies and extract intent, but the backend is responsible for validating and executing state transitions.

## 2. Funnel Overview

The candidate lifecycle consists of the following stages:

```text
identified
    |
    v
contacted
    |
    v
replied
    |
    v
interested
    |
    v
registered
    |
    v
docs_uploaded
    |
    v
verified
    |
    v
oriented
    |
    v
enrolled
```

A candidate may also reach the `dropped` outcome from an eligible stage if they withdraw, become ineligible, or cannot proceed.

## 3. Stage Definitions

| Stage | Description | Entry condition |
|---|---|---|
| identified | Candidate has been selected by the targeting engine. | Candidate meets the targeting criteria. |
| contacted | An initial outreach attempt has been made. | Outreach message has been submitted to a channel provider. |
| replied | Candidate has responded to an outreach message. | An incoming reply is received. |
| interested | Candidate has expressed interest in the program. | Interest is confirmed from the candidate's response. |
| registered | Candidate has completed the registration process. | Required registration fields are submitted and validated. |
| docs_uploaded | Candidate has submitted the required documents. | Required document uploads are recorded. |
| verified | Candidate's submitted information and documents have been verified. | Verification is approved by the authorized process or administrator. |
| oriented | Candidate has completed the program orientation. | Orientation completion is recorded. |
| enrolled | Candidate has been formally enrolled in the program. | Enrollment eligibility and required checks are satisfied. |
| dropped | Candidate has exited the enrollment process. | Withdrawal, ineligibility, or another documented reason is recorded. |

## 4. State Transition Rules

| Current stage | Next stage | Trigger | Responsible component |
|---|---|---|---|
| identified | contacted | Initial outreach is initiated. | Campaign agent / channel layer |
| contacted | replied | Candidate sends a response. | Channel layer |
| replied | interested | Candidate expresses interest. | Enrollment agent |
| replied | dropped | Candidate declines or opts out. | Enrollment agent |
| interested | registered | Candidate completes registration. | Enrollment agent |
| registered | docs_uploaded | Required documents are submitted. | Enrollment agent |
| docs_uploaded | verified | Documents and details pass verification. | Backend / administrator |
| verified | oriented | Candidate completes orientation. | Backend / administrator |
| oriented | enrolled | Final enrollment requirements are satisfied. | Backend |
| Any eligible active stage | dropped | Candidate withdraws or is determined ineligible. | Enrollment agent / administrator |

Transitions must be validated by the backend. A candidate must not skip required stages without an explicitly defined exception and an audit record.

## 5. Handling Special Cases

### 5.1 No Response

- A candidate may receive a limited number of follow-up messages.
- Follow-ups must respect the campaign's configured frequency limits.
- No response must not automatically be treated as rejection.
- The candidate remains in the relevant outreach stage until the campaign's follow-up policy is exhausted.
- The system may record the outcome as `no_response` without changing the candidate's funnel stage.

### 5.2 Candidate Declines

- If a candidate explicitly declines participation, record the reason if provided.
- Mark the candidate as `dropped`.
- Do not send further campaign messages unless the candidate explicitly opts in again under the applicable consent policy.

### 5.3 Incomplete Registration

- If required registration information is missing, keep the candidate in the current stage.
- Send a reminder when appropriate.
- Record incomplete fields and reminder history.
- Do not mark the candidate as registered until required fields are validated.

### 5.4 Incomplete Documents

- If required documents are missing or invalid, keep the candidate in `registered`.
- Notify the candidate about the missing or invalid documents.
- Allow the candidate to submit corrected documents.
- Move to `docs_uploaded` only after all required documents have been submitted.

### 5.5 Verification Failure

- Record the verification result and reason.
- Allow correction or resubmission when permitted.
- Escalate unclear or disputed cases to an administrator.
- Do not mark the candidate as verified until approval is recorded.

### 5.6 Human Escalation

Escalate to a human administrator when:

- Candidate requests human assistance.
- Candidate disputes eligibility or verification results.
- The system cannot confidently interpret a response.
- Documents or registration information require manual review.
- An exception to the normal funnel is required.

### 5.7 Opt-Out

- Immediately record an opt-out request.
- Stop further promotional communication through the relevant channels.
- Record the opt-out event with its timestamp and source.
- Do not allow an LLM-generated response to override the opt-out restriction.

## 6. State Management Principles

1. The backend is the source of truth for candidate status.
2. The LLM can classify messages and extract candidate intent, but cannot directly modify database state.
3. Every state transition must be validated against the allowed transition rules.
4. Every transition must generate an event containing the candidate ID, previous state, new state, timestamp, and trigger.
5. Invalid transitions must be rejected and logged.
6. Candidate records must preserve their transition history.
7. Dropped candidates must have a recorded reason wherever available.
8. Opt-out and consent restrictions must be checked before sending any communication.

## 7. Funnel Events and Analytics

The system should record events independently of the candidate's current stage.

Suggested events:

| Event | Description |
|---|---|
| candidate_identified | Candidate selected by targeting engine. |
| outreach_sent | Message submitted to the communication provider. |
| outreach_delivered | Provider confirms message delivery. |
| outreach_failed | Message delivery or submission failed. |
| candidate_replied | Incoming candidate response received. |
| interest_confirmed | Candidate expresses interest. |
| registration_completed | Registration successfully submitted. |
| documents_submitted | Required documents submitted. |
| verification_completed | Verification result recorded. |
| orientation_completed | Orientation completion recorded. |
| candidate_enrolled | Candidate formally enrolled. |
| candidate_dropped | Candidate exits the funnel. |
| candidate_opted_out | Candidate requests no further communication. |
| human_escalation_created | Case assigned for human review. |

**Important:** `contacted` and `outreach_sent` are not equivalent to `outreach_delivered`. The system must track message delivery separately so that funnel analytics do not treat failed messages as successful contact.

## 8. Success Metrics

The following metrics will be used to evaluate the enrollment funnel:

| Metric | Formula |
|---|---|
| Delivery Rate | Delivered Messages / Sent Messages × 100 |
| Reply Rate | Candidates Replied / Candidates Contacted × 100 |
| Interest Rate | Interested Candidates / Candidates Replied × 100 |
| Registration Conversion | Registered Candidates / Interested Candidates × 100 |
| Enrollment Conversion | Enrolled Candidates / Registered Candidates × 100 |
| Dropout Rate | Dropped Candidates / Candidates Entering Funnel × 100 |

Metrics should use clearly defined time periods and unique candidate counts. Message-level metrics and candidate-level metrics must not be mixed.

## 9. MVP Scope

For the initial implementation:

- Implement the funnel as a backend-controlled state machine.
- Store candidate status and transition history in PostgreSQL.
- Support the stages defined in this document.
- Record outreach and response events separately from funnel status.
- Support opt-out and human escalation.
- Use mock communication responses initially if the WhatsApp integration is not available.
- Integrate the LLM for reply classification and FAQ handling, not unrestricted state changes.

Advanced features such as automated document OCR, complex eligibility workflows, multi-program enrollment, and predictive dropout analysis are outside the initial MVP scope.

## 10. Open Decisions

- Final program-specific registration fields.
- Required documents and verification criteria.
- Maximum number and frequency of follow-up messages.
- Official enrollment and orientation procedures.
- Whether candidates can re-enter the funnel after dropping out.
- Final WhatsApp provider and sandbox configuration.

These decisions must be confirmed using official program requirements before real candidate outreach begins.
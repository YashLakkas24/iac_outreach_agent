Product Requirements Document (PRD)
Automated Outreach & Enrollment Agent
Field	Value
Project	IAC Outreach Agent
Problem area	Automated Outreach & Enrollment Agents: Targeting and Nurturing
Document status	Draft for MVP implementation
Version	0.1
Last updated	29 December 2026
Primary pilot states	Maharashtra, Rajasthan, Uttar Pradesh
Initial communication channel	WhatsApp (with a mock adapter available for development)
1. Problem statement
Identifying suitable candidates, contacting them, answering their questions, and guiding them through enrollment can involve repetitive manual work. Outreach teams may need to combine information from multiple sources, prepare messages for different audiences, follow up with candidates, answer recurring program questions, and manually track each candidate's progress.

The project will build an outreach and enrollment workflow that helps an administrator identify relevant candidate segments, prepare and approve outreach campaigns, handle candidate replies, answer common questions using an IAC-specific knowledge base, and guide interested candidates through a consistent enrollment process.

The system is intended to assist the outreach team. It is not intended to make unreviewed eligibility decisions, send uncontrolled bulk messages, or replace human judgment for exceptional cases.
2. Product objective
Build a working MVP that demonstrates an end-to-end candidate journey:
1. Prepare and validate candidate and regional data.
2. Identify a relevant pilot audience using explainable targeting rules.
3. Generate outreach content suited to the selected audience and language.
4. Allow an administrator to review and approve the campaign.
5. Send or simulate outreach through a channel adapter.
6. Interpret candidate replies and answer common program questions using the IAC FAQ knowledge base.
7. Move candidates through a backend-controlled enrollment workflow.
8. Record events and show basic campaign and enrollment metrics in an admin dashboard.
The MVP should prove that these components work together as one reliable workflow. Sophisticated autonomous-agent behavior and predictive machine learning are not prerequisites for demonstrating the core value.
3. Scope and rollout
3.1 MVP geography
The broader project is expected to account for 15 states. The proposed state list and its regional distribution are documented in docs/state_selection.md and remain subject to confirmation by the project coordinator or IAC stakeholder.

The MVP will initially operate in three pilot states:
- Maharashtra: supports Marathi-language validation and provides a practical first pilot.
- Rajasthan: supports Hindi-language validation and provides a second regional context.
- Uttar Pradesh: supports Hindi-language validation and provides a larger, diverse pilot geography.
The state selection is a project-planning assumption, not a claim that IAC has officially selected these states. The remaining proposed states are outside the first  release.
3.2 Initial program
The MVP will use one upskilling or mentorship program as its demonstration program. Until official program details and approval are provided, program name, eligibility criteria, dates, benefits, required documents, and other program-specific details must be clearly labeled as mock/demo data.

The system must not present mock details as official IAC commitments. Replacing the mock configuration with verified program data should not require rewriting the core workflow.
3.3 Initial languages
- English
- Hindi
- Marathi
The MVP should support language selection for campaign content and candidate conversations. Language detection may be assisted by an LLM, but the detected language should be treated as a suggestion when confidence is low. Candidates should be able to request another supported language.
3.4 Initial channel
WhatsApp is the preferred first channel. Development must also support a mock channel adapter so the full workflow can be tested without live WhatsApp credentials, approved templates, or sandbox access.

The channel layer should be designed so email or SMS can be added later without changing the enrollment state machine. Live channel use is conditional on account access, platform permissions, template approval, and applicable consent requirements.
4. Users and roles
4.1 Outreach administrator
The administrator configures a program and campaign, reviews target segments and generated messages, approves or rejects campaigns, monitors delivery and conversion metrics, and handles exceptions that require human intervention.
4.2 Candidate
The candidate receives an outreach message, chooses whether to engage, asks questions, indicates interest, and completes the registration and enrollment steps that apply to the program.
4.3 Community champion / outreach operator
A community champion or outreach operator may help candidates understand the program, validate information, assist with incomplete registrations, and escalate issues to an administrator. This role may be combined with the administrator role in the first MVP, but the workflow should allow it to be separated later.
4.4 System operator
The system operator configures integrations, manages deployment secrets, monitors application health, and investigates technical failures. This is an operational role, not a campaign-approval role.
5. User journeys
5.1 Administrator journey
1. Select the configured demonstration program and pilot geography.
2. Review imported data, source information, and data-quality warnings.
3. Apply targeting filters and inspect the resulting candidate segment.
4. Generate campaign message variants for the required language or languages.
5. Review the audience, message, consent status, and estimated send count.
6. Approve the campaign before any live dispatch.
7. Monitor message events, replies, registrations, and enrollment progress.
8. Review candidates or conversations flagged for human assistance.
5.2 Candidate journey
1. Receive an outreach message through the configured channel.
2. Reply, ask a question, decline, or opt out.
3. Receive an answer to common program questions from the approved IAC knowledge base.
4. Indicate interest and receive the next registration instructions.
5. Submit the required registration information and, where applicable, permitted supporting documents.
6. Have information reviewed through explicit backend workflow rules and/or an authorized human reviewer.
7. Receive the next-step or enrollment confirmation message.
A candidate who declines or opts out must not continue receiving campaign messages. A candidate with an ambiguous request, unsupported question, or exception must be routed to a human rather than pushed through an automated decision.
6. Functional requirements
Priorities:
- P0: required for the MVP demonstration.
- P1: desirable for a complete pilot, but may follow the first working vertical slice.
- P2: later enhancement.
6.1 Data ingestion and quality
ID	Priority	Requirement	Acceptance criteria
FR-01	P0	The system shall ingest the candidate and regional datasets selected for the MVP.	An administrator or operator can run the ingestion process and see the number of accepted and rejected records.
FR-02	P0	The system shall retain source metadata for imported regional indicators.	Each indicator records its source, geography level, reference period/year, and retrieval or publication details where available.
FR-03	P0	The system shall validate required fields and normalize supported geography and language values.	Invalid or unmapped records are reported; they are not silently treated as valid.
FR-04	P0	The system shall distinguish state-level indicators from district-level indicators and expose approved scoring fallbacks.	Raw state-level values remain state-level observations and are never written as district-level source records. An approved scoring-only fallback may supply a missing district feature only with is_imputed=true, imputation_method, source_geography_level, source reference period and evidence URL; direct district values take precedence.
FR-05	P1	The system shall support repeatable ingestion runs.	Re-running an ingestion does not create uncontrolled duplicates; the run and its outcome can be inspected.
6.2 Targeting and segmentation
ID	Priority	Requirement	Acceptance criteria
FR-06	P0	The system shall allow an administrator to filter the candidate audience by supported pilot state and available program-relevant attributes.	The resulting audience can be previewed before campaign creation.
FR-07	P0	The system shall apply explicit eligibility and exclusion rules configured for the demonstration program.	Each included or excluded candidate has a recorded reason or rule outcome.
FR-08	P0	The system shall exclude candidates who have opted out or lack the required permission for the selected channel.	Such candidates cannot be included in a live campaign send list.
FR-09	P1	The system shall provide an explainable relevance score or priority band for candidate follow-up.	The score is based on documented, program-relevant rules and its contributing factors can be inspected.
FR-10	P2	The system may support clustering or predictive ranking after data quality and baseline targeting are validated.	Any later model is evaluated against a documented baseline and does not make opaque eligibility decisions.
The MVP should begin with deterministic filters and transparent rules. Clustering or machine-learning scores must not be used to conceal missing data or to infer sensitive personal characteristics.
6.3 Campaign creation and approval
ID	Priority	Requirement	Acceptance criteria
FR-11	P0	The system shall generate campaign message drafts for English, Hindi, and Marathi.	The draft is associated with a program, audience segment, language, and campaign.
FR-12	P0	Generated content shall use only verified program facts or explicitly labeled demo content.	The administrator can inspect and edit the message before approval. Unsupported benefits, dates, eligibility claims, or guarantees are not invented.
FR-13	P0	The system shall require administrator approval before a live campaign is dispatched.	A draft or rejected campaign cannot be sent through the live adapter. Approval records the approver and timestamp.
FR-14	P0	The system shall show the intended audience size and channel-consent eligibility before dispatch.	The administrator sees the final eligible recipient count before approving a send.
FR-15	P1	The system shall support campaign status and basic scheduling.	Campaigns have visible draft, approved, sending, completed, failed, or cancelled states.
6.4 Channel communication
ID	Priority	Requirement	Acceptance criteria
FR-16	P0	The system shall expose a channel abstraction for sending and receiving messages.	The enrollment workflow does not depend directly on a specific WhatsApp SDK or provider.
FR-17	P0	The system shall provide a mock channel adapter.	A developer can simulate sending, delivery outcomes, inbound replies, and failures without contacting real candidates.
FR-18	P0	The system shall record message attempts and provider or mock delivery events.	Each event is linked to the campaign, candidate, channel, and relevant message identifier where available.
FR-19	P0	The system shall process candidate opt-out requests.	An opt-out is persisted and blocks subsequent campaign sends through every supported channel, subject to the configured consent policy.
FR-20	P1	The system shall integrate with a live WhatsApp provider or approved sandbox when access is available.	The integration passes a controlled test using approved recipients/templates and records provider responses.
FR-21	P1	The system shall prevent duplicate sends caused by retried jobs or repeated webhook delivery.	A repeated event or job with the same idempotency key does not create a second outbound message or duplicate state transition.
Delivery status is separate from the candidate funnel. For example, a send attempt may be sent, delivered, failed, or read without automatically changing the candidate's enrollment stage.
6.5 Candidate conversation and FAQ assistant
ID	Priority	Requirement	Acceptance criteria
FR-22	P0	The system shall accept and associate inbound replies with the correct candidate and conversation.	An inbound message is stored with its channel, timestamp, and conversation/candidate association.
FR-23	P0	The system shall identify common intents such as asking for program information, expressing interest, declining, requesting human help, and opting out.	The detected intent and confidence or review status are recorded.
FR-24	P0	The system shall use the IAC-specific FAQ/RAG service to answer program questions.	Answers are based on the configured IAC knowledge base; retrieved source references are preserved when provided by the RAG service.
FR-25	P0	The system shall avoid inventing answers when the knowledge base does not contain sufficient information.	The candidate receives a clear fallback response and the conversation is flagged for human follow-up.
FR-26	P0	The system shall escalate uncertain, sensitive, complaint-related, or exceptional conversations to a human.	The escalation reason and current conversation state are visible to an authorized operator.
FR-27	P1	The system shall support language-aware replies in English, Hindi, and Marathi.	The response uses the candidate's selected or reliably detected language; candidates can change their language preference.
The IAC FAQ knowledge base must be maintained separately from unrelated project or demonstration corpora. The RAG service is an information assistant, not the authority for eligibility, identity verification, or enrollment state transitions.
6.6 Registration and enrollment workflow
ID	Priority	Requirement	Acceptance criteria
FR-28	P0	The system shall maintain a persisted candidate funnel state.	Each candidate has one current funnel state and a history of state changes.
FR-29	P0	The system shall validate state transitions through backend rules.	Invalid transitions are rejected and recorded; an LLM cannot directly set arbitrary enrollment states.
FR-30	P0	The system shall collect only the registration fields required by the configured demonstration program.	Required and optional fields are explicitly configured; unnecessary sensitive information is not requested.
FR-31	P1	The system shall track required document submission and review status when the program requires documents.	Document status is recorded separately from the candidate's conversation and message-delivery status. The MVP must not request Aadhaar numbers or other highly sensitive identifiers unless specifically authorized and justified.
FR-32	P0	The system shall allow an authorized human to verify or reject submitted registration information.	Reviewer, timestamp, outcome, and reason are recorded.
FR-33	P0	The system shall record enrollment completion or a drop outcome with a reason.	A candidate is not automatically marked as dropped solely because a fixed amount of time has passed.
FR-34	P0	The system shall preserve an audit trail of enrollment state changes.	Each transition records previous state, new state, trigger, timestamp, and actor or system component.
6.7 Analytics and administration
ID	Priority	Requirement	Acceptance criteria
FR-35	P0	The system shall expose a basic admin dashboard for campaign and funnel monitoring.	The dashboard shows campaign counts, message outcomes, candidate counts by funnel state, and conversion metrics.
FR-36	P0	The system shall calculate funnel metrics from persisted events and state history.	Metric definitions and denominators are documented; results can be traced to underlying records.
FR-37	P1	The system shall support filtering metrics by campaign, pilot state, language, and date range where data is available.	Filters update the displayed counts without changing source records.
FR-38	P1	The system shall expose failed jobs, integration errors, and human-escalation queues to an authorized operator.	Operational failures are visible and can be investigated without inspecting raw database tables.
7. Candidate funnel and state model
The MVP uses the following primary funnel states:

identified → contacted → replied → interested → registered → docs_uploaded → verified → oriented → enrolled

A candidate may instead reach dropped from an applicable stage, with an explicit reason and timestamp.
State	Meaning / entry condition
identified	Candidate record exists and is available for review by the targeting process.
contacted	At least one outreach message has been accepted for sending. Delivery status is tracked separately.
replied	A candidate has sent a meaningful inbound reply. An opt-out or unrelated automated response should be classified separately where appropriate.
interested	Candidate has explicitly indicated interest or requested to proceed.
registered	Required registration information has been submitted.
docs_uploaded	Required supporting documents have been submitted, if the program requires them.
verified	An authorized reviewer or an explicitly configured verification process has completed verification.
oriented	Candidate has completed the configured orientation step.
enrolled	Candidate has met the configured completion conditions and enrollment is confirmed.
dropped	Candidate has declined, withdrawn, become ineligible, or otherwise exited; a reason is mandatory.
The implementation must define permitted transitions and triggers in a separate workflow specification or code-level transition table. The LLM may classify a reply or recommend a next action, but the backend validates and executes the state transition. A candidate's silence alone must not automatically produce a dropped state.
8. Non-functional requirements
ID	Requirement	MVP acceptance target
NFR-01	Security	Secrets are stored outside source control. Protected admin operations require authentication and role checks before live use.
NFR-02	Privacy and data minimization	Store only fields required for targeting, communication, registration, and reporting. Document the purpose and retention policy for personal data.
NFR-03	Consent and communication safety	Live outreach is restricted to candidates with recorded permission for the selected channel. Opt-out is honored and audited.
NFR-04	Reliability	Background sends and webhook processing are retry-safe; idempotency prevents duplicate messages and transitions.
NFR-05	Observability	Important actions, failures, state transitions, and integration events are logged with correlation identifiers. Avoid logging secrets or unnecessary personal content.
NFR-06	Data integrity	Candidate identity, campaign membership, message events, and funnel history use stable identifiers and database constraints where appropriate.
NFR-07	Maintainability	Targeting, campaign generation, channels, enrollment, analytics, and RAG integration are modular components. They may run in one application for the MVP; separate microservices are not required.
NFR-08	Performance	Non-LLM API operations should target a p95 response time below 2 seconds under the small pilot dataset. External LLM and channel-provider latency is measured separately.
NFR-09	Language quality	Generated Hindi and Marathi content must be reviewed during testing by competent speakers before live use. Machine translation alone is not sufficient approval.
NFR-10	Explainability	Targeting inclusion/exclusion, verification outcomes, and funnel transitions must have inspectable reasons.
NFR-11	Accessibility and usability	Admin screens should present clear labels, status descriptions, validation errors, and readable tables on common laptop displays.
NFR-12	Portability	Local development should be reproducible using documented environment setup and container configuration where practical.
The numerical performance target is a provisional MVP engineering target, not a production service-level commitment. It should be revisited after a representative workload is measured.
9. Success metrics
All metrics must be calculated from persisted campaign/message events and candidate funnel history. The reporting period, campaign scope, and denominator must be visible.
Metric	Definition
Delivery rate	Delivered messages ÷ messages accepted for sending. Report failed/unknown outcomes separately.
Reply rate	Candidates who replied ÷ candidates with a delivered message. Count candidates, not individual messages.
Interest rate	Candidates marked interested ÷ candidates who replied.
Registration conversion	Candidates registered ÷ candidates marked interested.
Enrollment conversion	Candidates enrolled ÷ candidates registered.
Dropout rate	Candidates marked dropped ÷ candidates who entered the selected funnel cohort. State the cohort and observation window.
FAQ resolution rate	Eligible FAQ conversations resolved without human escalation ÷ eligible FAQ conversations. Define what counts as resolved before reporting this metric.
Human escalation rate	Conversations escalated to a human ÷ conversations handled by the assistant.
Opt-out rate	Candidates opting out ÷ candidates contacted in the selected campaign/cohort.
The first MVP milestone is to produce correct, reproducible metrics from a small test campaign. Numerical business targets should be set only after baseline data and program expectations are available; do not invent conversion targets for the demo.
10. Out of scope for the MVP
- Launching campaigns across all 15 proposed states at once.
- Supporting multiple live programs with complex eligibility rules.
- Production-scale bulk messaging or guaranteed delivery throughput.
- Fully autonomous campaign approval or autonomous eligibility decisions.
- Using an LLM as the source of truth for program facts, candidate eligibility, identity checks, or enrollment completion.
- Predictive ML models or clustering as mandatory prerequisites for targeting.
- Advanced multi-touch campaign optimization and automated A/B testing.
- Full CRM replacement, payment processing, or integrations with external government identity systems.
- Collecting Aadhaar numbers, biometrics, bank details, or other highly sensitive information for the demonstration.
- A polished public-facing web portal or native mobile application.
- Production compliance certification or a claim of legal/regulatory compliance without review by the responsible organization.
11. Assumptions and dependencies
11.1 Assumptions
- The proposed 15-state list is provisional until confirmed by the coordinator or IAC stakeholder.
- Maharashtra, Rajasthan, and Uttar Pradesh are the initial pilot states for implementation and testing.
- A single mock upskilling/mentorship program will be used until official program information is supplied and approved.
- Publicly available regional indicators may be used for exploratory targeting, but each indicator's geography level, source, and reference year must be preserved.
- State-level raw indicators remain state-level observations. An explicitly approved scoring-only fallback may be joined to district scoring features with an imputation flag and source geography/reference-period provenance; it must never be written as a district-level source observation.
- The initial channel will be tested with a mock adapter; live WhatsApp use depends on access and approval.
- The IAC FAQ assistant will use a dedicated IAC knowledge base and a separately maintained RAG service.
11.2 Dependencies
- Confirmation of the 15 target states and pilot-state scope by the project coordinator.
- Verified program description, eligibility criteria, application process, schedule, and approved messaging content before any real campaign.
- Candidate data with a documented source, collection purpose, permitted use, and suitable communication consent.
- Access to the required regional datasets and any associated terms or download permissions.
- WhatsApp Business/sandbox access, approved templates, and webhook configuration for live-channel testing.
- Availability and agreed request/response contract of the IAC FAQ/RAG service.
- Human reviewers or outreach operators for verification and escalated conversations.
12. Risks and mitigations
Risk	Impact	Mitigation
Official program information is unavailable or incomplete.	The assistant may provide inaccurate details or campaigns may misrepresent the program.	Use clearly labeled demo data; constrain answers to the approved knowledge base; require human approval before live use.
District-level data is missing, old, or inconsistent.	Targeting may create false precision or unfair comparisons.	Preserve raw source geography and reference period; expose missingness; exclude features without comparable 15-state coverage; allow only approved scoring-layer fallbacks with explicit imputation flags and provenance.
WhatsApp sandbox or provider access is delayed or restricted.	Live outreach cannot be demonstrated.	Build and test a mock adapter first; keep provider-specific code behind the channel interface.
Candidate consent is missing or unclear.	Unwanted messaging and privacy/reputation risks.	Require channel-specific consent for live sends; record its source and timestamp; enforce opt-out checks before dispatch.
LLM produces unsupported program claims or misclassifies a reply.	Candidate confusion or incorrect workflow progression.	Use RAG for grounded FAQ answers, confidence/fallback handling, human escalation, and backend-controlled state transitions.
Duplicate webhooks or job retries occur.	Candidates may receive repeated messages or inconsistent funnel updates.	Use idempotency keys, event deduplication, and transactional state updates.
Hindi or Marathi messages are unnatural or inaccurate.	Lower trust and poor candidate experience.	Review templates and generated samples with competent speakers before live use.
The project RAID log in docs/RAID.md remains the source of truth for actively tracked risks, assumptions, issues, dependencies, owners, and review dates.
13. Proposed technical boundaries
The MVP should be implemented as a modular application. The folder structure may separate logical components without requiring each component to be deployed as an independent microservice.
- Targeting: data validation, filtering, eligibility rules, and explainable prioritization.
- Campaign: message drafting, language variants, campaign configuration, and approval workflow.
- Channels: provider-neutral send/receive interface, mock adapter, and later WhatsApp adapter.
- Enrollment agent: conversation intent handling, tool orchestration, and requests to the backend workflow.
- Enrollment domain logic: deterministic state machine and validation rules; this remains the source of truth for funnel state.
- Analytics: event capture, metric calculation, and admin dashboard data.
- RAG integration: client for the separate IAC FAQ service. Retrieved content is evidence for answers, not permission to alter candidate records.
- Shared infrastructure: PostgreSQL for application records and event history; Redis/task queue if asynchronous jobs are needed.
A single orchestrated workflow with tools is preferred for the MVP over multiple independent autonomous agents. Use an LLM where language understanding or response drafting is useful; use ordinary backend code for permissions, eligibility, consent, persistence, and state transitions.
14. MVP release acceptance checklist
The MVP is ready for its first end-to-end demonstration when all P0 items below are complete:
- [ ] The three pilot states and one demonstration program are configured; mock program details are visibly labeled.
- [ ] The selected input datasets can be ingested, validated, and traced to their sources.
- [ ] The targeting process produces a previewable audience and explains inclusion/exclusion decisions.
- [ ] Opted-out or non-consenting candidates are excluded from live send eligibility.
- [ ] The administrator can generate, edit, and approve campaign messages.
- [ ] The mock channel can simulate an outbound message, delivery result, inbound reply, and failure.
- [ ] The candidate can ask an FAQ question and receive a grounded answer or a safe human-escalation fallback.
- [ ] Candidate enrollment transitions are validated and persisted by backend logic.
- [ ] The administrator can review a candidate and record a verification or drop outcome with a reason.
- [ ] Campaign events and funnel state history are sufficient to calculate the defined metrics.
- [ ] The dashboard displays the basic campaign and funnel metrics.
- [ ] A complete thin vertical slice is demonstrated: candidate selected → message sent/simulated → candidate replies → FAQ/conversation handled → registration → verification → enrollment → dashboard updated.
- [ ] No real candidate is contacted during the demo unless the program information, consent, channel access, and message approval requirements have been satisfied.
15. Open questions requiring stakeholder confirmation
1. Is the proposed 15-state list correct, or has IAC/coordinator supplied an official list?
2. Are Maharashtra, Rajasthan, and Uttar Pradesh acceptable pilot states?
3. What is the official program name, objective, eligibility criteria, duration, benefits, and enrollment process?
4. What candidate data is available, who collected it, and what consent/permissions cover outreach?
5. Which WhatsApp Business provider or sandbox should be used, and are approved templates available?
6. Which documents, if any, are genuinely required for enrollment, and who verifies them?
7. Who is responsible for human escalation, candidate verification, and final enrollment approval?
8. What retention period and access policy should apply to candidate and conversation data?
Until these questions are answered, implementation should use the documented assumptions and mock data, and must not initiate real candidate outreach.
Related project documents
- docs/RAID.md — assumptions, risks, issues, dependencies, owners, and review dates.
- docs/state_selection.md — proposed 15-state coverage and pilot-state rationale.
- docs/data_inventory.md — candidate/regional data sources, indicators, geography level, and usability status.
- docs/candidate_funnel.md — detailed funnel transitions, triggers, and failure cases.
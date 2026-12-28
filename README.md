# IAC Outreach Agent

**Automated Outreach & Enrollment Agents: Targeting and Nurturing**  
**Initiative:** IAC Vision 2030  
**Project status:** Early development / foundation phase

IAC Outreach Agent is being developed as a data-driven workflow to help outreach teams identify relevant candidates, prepare targeted campaign content, manage candidate conversations, and track progress through program enrollment.

> **Current implementation note:** The repository is currently focused on the database and data-foundation work. The complete outreach and enrollment workflow described below is the planned system architecture, not a claim that all components are already implemented.

## 1. Problem

Outreach teams may need to combine demographic and education data, identify suitable candidate groups, prepare localized messages, answer repeated program questions, follow up with candidates, and manually track enrollment progress. These activities can become difficult to coordinate across regions, languages, and communication channels.

The project aims to provide a common workflow for:

- **Targeting:** use regional indicators and program criteria to identify and prioritize relevant candidate groups.
- **Campaign preparation:** generate message variants and supporting content for different personas and languages, with human review before release.
- **Outreach and nurturing:** send or simulate communication through channel adapters and manage candidate replies.
- **Enrollment tracking:** guide candidates through defined stages and keep a record of status changes.
- **Analytics:** measure outreach delivery, replies, interest, registration, and enrollment conversion.

The initial pilot is planned around Maharashtra, Rajasthan, and Uttar Pradesh. This state selection is a working proposal and is pending confirmation from the project coordinator.

## 2. Architecture

The intended workflow separates data preparation, targeting, campaign approval, communication, and enrollment state management.

```mermaid
flowchart TD
    A["Raw regional datasets<br/>Census 2011 and NFHS-5"] --> B["Data inspection, cleaning<br/>and district normalization"]
    B --> C[("PostgreSQL<br/>regional indicators and source metadata")]
    D["Program information<br/>and candidate records"] --> E[Targeting and segmentation]
    C --> E
    E --> F[Campaign and content generation]
    F --> G[Human review and approval]
    G --> H["Channel adapters<br/>mock first, provider integrations later"]
    H --> I[Candidate conversations]
    I --> J["Enrollment workflow<br/>backend-controlled state machine"]
    J --> K[("PostgreSQL<br/>candidates, messages, enrollment history")]
    K --> L[Events and funnel analytics]
```

### Component responsibilities

| Component | Responsibility | Current state |
|---|---|---|
| Data foundation | Inspect regional sources, normalize district records, preserve source and reference-year information. | Raw Census and NFHS-5 files are present; processing is pending. |
| PostgreSQL database | Store geography, source metadata, indicators, candidates, campaigns, communications, and enrollment records. | Schema and SQLAlchemy model files are present; alignment and migration setup remain to be completed. |
| Targeting and segmentation | Rank or group regions/candidates using available indicators and program criteria. | Planned; not implemented. |
| Campaign/content generation | Prepare localized message variants, call scripts, and poster copy. | Planned; not implemented. |
| Channel layer | Isolate provider-specific sending behind adapters; begin with a mock adapter. | Planned; no live channel integration is implemented. |
| Conversation and enrollment workflow | Interpret replies while keeping enrollment transitions under backend control. | Designed in project documentation; not implemented. |
| Analytics | Track delivery and candidate-level funnel conversion. | Planned; not implemented. |

### Design principles

- PostgreSQL is the system of record for application data.
- Data source, reference year, and geographic level must remain traceable.
- State-level indicators must not be represented as district-level measurements.
- The backend, not the LLM, validates enrollment state transitions.
- Consent and opt-out checks must happen before any real outbound communication.
- Campaign content should be reviewed by a human before a campaign is activated.
- Mock communication must be distinguishable from real provider sends.

## 3. Tech stack

- **Language:** Python
- **Database:** PostgreSQL
- **Database access:** SQLAlchemy 2.x, synchronous sessions
- **Database driver:** Psycopg 3
- **API framework (planned):** FastAPI
- **Data processing (planned):** Pandas and Python data-preparation scripts

## 4. How to run the current repository

### Prerequisites

- Python 3.11 or newer
- PostgreSQL 13 or newer
- Git

### 1. Clone the repository

```bash
git clone https://github.com/YashLakkas24/iac_outreach_agent.git
cd iac_outreach_agent
```

### 2. Create and activate a virtual environment

**Windows PowerShell:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Create a PostgreSQL database

For example, from `psql`:

```sql
CREATE DATABASE iac_outreach;
```

### 5. Configure the database connection

Copy the example environment file.

**Windows PowerShell:**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**

```bash
cp .env.example .env
```

Edit `.env` and set the connection string for your local PostgreSQL credentials:

```env
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/iac_outreach
```

Do not commit `.env` or real credentials.

### 6. Test the database connection

```bash
python -m app.db.test_db
```

Expected output when the connection succeeds:

```text
Database connected successfully!
```

This command is a **connectivity smoke test**. It executes `SELECT 1`; it does not test API endpoints or confirm that every application table and workflow is ready.

> **Database schema note:** SQLAlchemy models are the ORM mapping, and Alembic is the intended schema migration mechanism. Alembic configuration and revision files are present, but the current revision history is not a clean, self-contained initial schema: the first revision alters indexes and columns on tables it does not create. Do not run `alembic upgrade head` against a fresh database until the migration history is reconciled. `database/schema.sql` is a design/reference script, not a substitute for versioned migrations. Before rebuilding existing revisions, confirm whether any database has already applied or been stamped with them.

## 5. Repository layout

```text
iac_outreach_agent/
├── app/
│   └── db/
│       ├── __init__.py
│       ├── database.py       # SQLAlchemy engine and session dependency
│       ├── models.py         # SQLAlchemy ORM models
│       └── test_db.py        # Database connectivity smoke test
├── data/
│   └── raw/
│       ├── census/           # Census 2011 source workbook
│       └── nfhs/             # NFHS-5 district factsheet workbook
├── database/
│   └── schema.sql            # PostgreSQL schema reference script
├── docs/                     # PRD, data inventory, database and funnel design
├── integrations/
│   └── rag_client.py         # Integration placeholder
├── .env.example
├── requirements.txt
└── README.md
```

## 6. Current status

### Completed foundation

- Initial project requirements and MVP scope documented.
- Candidate enrollment funnel and state-selection proposal documented.
- PostgreSQL schema design created.
- SQLAlchemy ORM models created.
- PostgreSQL connection configured and a connectivity smoke test added.
- Census 2011 and NFHS-5 raw Excel files added under `data/raw/`.

### In progress

- Inspecting source workbooks, columns, missing values, and district-name consistency.
- Preparing a merged district-level indicator dataset with source and reference-year provenance.
- Reconciling SQLAlchemy models with the SQL schema.
- Reconciling the existing Alembic revision history before using it on a fresh or existing database.
- Confirming the proposed pilot states and availability of official IAC program information.

### Not implemented yet

- District data preparation and loading pipeline.
- Targeting/scoring and segmentation engine.
- FastAPI application entrypoint and API endpoints.
- Campaign generation, content review, and A/B testing workflow.
- Mock and live communication adapters (WhatsApp, email, SMS, and voice).
- Candidate conversation and enrollment workflow.
- Analytics dashboard and funnel reporting.

## 7. Project documentation

- [`docs/PRD.md`](docs/PRD.md): product requirements and MVP scope.
- [`docs/data_inventory.md`](docs/data_inventory.md): identified data sources, granularity, and limitations.
- [`docs/state_selection.md`](docs/state_selection.md): proposed 15-state coverage and initial pilot states.
- [`docs/candidate_funnel.md`](docs/candidate_funnel.md): candidate lifecycle and enrollment transition rules.
- [`docs/database_design.md`](docs/database_design.md): logical database design.
- [`docs/physical_database_design.md`](docs/physical_database_design.md): PostgreSQL table and constraint design.
- [`docs/RAID.md`](docs/RAID.md): assumptions, risks, issues, and dependencies.

## 8. Scope and readiness

This repository is an early-stage implementation of the data and database foundation for the IAC outreach workflow. It is not yet ready for real candidate outreach or production enrollment operations. Real communication should only be enabled after official program information, provider access, consent handling, opt-out enforcement, human approval, and end-to-end workflow testing are in place.

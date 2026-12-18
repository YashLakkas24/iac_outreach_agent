# Target State Selection

**Project:** Automated Outreach & Enrollment Agents  
**Initiative:** IAC Vision 2030  
**Document Type:** State Selection and Pilot Scope  
**Status:** Proposed - Pending Coordinator Confirmation  
**Last Updated:** 18 December 2026

---

## 1. Objective

The project problem statement requires the system to analyze demographic, economic, educational, and regional skill data across 15 Indian states.

However, the problem statement does not explicitly identify the 15 states.

Until confirmation is received from the project coordinator, this project will use a proposed list of 15 states covering different geographical regions of India.

The selected states will provide the geographical scope for the eventual targeting and outreach platform.

## 2. Proposed Selection of 15 States

| Region | State | Coverage |
|---|---|---|
| West | Maharashtra | Full scope |
| West | Gujarat | Full scope |
| West | Rajasthan | Full scope |
| North | Uttar Pradesh | Full scope |
| North | Haryana | Full scope |
| Central | Madhya Pradesh | Full scope |
| South | Karnataka | Full scope |
| South | Tamil Nadu | Full scope |
| South | Telangana | Full scope |
| South | Andhra Pradesh | Full scope |
| East | Bihar | Full scope |
| East | West Bengal | Full scope |
| East | Odisha | Full scope |
| East | Jharkhand | Full scope |
| Northeast | Assam | Full scope |

**Total: 15 states**

This selection provides geographical coverage across western, northern, central, southern, eastern, and northeastern India.

**Note:** This is a project assumption, not an officially confirmed IAC state list. The selection may change following coordinator confirmation.

## 3. Pilot State Selection

Although the platform is intended to cover all 15 states, initial data collection, targeting development, and outreach testing will focus on three pilot states.

The selected pilot states are:

1. Maharashtra
2. Rajasthan
3. Uttar Pradesh

### 3.1 Maharashtra - Primary Pilot State

**Reasons for selection:**

- Marathi language can be manually reviewed and validated during outreach message generation.
- Maharashtra provides a suitable starting point for testing regional targeting and localization.
- Census and NFHS datasets provide district-level demographic and household indicators.
- An NSDC district-wise skill-gap study is available for historical regional context.

**Initial scope:** Validate district-level data ingestion, demographic indicators, and Marathi outreach content.

### 3.2 Rajasthan - Pilot State

**Reasons for selection:**

- Hindi can be used and manually validated for outreach content.
- Rajasthan provides a different geographical and regional context from Maharashtra.
- Census and NFHS datasets provide district-level indicators.
- An NSDC district-wise skill-gap study is available for historical regional context.

**Initial scope:** Test whether the same data-processing and targeting pipeline works across a different state.

### 3.3 Uttar Pradesh - Pilot State

**Reasons for selection:**

- Hindi outreach content can be manually reviewed and validated.
- Uttar Pradesh provides a geographically and demographically diverse testing environment.
- Census and NFHS provide district-level indicators.
- An NSDC district-wise skill-gap study is available for historical regional context.

**Initial scope:** Test the targeting pipeline across a larger and more diverse district set.

## 4. Pilot Selection Criteria

The pilot states were selected using the following criteria:

| Criterion | Importance | Evaluation |
|---|---|---|
| Data availability | High | Availability of official demographic and educational datasets |
| Language validation | High | Ability to manually validate generated regional messages |
| Geographic diversity | High | Different regional and district characteristics |
| Skill development relevance | High | Availability of educational and historical skill-gap indicators |
| Implementation feasibility | High | Ability to collect, process, and validate data within the project timeline |

The pilot selection is based on initial feasibility and language validation, not on a completed impact-score analysis.

Actual district prioritization will be performed after data collection and validation.

## 5. Implementation Scope

Development will follow two levels:

**Phase 1 - Pilot Implementation**

- Maharashtra
- Rajasthan
- Uttar Pradesh

The initial data pipeline and targeting system will be developed and tested using these three states.

**Phase 2 - Geographic Expansion**

The remaining 12 states will be incorporated using the same data-processing, targeting, and campaign architecture.

The system should support adding new states through configuration and data ingestion rather than requiring major changes to the application code.

## 6. Pending Confirmation

The following items require confirmation from the project coordinator:

- Whether IAC has an officially prescribed list of 15 states.
- Whether the proposed pilot states align with IAC's actual operational priorities.
- Whether program participation or historical enrollment data is available for these states.
- Whether district-level historical outreach or impact data can be shared.

## 7. Related Documents

- `RAID.md` - Project assumptions, risks, issues, and dependencies.
- `data_inventory.md` - Identified datasets and their availability.
- `PRD.md` - Product requirements and MVP scope.
- `architecture.md` - Proposed system architecture.

---

**Current Decision:** Use Maharashtra, Rajasthan, and Uttar Pradesh as pilot states, and retain the proposed 15-state list until official confirmation is received.
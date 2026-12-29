# Data Inventory

**Project:** Automated Outreach & Enrollment Agents  
**Initiative:** IAC Vision 2030  
**Document Type:** Data Source Inventory  
**Status:** Initial Research - Download and Validation Pending  
**Last Updated:** 18 December 2026

---

## 1. Objective

The purpose of this document is to identify publicly accessible datasets that can support the geographic targeting and youth segmentation components of the Automated Outreach & Enrollment Agents project.

The system requires information related to:

- Demographic distribution and youth population.
- Education and higher education access.
- Employment and economic conditions.
- Regional skill gaps.
- Internet and digital connectivity.
- Availability of skill-development infrastructure.

The initial data collection will focus on Maharashtra, Rajasthan, and Uttar Pradesh.

The long-term objective is to support all 15 proposed states.

## 2. Data Inventory

The following table records the initial data sources identified during research.

**Usability definition:**
- Yes: A source has identifiable data at a useful geographic level for the stated purpose.
- No: Access, geographic granularity, or data relevance is insufficient for the intended use at present.

A usable source is not necessarily already downloaded or validated.

| No. | Source | Indicator | Granularity | Download Link | Usable? |
|---|---|---|---|---|---|
| 1 | Census of India - Population Finder 2011 | Total population, age distribution, youth population, work status, rural/urban population | District | [Census Population Finder](https://www.censusindia.gov.in/census.website/en/data/population-finder) | Yes |
| 2 | NFHS-5 (2019-21) | Education-related indicators, household characteristics, internet usage where reported | District | [NFHS-5 District Factsheets](https://data.gov.in/catalog/national-family-health-survey-5-nfhs-5-india-districts-factsheet-data-provisional) | Yes |
| 3 | Periodic Labour Force Survey (PLFS) 2025 | Youth unemployment rate (15-29), labour market indicators | State | [PLFS Annual Report 2025](https://mospi.gov.in/uploads/publications_reports/publications_reports1780040415321_0624fb13-fb47-40bc-b470-7c7e9635c3ef_PLFS_2025_F_REV_29052026.pdf) | Yes |
| 4 | AISHE 2023-24 | Higher education institutions, student enrolment, Gross Enrolment Ratio (GER) | State; institution-level data requires separate verification | [AISHE Final Reports](https://aishe.gov.in/document-category/aishe-final-reports/) | No - for district-level scoring |
| 5 | UDISE+ | School enrolment, number of schools, teachers, infrastructure indicators | District / School | [UDISE+ Data Sharing Portal](https://microdata.udiseplus.gov.in/) | No - access approval pending |
| 6 | NSDC - Maharashtra Skill Gap Study | Historical skill gaps, district skill requirements, training infrastructure | District | [Maharashtra Skill Gap Study](https://stag-api.nsdcindia.org/system/files/2025-08/District%20Wise%20Skill%20Gap%20Study%20of%20Maharashtra%2C%202012-17%2C%202017-22.pdf) | No - historical context only |
| 7 | NSDC - Rajasthan Skill Gap Study | Historical skill gaps, district skill requirements, training infrastructure | District | [Rajasthan Skill Gap Study](https://stag-api.nsdcindia.org/district-wise-skill-gap-study-rajasthan-2012-17-2017-22) | No - historical context only |
| 8 | NSDC - Uttar Pradesh Skill Gap Study | Historical district skill gaps, industry demand, education and training infrastructure | District | [Uttar Pradesh Skill Gap Study](https://skillsip.nsdcindia.org/sites/default/files/kps-document/up-sg-report.pdf) | No - historical context only |
| 9 | TRAI - Quarterly Performance Indicators Report, December 2026 | Internet subscribers, rural/urban telecom indicators and tele-density | State / UT | [TRAI December 2026 Report](https://www.trai.gov.in/sites/default/files/2026-12/QPIR_01122026.pdf) | Yes - state-level proxy |

---

## 3. Data Source Details and Limitations

### 3.1 Census of India

**Source:** Office of the Registrar General & Census Commissioner, India.

**Dataset:** Population Finder - Census 2011.

**Indicators to extract:**
- Total population.
- Population by age groups.
- Population aged 15-29, where supported by available age bands.
- Rural and urban population distribution.
- Work status.
- Other relevant demographic indicators.

**Geographic level:** District and lower administrative levels.

**Limitation:**

Census 2011 is historical data. It should not be represented as the current population of a district.

Use it as a demographic baseline and document its reference year.

### 3.2 National Family Health Survey (NFHS-5)

**Source:** Ministry of Health and Family Welfare / International Institute for Population Sciences.

**Dataset:** NFHS-5, 2019-2021.

**Indicators to investigate:**
- Selected education indicators.
- Household characteristics.
- Internet usage indicators where available.
- Rural and urban household characteristics.

**Geographic level:** District for district factsheets; state for NFHS-5 state factsheet totals.

**State-level fallback source:**

The reviewed official NFHS-5 Phase-I and Phase-II state factsheets provide 16 state-level indicator totals used by the gap-resolution process. These are registered separately as **NFHS-5 State Factsheets** and remain state-geography observations. The scoring export may use them only where a district value is absent, and every derived feature is flagged with `is_imputed=true`, `imputation_method=state_value`, source geography, reference period, and source URL.

Sources:
- [NFHS-5 Phase-I factsheets](https://www.mohfw.gov.in/sites/default/files/NFHS-5_Phase-I.pdf)
- [NFHS-5 Phase-II factsheets](https://www.mohfw.gov.in/sites/default/files/NFHS-5_Phase-II_0.pdf)

**Limitation:**

NFHS is primarily a health and household survey, not a dedicated employment or skill-gap dataset. A state-level fallback is not a measured district estimate and must never be stored as a district-level source observation.

Use only indicators relevant to the project's targeting objectives.

### 3.3 Periodic Labour Force Survey (PLFS)

**Source:** Ministry of Statistics and Programme Implementation (MoSPI).

**Dataset:** Annual Report, PLFS 2025.

**Indicators to extract:**
- Youth unemployment rate (age group 15-29).
- Labour force participation rate.
- Worker population ratio.
- Rural and urban employment indicators.

**Geographic level:** State.

**Limitation:**

The selected annual report provides useful state-level youth employment estimates. These should not be treated as district-level unemployment estimates.

Use PLFS for state-level economic context rather than assigning its estimates to individual districts.

### 3.4 All India Survey on Higher Education (AISHE)

**Source:** Ministry of Education, Government of India.

**Dataset:** AISHE Final Report 2023-24.

**Indicators to investigate:**
- Number of higher education institutions.
- Student enrolment.
- Gross Enrolment Ratio.
- Institution categories.

**Geographic level:** Published state-level reports; institution-level or district-level records require separate verification.

**Limitation:**

Do not assume district-level institution information can be extracted from every published report.

Use state-level indicators for context until a suitable district-level dataset is obtained.

### 3.5 UDISE+

**Source:** Department of School Education and Literacy, Ministry of Education.

**Indicators to investigate:**
- Number of schools.
- Student enrolment.
- Teacher availability.
- School infrastructure.
- School-level educational indicators.

**Geographic level:** District and school.

**Limitation:**

The Data Sharing Portal requires registration/login for data downloads.

Access and download availability must be verified before integrating the dataset.

School-level indicators should not be confused with higher education indicators.

### 3.6 NSDC District-Wise Skill Gap Studies

**Source:** National Skill Development Corporation.

**Pilot state studies identified:**
- Maharashtra.
- Rajasthan.
- Uttar Pradesh.

**Indicators to investigate:**
- Historical regional skill gaps.
- Industry-wise manpower requirements.
- Existing vocational training infrastructure.
- District development opportunities.
- Historical youth skill requirements.

**Geographic level:** District.

**Limitation:**

The identified reports cover historical planning periods, including 2012-17 and 2017-22.

They should be used as supplementary background information, not as current measurements of district skill demand.

### 3.7 Telecom Regulatory Authority of India (TRAI)

**Source:** Telecom Regulatory Authority of India.

**Dataset:** Quarterly Performance Indicators Report, December 2026.

**Indicators to extract:**
- Internet subscriber numbers.
- Rural and urban subscriber distribution.
- Internet subscribers per 100 population, where available.
- State-level tele-density indicators.

**Geographic level:** State / UT.

**Limitation:**

These indicators measure telecommunications subscriptions and related connectivity measures. They do not directly measure the number of unique internet users, household access, or digital literacy.

Use them as state-level digital connectivity proxies.

---

## 4. Initial Data Collection Priority

Data collection will be performed in stages.

| Priority | Dataset | Reason |
|---|---|---|
| 1 | Census 2011 | Core district-level demographic baseline |
| 2 | NFHS-5 | Additional district-level demographic and household indicators |
| 3 | PLFS 2025 | State-level youth employment context |
| 4 | TRAI 2026 | State-level digital connectivity context |
| 5 | AISHE 2023-24 | Higher education indicators |
| 6 | NSDC skill-gap reports | Historical regional skill context |
| 7 | UDISE+ | Additional education indicators, subject to access |

The first datasets to be downloaded and inspected will be Census and NFHS-5.

PLFS and TRAI will be collected separately as state-level indicators.

---

## 5. Data Validation Requirements

Before using any dataset in the targeting engine, the following checks must be performed:

1. Verify that the source is official and the download is accessible.
2. Record the dataset reference year and publication date.
3. Identify the exact indicators needed.
4. Confirm the geographic granularity.
5. Check for missing values and inconsistent district names.
6. Check whether district boundaries and administrative names are compatible.
7. Record any changes in district boundaries or administrative divisions.
8. Verify that data formats can be processed using Python and Pandas.
9. Preserve the original downloaded files in the raw data directory.
10. Record the source URL and transformation details for reproducibility.

### Geographic granularity rule

District-level values and state-level values must remain distinguishable.

State-level indicators must not be presented as district-level measurements.

If a district-level value is unavailable, the missing value must be recorded rather than silently fabricated or distributed across districts.

---

## 6. Current Data Availability Summary

| Category | Initial source identified | Current status |
|---|---|---|
| Demographic data | Census 2011 | Source identified - download pending |
| Household and education indicators | NFHS-5 | Source identified - download pending |
| Employment data | PLFS 2025 | Source identified - download pending |
| Higher education data | AISHE | Source identified - granularity verification pending |
| School education data | UDISE+ | Access verification pending |
| Skill-gap data | NSDC studies | Historical reports identified |
| Digital connectivity | TRAI 2026 | Source identified - download pending |

**Important:** No dataset should be marked as downloaded or validated until the actual file has been obtained and inspected.

---

## 7. Initial Data Directory Structure

Downloaded datasets will be organized as follows:

```text
data/
├── raw/
│   ├── census/
│   ├── nfhs/
│   ├── plfs/
│   ├── aishe/
│   ├── udise/
│   ├── nsdc/
│   └── trai/
│
├── processed/
│   ├── demographic/
│   ├── education/
│   ├── employment/
│   ├── skills/
│   └── connectivity/
│
└── mock/
```

Original datasets must remain unchanged in the `raw/` directory.

Any cleaning, normalization, merging, or feature engineering must be performed on copies stored in `processed/`.

---

## 8. Next Steps

1. Download the Census 2011 district-level dataset.
2. Download the NFHS-5 district factsheet dataset.
3. Inspect their columns, data types, missing values, and geographical coverage.
4. Check PLFS and TRAI state-level data for the three pilot states.
5. Verify the latest available district-level higher education data.
6. Record inaccessible datasets and missing indicators.
7. Prepare a common district-level data structure for Maharashtra, Rajasthan, and Uttar Pradesh.

---

**Current Decision:** Start with Census 2011 and NFHS-5 as the initial district-level data sources. Use PLFS and TRAI for state-level context. Treat historical NSDC studies as supplementary references and UDISE+ as pending access verification.
# Impact Score Features

**Status:** Frozen  
**Scope:** Geographic targeting and youth segmentation for the IAC Automated Outreach & Enrollment Agent.

The impact score uses the following four features from datasets already ingested into the project.

| Feature | Indicator key | Geography and coverage | Direction | Source |
|---|---|---|---|---|
| Women's literacy (age 15–49) | `women_age_15_49_who_are_literate4_47d1ef1817` | District; 501/501 scoring rows across 15 states (100% district coverage) | Lower value = more need | NFHS-5 District Factsheets, 2019–21. [Source](https://data.gov.in/catalog/national-family-health-survey-5-nfhs-5-india-districts-factsheet-data-provisional) |
| Women with 10 or more years of schooling | `women_age_15_49_with_10_or_more_years_of_schooling_6c7761f646` | District; 501/501 scoring rows across 15 states (100% district coverage) | Lower value = more need | NFHS-5 District Factsheets, 2019–21. [Source](https://data.gov.in/catalog/national-family-health-survey-5-nfhs-5-india-districts-factsheet-data-provisional) |
| Youth unemployment rate (age 15–29, rural and urban combined) | `plfs_2025_youth_unemployment_rate_rural_urban_person_15_29_usual_ps_ss` | State; 15/15 states (100% state coverage). Not district-level. | Higher value = more need | PLFS Annual Report 2025. [Source](https://mospi.gov.in/uploads/publications_reports/publications_reports1780040415321_0624fb13-fb47-40bc-b470-7c7e9635c3ef_PLFS_2025_F_REV_29052026.pdf) |
| Youth worker population ratio (age 15–29, rural and urban combined) | `plfs_2025_youth_wpr_rural_urban_person_15_29_usual_ps_ss` | State; 15/15 states (100% state coverage). Not district-level. | Lower value = more need | PLFS Annual Report 2025. [Source](https://mospi.gov.in/uploads/publications_reports/publications_reports1780040415321_0624fb13-fb47-40bc-b470-7c7e9635c3ef_PLFS_2025_F_REV_29052026.pdf) |

## Geography and interpretation

- The two NFHS-5 features meet the district-coverage requirement: each has a direct observation for all 501 districts across the 15 proposed states in the scoring export.
- The two PLFS features are state-level measures. Their coverage is 15 of 15 states; they must not be represented as district-level observations.
- The NFHS-5 education indicators describe female education, not the education level of all young people. They are district-level education-access proxies.
- The PLFS indicators describe youth aged 15–29 and use the rural-plus-urban person estimates under the usual principal and subsidiary status measure.
- Source reference periods and geography must remain attached to each feature when used by the scoring process.

## Data availability limitations

- The NFHS-5 district factsheet workbook does not contain women's internet-use or mobile-phone-use indicators. No district-level digital-access feature is included in the current score.
- Because no measured digital-access indicator is available, persona `preferred_channel` values currently reflect a global MVP operational default (`whatsapp`), not data-driven estimates or rules derived from education level, and should be validated with IAC.
- Comparable regional skill data could not be matched across all 501 project districts in the 15-state frame. No skill feature is included in the current score; the existing education and youth labour indicators remain proxies.


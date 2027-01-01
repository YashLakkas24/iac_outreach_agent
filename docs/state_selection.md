# Target State Selection

**Project:** Automated Outreach & Enrollment Agents  
**Initiative:** IAC Vision 2030  
**Document Type:** State Selection and Pilot Scope  
**Status:** Proposed - Pending Coordinator Confirmation  
**Last Updated:** 1 January 2027

---

## 1. Objective

The project uses a proposed list of 15 Indian states for regional targeting and outreach development. The 15-state scope remains provisional until confirmed by the project coordinator or IAC.

The platform is intended to support all 15 states, but the first implementation and localized-content pilot will use three states. The pilot selection considers the observed distribution of high-impact districts, language review feasibility, district data matching and coverage, and regional diversity.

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

**Total: 15 states.** This is a proposed project list, not an officially confirmed IAC list.

## 3. Pilot State Decision

**Recommended pilot states:**
1. Maharashtra
2. Rajasthan
3. Telangana

This combination deliberately balances operational language validation and regional variation with the observed concentration of high-impact districts. It is a development/demo pilot recommendation, not a claim that these are IAC's final priority states.

### 3.1 How "high-impact district" is defined

For this comparison, a high-impact district is one whose canonical `impact_score` is at or above the 80th percentile of all 501 district scores in `data/processed/district_segments.csv`.

- Global 80th-percentile threshold: **0.6410066484** (approximately 0.6410).
- State share: number of a state's districts at or above the threshold divided by the number of district rows for that state.
- This is a relative ranking within this 501-district project dataset, not an externally validated eligibility threshold or a measure of individual need.
- The score is a provisional baseline. The pilot selection must not be described as a final policy ranking.

### 3.2 State comparison from the committed segment output

| State | Districts in segment file | High-impact districts (top 20% global cutoff) | Share |
|---|---:|---:|---:|
| Bihar | 38 | 37 | 97.4% |
| Telangana | 31 | 27 | 87.1% |
| Andhra Pradesh | 13 | 9 | 69.2% |
| Rajasthan | 33 | 8 | 24.2% |
| Jharkhand | 24 | 4 | 16.7% |
| Odisha | 30 | 5 | 16.7% |
| Uttar Pradesh | 75 | 7 | 9.3% |
| Assam | 33 | 2 | 6.1% |
| Haryana | 22 | 1 | 4.5% |
| Karnataka | 30 | 1 | 3.3% |
| Gujarat | 33 | 0 | 0.0% |
| Madhya Pradesh | 51 | 0 | 0.0% |
| Maharashtra | 36 | 0 | 0.0% |
| Tamil Nadu | 32 | 0 | 0.0% |
| West Bengal | 20 | 0 | 0.0% |

The state proportions are based on the district rows present in the segment artifact. They are not weighted by population.

### 3.3 Maharashtra - language validation and western pilot

- Maharashtra is retained to enable manual review of Marathi outreach copy and localized user journeys.
- Its 36 district rows have 0 districts above the global 80th-percentile impact cutoff (0.0%). This means it is not selected because of a high top-band concentration.
- It provides the Marathi-language validation case that the other two recommended states do not provide.
- The NFHS-5 literacy and schooling indicators have district-level coverage for the scored district set; the NFHS-5 and Census unmatched-district audit files contain no unmatched rows.

**Pilot role:** Validate Marathi message generation and review, alongside the same district targeting and campaign workflow used in other states.

### 3.4 Rajasthan - Hindi validation and northwestern comparison

- Rajasthan has 8 of 33 districts above the global high-impact cutoff (24.2%).
- Hindi content can be manually reviewed for the pilot.
- It adds a northwestern context distinct from Maharashtra and Telangana.
- The selected district education features are available across the scored district rows; both NFHS-5 and Census unmatched-district audit files are empty.

**Pilot role:** Test Hindi localization and compare a mixed high-impact district distribution with the other pilot states.

### 3.5 Telangana - high-impact concentration and southern context

- Telangana has 27 of 31 districts above the global high-impact cutoff (87.1%), the second-highest share among the 15 states in the current segment artifact.
- Hindi can be used as a language that the project team can review; final language selection for real recipients must follow their stated preference rather than an assumption based only on state.
- Telangana adds a southern regional context and gives the demo a materially different targeting profile from Maharashtra and Rajasthan.
- The district education features have complete coverage in the scored district set, and the unmatched-district audit files contain no rows.

**Pilot role:** Demonstrate how the targeting workflow handles a state with a large concentration of districts in the global top impact-score band.

## 4. Why not retain Uttar Pradesh in the first three?

Uttar Pradesh remains a useful later scale test because it has 75 district rows in the segment artifact. However, 7 of those 75 districts (9.3%) meet the global 80th-percentile cutoff. For this three-state demonstration, Telangana provides a much stronger high-impact concentration and a different regional context. Uttar Pradesh should remain in the proposed 15-state scope and can be added in the next expansion.

## 5. Data quality and interpretation controls

- The committed `district_segments.csv` contains 501 district rows across 15 states.
- Both NFHS-5 literacy and 10+ years schooling features have district-level observations for all 501 scored districts, according to the frozen feature definition.
- PLFS youth unemployment and worker population ratio are state-level features. They contribute to the impact score but must not be described as district-level measurements.
- KMeans membership is based only on `literacy_need` and `schooling_need`; the persona label is a relative women's education-need proxy, not an individual youth classification.
- Census 2011 observations have historical reference year 2011. The crosswalk audit excluded undivided Andhra Pradesh rows that cannot be assigned reliably to present-day Andhra Pradesh and Telangana.
- Zero unmatched rows in the NFHS-5 and Census audit files support clean matching; they do not imply every source indicator is available at district level.
- No direct digital-access or common district-level skill feature was included in the score. Do not infer digital access, skills, or preferred communication channel from these personas.

## 6. Implementation Scope

**Phase 1 - Pilot**
- Maharashtra
- Rajasthan
- Telangana

Use the same targeting, campaign, and analytics pipeline in all three states. Validate English/Hindi/Marathi message variants as applicable, with competent human review before any real use. Candidate-selected language takes precedence over a state-level default.

**Phase 2 - Expansion**
- Retain the other 12 states in the proposed scope.
- Uttar Pradesh is a practical next scale-test candidate because of its 75 district rows in the current segment artifact.
- Confirm the official 15-state list and actual IAC program priorities before treating this scope as final.

## 7. Pending Confirmation

- Confirm the proposed 15-state list with IAC or the project coordinator.
- Confirm Maharashtra, Rajasthan, and Telangana as the first pilot states.
- Confirm the official program details and permitted candidate data before campaign deployment.
- Confirm candidate language preferences and secure human review of localized content.
- Validate the provisional impact-score method and threshold with the project owner before using it for operational resource allocation.

## 8. Related Documents

- `RAID.md` - assumptions, risks, issues, dependencies, owners, and review dates.
- `features.md` - frozen impact-score features and their source geography.
- `clustering.md` - selected district clustering model and persona interpretation.
- `data_inventory.md` - data sources and their limitations.
- `PRD.md` - product requirements and MVP scope.
- `candidate_funnel.md` - candidate funnel stages and transitions.

---

**Current recommendation:** Use Maharashtra, Rajasthan, and Telangana for the first pilot, pending coordinator confirmation.
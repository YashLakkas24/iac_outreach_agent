A-001: Program data availability

Assumption
 Needs validation


Description: Official IAC program data, including eligibility criteria, benefits, enrollment instructions and schedules, has not yet been provided.

Working approach: Use publicly accessible IAC pages and clearly labeled mock program content for development and testing.

Validation: Verify information with the organization before using it in a real campaign.

R-001: District-level data gaps
Risk
Status: Open - decisions approved; local execution and validation pending

Description:
Reliable demographic, education, skill and economic indicators are not
available at the same geographic granularity or reference period.

Coverage audit (2026-12-29):
- 192 indicators across 15 states (2,880 indicator-state combinations).
- 2,692 combinations have 100% district coverage.
- 188 combinations have 0% district coverage.
- No partially covered combinations were found.
- NFHS-5 and Census unmatched-district reports both contain zero records.

Resolution decisions:
1. Alias fixes: none. No unmatched district names remain.
2. Census 2011: 85 indicators are excluded from the common 15-state score.
   The 2011 source represents undivided Andhra Pradesh, so its observations
   cannot be assigned reliably to present-day Andhra Pradesh and Telangana.
   Existing source observations are retained in regional_indicators.
3. NFHS-5: 16 state-level totals across five indicators are retained as
   state-geography source observations. The scoring layer may use these only
   as explicit state_value fallbacks for districts missing the corresponding
   district observation.
4. NFHS-5 indicator
   children_born_at_home_who_were_taken_to_a_health_facility_for_a_check_up_within_24_hours__cd962c42a1
   is excluded from the common score because Tamil Nadu has no NFHS-5 state
   estimate for it. Do not substitute the NFHS-4 value.

Controls:
- Never write a state-level source value as a district-level regional_indicator.
- Keep direct district observations ahead of any fallback.
- Mark derived fallback features is_imputed=true and
  imputation_method=state_value.
- Preserve source_geography_level, source reference period and evidence URL.
- Keep the raw coverage report based only on district source observations.

Impact:
State-level fallback features do not represent variation between districts.
Scoring outputs must expose imputation flags and must not present these values
as measured district estimates.

D-001: WhatsApp sandbox limitations

Dependency
 Unverified


Description: WhatsApp testing depends on access to an approved sandbox or WhatsApp Business Platform account, recipient configuration, templates and applicable messaging permissions.

Impact: Real communication testing may be delayed or restricted.

Mitigation: Develop a mock communication adapter first, then integrate the real WhatsApp provider once access is verified.

A-002: Proposed 15-state selection

Type: Assumption
Status: Pending confirmation

Description:
The project requires coverage across 15 states, but an
official state list has not yet been confirmed.

Working approach:
Use the proposed 15-state list documented in
docs/state_selection.md.

Validation:
Confirm the list with the project coordinator or IAC.

A-003: Pilot state selection based on measured district impact
Type: Assumption
Status: Proposed - pending IAC/coordinator confirmation

Description:
The initial pilot geography is proposed as Maharashtra and Bihar, with
Rajasthan as an optional third pilot state. Selection balances manual
language validation (Marathi in Maharashtra; Hindi in Bihar/Rajasthan),
regional diversity, clean district matching, full district-level education
feature coverage, and the observed concentration of high-impact districts.

Data basis:
- Source artifact: data/processed/district_segments.csv (501 districts).
- High-impact definition for this comparison: districts in the global top
  20% of impact_score across all 501 districts. The resulting inclusive
  cutoff is 0.6410066484.
- Maharashtra: 0/36 districts (0.0%) above the cutoff.
- Bihar: 37/38 districts (97.4%) above the cutoff.
- Rajasthan: 8/33 districts (24.2%) above the cutoff.
- Uttar Pradesh: 7/75 districts (9.3%) above the cutoff.
- Telangana: 27/31 districts (87.1%) and Andhra Pradesh: 9/13 (69.2%)
  also have high shares, but are not selected for this language-validation
  pilot because Hindi/Marathi are the requested manually checkable languages.

Controls and caveats:
- The score is a provisional relative-need baseline, not an approved IAC
  targeting policy or an individual eligibility decision.
- Clustering personas are education-need proxies; do not confuse the
  higher-education-need persona share with the high-impact score share.
- Validate district matching and the 100% district coverage of the two NFHS-5
  education features before campaign targeting.
- Obtain IAC confirmation of pilot geography and language requirements.
- Do not infer candidate language preference from state alone; ask or allow
  candidates to choose their preferred language.

Impact:
Pilot selection remains a planning assumption until IAC confirms the
geographies and the final targeting threshold.

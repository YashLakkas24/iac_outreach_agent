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

A-003: Pilot-state selection and provisional impact threshold

Type: Assumption
Status: Proposed - Pending coordinator confirmation

Description:
The first implementation/demo pilot is recommended to use Maharashtra,
Rajasthan, and Telangana. The proposed 15-state scope remains unconfirmed
by IAC or the project coordinator.

Evidence and selection method (2027-01-01):
- Source: data/processed/district_segments.csv (501 district rows; 15 states).
- High-impact definition: impact_score at or above the global 80th percentile
  across all 501 district rows (threshold approximately 0.6410).
- Bihar: 37/38 districts (97.4%) in the high-impact band.
- Telangana: 27/31 (87.1%).
- Rajasthan: 8/33 (24.2%).
- Maharashtra: 0/36 (0.0%).
- Uttar Pradesh: 7/75 (9.3%).
- Maharashtra is retained for Marathi content review, not because of its
  high-impact share. Rajasthan enables Hindi review and a northwestern
  comparison. Telangana adds a southern context and a high-impact
  concentration. Hindi is a proposed review language for Telangana only;
  actual recipient language preference must take precedence.

Risk:
The impact score is a provisional baseline built from district-level NFHS-5
women's education indicators and state-level PLFS youth labour indicators.
It is not an externally validated eligibility threshold or an individual
need assessment. District ranking is relative to this 501-row project
dataset and is not population-weighted.

Controls:
- Keep the four-feature score and selected clustering configuration frozen.
- Do not present state-level PLFS values as district observations.
- Do not use persona or impact score as an individual eligibility decision.
- Do not infer a candidate's preferred language or channel from their state
  or district persona.
- Require candidate-specific channel consent before dispatch.
- Have competent speakers review localized messages before live use.
- Confirm pilot states, official state scope, and score use with IAC or the
  project coordinator before operational deployment.

Working approach:
Use Maharashtra, Rajasthan, and Telangana as the proposed first pilot.
Retain Uttar Pradesh in the 15-state scope as a candidate for later scale
testing. Revisit the pilot if IAC provides different priority geographies
or validates a different scoring policy.

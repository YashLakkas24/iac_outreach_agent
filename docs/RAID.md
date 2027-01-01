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

A-003: Digital-access data unavailable

Assumption
 Accepted for the current scoring scope

Description: The NFHS-5 district factsheet workbook does not contain women's internet-use or mobile-phone-use indicators. No measured district-level digital-access feature is available in the current feature set.

Consequence: Because no measured digital-access indicator is available, persona `preferred_channel` values currently reflect a global MVP operational default (`whatsapp`), not data-driven estimates or rules derived from education level, and should be validated with IAC.

Channel clarification: Persona `preferred_channel` is a default suggestion only; `campaigns.channel` determines the actual channel used for dispatch.

A-004: Regional skill-data availability

Assumption
 Accepted for the current scoring scope

Description: Comparable regional skill data could not be matched across all 501 project districts in the 15-state frame. The available PLFS vocational-training estimate is not state- or district-disaggregated in the reviewed report, and the available district-wise ITI inventory uses a district frame that does not align with the project's 501 districts.

Decision: Do not add a skill feature to the current score. Existing education and youth labour indicators are used as proxies, and this limitation must remain explicit in project reporting.

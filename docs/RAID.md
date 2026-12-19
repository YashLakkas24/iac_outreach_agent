A-001: Program data availability

Assumption
 Needs validation


Description: Official IAC program data, including eligibility criteria, benefits, enrollment instructions and schedules, has not yet been provided.

Working approach: Use publicly accessible IAC pages and clearly labeled mock program content for development and testing.

Validation: Verify information with the organization before using it in a real campaign.

R-001: District-level data gaps
Risk
Description: Reliable demographic, education, skill and economic indicators may not be available at the same geographic granularity or reference year.

Impact: Incorrect district rankings and misleading targeting decisions.

Mitigation: Maintain a source registry with geographic coverage, reference year, missing-value statistics and limitations. Use separate indicators rather than silently filling missing values.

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
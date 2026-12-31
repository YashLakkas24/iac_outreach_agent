"""Auditable gap-resolution decisions from the 2026-12-29 coverage review."""

PHASE_I_URL = "https://www.mohfw.gov.in/sites/default/files/NFHS-5_Phase-I.pdf"
PHASE_II_URL = "https://www.mohfw.gov.in/sites/default/files/NFHS-5_Phase-II_0.pdf"

NFHS_STATE_SOURCE_NAME = "NFHS-5 State Factsheets"
NFHS_REFERENCE_YEAR = 2021

# Official NFHS-5 state totals. These remain state-level source observations.
# The scoring export may use them only as explicitly flagged fallback features.
STATE_FALLBACKS = (
    (
        "Andhra Pradesh",
        "children_age_6_8_months_receiving_solid_or_semi_solid_food_and_breastmilk16_c6c468a575",
        50.8,
        "2019-20",
        PHASE_I_URL,
    ),
    (
        "Gujarat",
        "children_age_6_8_months_receiving_solid_or_semi_solid_food_and_breastmilk16_c6c468a575",
        42.0,
        "2019-20",
        PHASE_I_URL,
    ),
    (
        "Karnataka",
        "children_age_6_8_months_receiving_solid_or_semi_solid_food_and_breastmilk16_c6c468a575",
        45.8,
        "2019-20",
        PHASE_I_URL,
    ),
    (
        "Tamil Nadu",
        "children_age_6_8_months_receiving_solid_or_semi_solid_food_and_breastmilk16_c6c468a575",
        66.5,
        "2020-21",
        PHASE_II_URL,
    ),
    (
        "Telangana",
        "children_age_6_8_months_receiving_solid_or_semi_solid_food_and_breastmilk16_c6c468a575",
        51.3,
        "2019-20",
        PHASE_I_URL,
    ),
    (
        "West Bengal",
        "children_age_6_8_months_receiving_solid_or_semi_solid_food_and_breastmilk16_c6c468a575",
        67.8,
        "2019-20",
        PHASE_I_URL,
    ),
    (
        "Tamil Nadu",
        "children_swith_diarrhoea_in_the_2_weeks_preceding_the_survey_taken_to_a_health_facility_o_41379e3731",
        60.2,
        "2020-21",
        PHASE_II_URL,
    ),
    (
        "Tamil Nadu",
        "children_with_diarrhoea_in_the_2_weeks_preceding_the_survey_who_received_oral_rehydration_1386667e04",
        53.8,
        "2020-21",
        PHASE_II_URL,
    ),
    (
        "Tamil Nadu",
        "children_with_diarrhoea_in_the_2_weeks_preceding_the_survey_who_received_zinc_children_un_a271735705",
        28.9,
        "2020-21",
        PHASE_II_URL,
    ),
    (
        "Andhra Pradesh",
        "non_breastfeeding_children_age_6_23_months_receiving_an_adequate_diet16_17_7001b86322",
        12.1,
        "2019-20",
        PHASE_I_URL,
    ),
    (
        "Assam",
        "non_breastfeeding_children_age_6_23_months_receiving_an_adequate_diet16_17_7001b86322",
        5.4,
        "2019-20",
        PHASE_I_URL,
    ),
    (
        "Gujarat",
        "non_breastfeeding_children_age_6_23_months_receiving_an_adequate_diet16_17_7001b86322",
        6.0,
        "2019-20",
        PHASE_I_URL,
    ),
    (
        "Jharkhand",
        "non_breastfeeding_children_age_6_23_months_receiving_an_adequate_diet16_17_7001b86322",
        16.3,
        "2020-21",
        PHASE_II_URL,
    ),
    (
        "Odisha",
        "non_breastfeeding_children_age_6_23_months_receiving_an_adequate_diet16_17_7001b86322",
        22.5,
        "2020-21",
        PHASE_II_URL,
    ),
    (
        "Telangana",
        "non_breastfeeding_children_age_6_23_months_receiving_an_adequate_diet16_17_7001b86322",
        15.3,
        "2019-20",
        PHASE_I_URL,
    ),
    (
        "West Bengal",
        "non_breastfeeding_children_age_6_23_months_receiving_an_adequate_diet16_17_7001b86322",
        17.0,
        "2019-20",
        PHASE_I_URL,
    ),
)

# All 85 Census 2011 district indicators are excluded from the common
# 15-state score because 2011 Andhra Pradesh is geographically undivided.
CENSUS_EXCLUDED_PREFIX = "census_2011_"
EXPECTED_CENSUS_INDICATORS = 85

# NFHS-5 indicator 48 has no state-level estimate in Tamil Nadu. Exclude this
# indicator globally rather than mixing NFHS-4 and NFHS-5 reference periods.
NFHS_GLOBAL_EXCLUSIONS = frozenset(
    {
        "children_born_at_home_who_were_taken_to_a_health_facility_for_a_check_up_within_24_hours__cd962c42a1",
    }
)

EXPECTED_FALLBACK_COUNT = 16


def is_excluded_from_common_score(indicator_key: str) -> bool:
    return (
        indicator_key.startswith(CENSUS_EXCLUDED_PREFIX)
        or indicator_key in NFHS_GLOBAL_EXCLUSIONS
    )

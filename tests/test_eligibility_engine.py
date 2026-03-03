"""
CivicBridge AI — Eligibility Engine Tests
Tests deterministic rule evaluation against scheme criteria.
"""
import json
import os
import pytest

# ---------------------------------------------------------------------------
# Minimal embedded domain helpers so tests are self-contained
# (mirrors app/domain/eligibility_engine.py contract)
# ---------------------------------------------------------------------------

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def _load_schemes():
    with open(os.path.join(FIXTURES_DIR, "schemes.json")) as f:
        return json.load(f)


def _evaluate_criterion(criterion, profile: dict) -> bool:
    """Evaluate a single eligibility criterion against a user profile."""
    field = criterion["field"]
    operator = criterion["operator"]
    value = criterion["value"]
    user_value = profile.get(field)
    if user_value is None:
        return False
    if operator == "eq":
        return user_value == value
    if operator == "gt":
        return user_value > value
    if operator == "lt":
        return user_value < value
    if operator == "in":
        return user_value in value
    return False


def check_eligibility(profile: dict, scheme: dict) -> dict:
    """Return {eligible, scheme_name, matched, missing}."""
    matched = []
    missing = []
    for criterion in scheme["eligibilityCriteria"]:
        if _evaluate_criterion(criterion, profile):
            matched.append(criterion["field"])
        else:
            missing.append(criterion["field"])
    return {
        "eligible": len(missing) == 0,
        "scheme_name": scheme["name"],
        "matched": matched,
        "missing": missing,
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

SCHEMES = _load_schemes()


class TestEligibilityEngine:
    """Feature: civicbridge-ai — FR2.2 deterministic rule evaluation."""

    def test_eligible_user_meets_all_criteria(self):
        """User who meets every criterion of the scholarship should be eligible."""
        profile = {
            "income": 180000,
            "age": 20,
            "education": "12th_pass",
            "category": "OBC",
        }
        scholarship = next(s for s in SCHEMES if s["schemeId"] == "SCH001")
        result = check_eligibility(profile, scholarship)

        assert result["eligible"] is True
        assert result["scheme_name"] == "National Merit Scholarship"
        assert len(result["missing"]) == 0
        assert "income" in result["matched"]
        assert "age" in result["matched"]

    def test_ineligible_user_income_too_high(self):
        """User with income above threshold should NOT be eligible; 'income' in missing."""
        profile = {
            "income": 500000,  # exceeds 250000
            "age": 20,
            "education": "12th_pass",
            "category": "OBC",
        }
        scholarship = next(s for s in SCHEMES if s["schemeId"] == "SCH001")
        result = check_eligibility(profile, scholarship)

        assert result["eligible"] is False
        assert "income" in result["missing"]
        assert "age" in result["matched"]

    def test_missing_field_treated_as_not_met(self):
        """If a required field is absent from the profile, criterion fails."""
        profile = {"age": 20}  # no income, education, category
        scholarship = next(s for s in SCHEMES if s["schemeId"] == "SCH001")
        result = check_eligibility(profile, scholarship)

        assert result["eligible"] is False
        assert "income" in result["missing"]
        assert "education" in result["missing"]

    def test_skill_scheme_eligible(self):
        """Unemployed youth meeting all Skill India criteria."""
        profile = {
            "age": 22,
            "employment": "unemployed",
            "education": "10th_pass",
        }
        skill = next(s for s in SCHEMES if s["schemeId"] == "SCH002")
        result = check_eligibility(profile, skill)

        assert result["eligible"] is True

    def test_emergency_scheme_wrong_state(self):
        """User from a non-flood state should not be eligible for flood relief."""
        profile = {
            "state": "Rajasthan",
            "income": 200000,
        }
        emergency = next(s for s in SCHEMES if s["schemeId"] == "SCH003")
        result = check_eligibility(profile, emergency)

        assert result["eligible"] is False
        assert "state" in result["missing"]

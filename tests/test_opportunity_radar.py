"""
CivicBridge AI — Opportunity Radar Tests
Tests gap-score calculation and eligible/near-eligible bucketing.
"""
import json
import os
import pytest

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def _load_schemes():
    with open(os.path.join(FIXTURES_DIR, "schemes.json")) as f:
        return json.load(f)


def _evaluate_criterion(criterion, profile: dict) -> bool:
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


def suggest_opportunities(profile: dict, schemes: list, near_threshold: float = 0.5) -> dict:
    """Score all schemes; return eligible and near-eligible lists."""
    eligible = []
    near_eligible = []
    for scheme in schemes:
        criteria = scheme["eligibilityCriteria"]
        total = len(criteria)
        met = sum(1 for c in criteria if _evaluate_criterion(c, profile))
        gap_score = met / total if total > 0 else 0.0
        missing = [c["field"] for c in criteria if not _evaluate_criterion(c, profile)]
        entry = {
            "scheme_id": scheme["schemeId"],
            "scheme_name": scheme["name"],
            "gap_score": round(gap_score, 2),
            "missing": missing,
        }
        if gap_score == 1.0:
            eligible.append(entry)
        elif gap_score >= near_threshold:
            near_eligible.append(entry)
    near_eligible.sort(key=lambda x: x["gap_score"], reverse=True)
    return {"eligible": eligible, "near_eligible": near_eligible}


SCHEMES = _load_schemes()


class TestOpportunityRadar:
    """Feature: civicbridge-ai — FR4 opportunity radar with gap scoring."""

    def test_fully_eligible_scheme_in_eligible_list(self):
        profile = {
            "income": 180000,
            "age": 20,
            "education": "12th_pass",
            "category": "OBC",
            "employment": "unemployed",
            "state": "Bihar",
        }
        result = suggest_opportunities(profile, SCHEMES)
        eligible_ids = [e["scheme_id"] for e in result["eligible"]]
        assert "SCH001" in eligible_ids
        assert "SCH002" in eligible_ids
        assert "SCH003" in eligible_ids

    def test_near_eligible_has_correct_gap_score(self):
        """User meets 3 of 4 scholarship criteria → gap_score = 0.75."""
        profile = {
            "income": 500000,  # fails income < 250000
            "age": 20,
            "education": "12th_pass",
            "category": "OBC",
        }
        result = suggest_opportunities(profile, SCHEMES)
        scholarship = next(
            (s for s in result["near_eligible"] if s["scheme_id"] == "SCH001"), None
        )
        assert scholarship is not None
        assert scholarship["gap_score"] == 0.75
        assert "income" in scholarship["missing"]

    def test_low_match_excluded_from_near_eligible(self):
        """User who meets < 50% criteria should not appear in near_eligible."""
        profile = {"age": 50, "state": "Rajasthan"}
        result = suggest_opportunities(profile, SCHEMES)
        near_ids = [e["scheme_id"] for e in result["near_eligible"]]
        # SCH001 needs income<250k, age<25, education in list, category in list
        # profile has age=50 (fails age<25), no income/education/category → 0/4 = 0
        assert "SCH001" not in near_ids

    def test_near_eligible_sorted_by_gap_score_descending(self):
        """Near-eligible list should be sorted highest gap_score first."""
        profile = {
            "income": 180000,
            "age": 40,  # fails age<25 for scholarship, fails age<36 for skill
            "education": "12th_pass",
            "category": "OBC",
            "employment": "employed",  # fails skill
            "state": "Assam",
        }
        result = suggest_opportunities(profile, SCHEMES)
        scores = [e["gap_score"] for e in result["near_eligible"]]
        assert scores == sorted(scores, reverse=True)

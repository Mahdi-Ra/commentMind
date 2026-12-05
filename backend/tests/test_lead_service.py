import unittest
from types import SimpleNamespace

from app.services.lead_service import evaluate_lead


def comment(text: str):
    return SimpleNamespace(content=text)


def analysis(**overrides):
    value = {"intent": "purchase_intent", "lead_extracted": {}, "lead_summary": None, "lead_recommended_action": None}
    value.update(overrides)
    return value


class LeadServiceTests(unittest.TestCase):
    def test_explicit_purchase_is_high_priority(self):
        result = evaluate_lead(comment("I want to buy this today."), analysis())
        self.assertEqual(result["lead_type"], "purchase")
        self.assertEqual(result["priority"], "high")

    def test_quote_request_is_high_priority(self):
        result = evaluate_lead(comment("Please send a quote for 20 units."), analysis(intent="general_question"))
        self.assertEqual(result["lead_type"], "quotation_request")

    def test_wholesale_is_high_priority(self):
        result = evaluate_lead(comment("Do you offer wholesale pricing?"), analysis(intent="pricing_inquiry"))
        self.assertEqual(result["lead_type"], "wholesale")

    def test_non_commercial_comment_is_not_a_lead(self):
        self.assertIsNone(evaluate_lead(comment("Great article, thank you."), analysis(intent="positive_feedback")))

    def test_explicit_extracted_fields_are_preserved(self):
        result = evaluate_lead(comment("Can I buy 10 units?"), analysis(lead_extracted={"quantity": "10", "budget": None}))
        self.assertEqual(result["extracted_data"], {"quantity": "10"})

import unittest
from types import SimpleNamespace

from app.services.automation_service import evaluate_automation


def site(**overrides):
    value = {
        "automation_mode": "safe_auto_reply",
        "automation_confidence_threshold": 0.9,
        "automation_allowed_intents": ["shipping_inquiry"],
        "automation_allowed_sentiments": [],
        "automation_escalate_complaints": True,
        "auto_reply": True,
    }
    value.update(overrides)
    return SimpleNamespace(**value)


def analysis(**overrides):
    value = {
        "intent": "shipping_inquiry",
        "sentiment": "neutral",
        "urgency": "normal",
        "reply": "Shipping takes three days.",
        "reply_confidence": 0.95,
        "reply_safety_state": "safe_to_auto_reply",
        "knowledge_coverage": "sufficient",
    }
    value.update(overrides)
    return value


class AutomationServiceTests(unittest.TestCase):
    def test_manual_mode_only_suggests(self):
        result = evaluate_automation(site(automation_mode="manual_only"), analysis(), "approved")
        self.assertEqual(result["automation_decision"], "suggest_reply")

    def test_suggest_mode_never_publishes(self):
        result = evaluate_automation(site(automation_mode="suggest_replies"), analysis(), "approved")
        self.assertEqual(result["automation_decision"], "suggest_reply")

    def test_safe_mode_can_publish(self):
        result = evaluate_automation(site(), analysis(), "approved")
        self.assertEqual(result["automation_decision"], "auto_reply")

    def test_spam_overrides_safe_mode(self):
        result = evaluate_automation(site(), analysis(), "spam")
        self.assertEqual(result["automation_decision"], "ignore")

    def test_insufficient_knowledge_overrides_safe_mode(self):
        result = evaluate_automation(site(), analysis(reply_safety_state="insufficient_knowledge"), "approved")
        self.assertEqual(result["automation_decision"], "require_approval")

    def test_high_risk_complaint_is_escalated(self):
        result = evaluate_automation(site(), analysis(intent="complaint", urgency="high"), "approved")
        self.assertEqual(result["automation_decision"], "escalate")

    def test_low_confidence_requires_approval(self):
        result = evaluate_automation(site(), analysis(reply_confidence=0.5), "approved")
        self.assertEqual(result["automation_decision"], "require_approval")

    def test_partial_knowledge_can_publish_when_site_threshold_is_met(self):
        result = evaluate_automation(
            site(automation_confidence_threshold=0.6),
            analysis(
                reply_confidence=0.77,
                reply_safety_state="needs_review",
                knowledge_coverage="partial",
            ),
            "approved",
        )
        self.assertEqual(result["automation_decision"], "auto_reply")
        self.assertEqual(result["automation_rule"], "safe_auto_reply.partial_knowledge")

    def test_partial_knowledge_still_respects_site_threshold(self):
        result = evaluate_automation(
            site(automation_confidence_threshold=0.9),
            analysis(
                reply_confidence=0.77,
                reply_safety_state="needs_review",
                knowledge_coverage="partial",
            ),
            "approved",
        )
        self.assertEqual(result["automation_decision"], "require_approval")

    def test_partial_knowledge_with_unsupported_claims_requires_approval(self):
        result = evaluate_automation(
            site(automation_confidence_threshold=0.6),
            analysis(
                reply_confidence=0.77,
                reply_safety_state="needs_review",
                knowledge_coverage="partial",
                unsupported_claims=True,
            ),
            "approved",
        )
        self.assertEqual(result["automation_decision"], "require_approval")

    def test_disallowed_intent_requires_approval(self):
        result = evaluate_automation(site(), analysis(intent="pricing_inquiry"), "approved")
        self.assertEqual(result["automation_decision"], "require_approval")


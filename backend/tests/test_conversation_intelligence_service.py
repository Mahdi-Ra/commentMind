import unittest

from datetime import datetime

from app.services.conversation_intelligence_service import change_percent, insight_candidates, reporting_period


class ConversationIntelligenceTests(unittest.TestCase):
    def test_change_percent_uses_previous_period(self):
        self.assertEqual(change_percent(15, 10), 50.0)
        self.assertEqual(change_percent(5, 10), -50.0)
        self.assertIsNone(change_percent(5, 0))

    def test_candidates_are_grounded_in_provided_metrics(self):
        metrics = {
            "unanswered_by_intent": {"purchase_intent": 2},
            "intent_counts": {"complaint": 1, "order_issue": 0, "shipping_inquiry": 3},
            "intent_changes": {"shipping_inquiry": 50.0},
            "knowledge_gaps": [{"topic": "delivery_times", "label": "Delivery times", "count": 4, "priority": "high"}],
        }
        items = insight_candidates(metrics)
        self.assertTrue(any(item["topic"] == "unanswered_purchase_intent" for item in items))
        self.assertTrue(any(item["topic"] == "delivery_times" for item in items))
        self.assertTrue(any(item["topic"] == "rising_shipping_inquiry" for item in items))

    def test_reporting_period_is_stable_within_a_day(self):
        first = reporting_period(30, datetime(2026, 12, 5, 1, 2, 3))
        second = reporting_period(30, datetime(2026, 12, 5, 23, 59, 59))
        self.assertEqual(first, second)

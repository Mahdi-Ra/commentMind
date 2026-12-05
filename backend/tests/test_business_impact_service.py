import unittest

from app.services.business_impact_service import change_percent, estimated_time_saved_minutes, percentage


class BusinessImpactCalculationTests(unittest.TestCase):
    def test_automation_rate_handles_empty_denominator(self):
        self.assertEqual(percentage(3, 4), 75.0)
        self.assertIsNone(percentage(0, 0))

    def test_time_saved_uses_documented_assumption(self):
        self.assertEqual(estimated_time_saved_minutes(10, 180), 30)
        self.assertEqual(estimated_time_saved_minutes(0, 180), 0)

    def test_period_comparison_requires_previous_data(self):
        self.assertEqual(change_percent(12, 8), 50.0)
        self.assertIsNone(change_percent(3, 0))

import unittest
from types import SimpleNamespace

from app.services.knowledge_gap_service import classify_topic, gap_priority


def comment(text, intent="general_question", coverage="insufficient"):
    return SimpleNamespace(content=text, intent=intent, knowledge_coverage=coverage)


class KnowledgeGapServiceTests(unittest.TestCase):
    def test_similar_shipping_questions_share_topic(self):
        self.assertEqual(classify_topic(comment("How long is international shipping?"))[0], "international_shipping")
        self.assertEqual(classify_topic(comment("Can you ship to Germany?"))[0], "international_shipping")

    def test_unrelated_questions_do_not_share_topic(self):
        self.assertNotEqual(classify_topic(comment("What is your return policy?"))[0], classify_topic(comment("Does it work with macOS?"))[0])

    def test_purchase_gap_is_high_priority(self):
        self.assertEqual(gap_priority(comment("Can I buy this?", "purchase_intent"), 2), "high")

    def test_repeated_gap_priority_increases(self):
        self.assertEqual(gap_priority(comment("How long is delivery?"), 5), "high")

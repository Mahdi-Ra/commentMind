import unittest
from unittest.mock import patch

from app.services.reply_quality_service import evaluate_reply_quality


def match(relevance: float = 0.95) -> dict:
    return {
        "id": "chunk-1",
        "source_name": "Shipping policy",
        "chunk_index": 0,
        "content": "Shipping to Germany takes 3 to 5 business days.",
        "relevance": relevance,
    }


def analysis(**overrides) -> dict:
    value = {
        "intent": "shipping_inquiry",
        "intent_confidence": 0.95,
        "knowledge_support": "supported",
        "unsupported_claims": False,
        "urgency": "normal",
        "reply": "Shipping to Germany takes 3 to 5 business days.",
    }
    value.update(overrides)
    return value


class ReplyQualityServiceTests(unittest.TestCase):
    def test_supported_answer_is_safe_candidate(self):
        result = evaluate_reply_quality("How long is shipping to Germany?", analysis(), [match()])
        self.assertEqual(result["knowledge_coverage"], "sufficient")
        self.assertEqual(result["reply_safety_state"], "safe_to_auto_reply")
        self.assertGreaterEqual(result["reply_confidence"], 0.86)

    def test_partial_evidence_requires_review(self):
        result = evaluate_reply_quality("How long is shipping to Germany?", analysis(knowledge_support="partial"), [match(0.7)])
        self.assertEqual(result["knowledge_coverage"], "partial")
        self.assertEqual(result["reply_safety_state"], "needs_review")

    def test_missing_knowledge_blocks_factual_reply(self):
        result = evaluate_reply_quality("How long is shipping to Germany?", analysis(), [])
        self.assertEqual(result["knowledge_coverage"], "unavailable")
        self.assertEqual(result["reply_safety_state"], "insufficient_knowledge")

    def test_conflicting_or_unsupported_evidence_is_blocked(self):
        result = evaluate_reply_quality(
            "How long is shipping to Germany?",
            analysis(knowledge_support="unsupported", unsupported_claims=True),
            [match()],
        )
        self.assertEqual(result["knowledge_coverage"], "insufficient")
        self.assertEqual(result["reply_safety_state"], "insufficient_knowledge")
        self.assertLessEqual(result["reply_confidence"], 0.35)

    def test_ambiguous_question_requires_review(self):
        result = evaluate_reply_quality(
            "Can you tell me more?",
            analysis(intent="general_question", intent_confidence=0.2),
            [match()],
        )
        self.assertEqual(result["reply_safety_state"], "needs_review")

    def test_sensitive_comment_is_escalated(self):
        result = evaluate_reply_quality(
            "Is this product medically safe for my condition?",
            analysis(intent="product_inquiry"),
            [match()],
        )
        self.assertEqual(result["reply_safety_state"], "sensitive_or_escalation_required")

    def test_supported_non_english_sensitive_comment_is_escalated(self):
        result = evaluate_reply_quality(
            "آیا این محصول برای بیماری من از نظر پزشکی ایمن است؟",
            analysis(intent="product_inquiry"),
            [match()],
        )
        self.assertEqual(result["reply_safety_state"], "sensitive_or_escalation_required")

    def test_configured_threshold_is_respected(self):
        with patch("app.services.reply_quality_service.settings.REPLY_SAFE_CONFIDENCE_THRESHOLD", 0.99):
            result = evaluate_reply_quality("How long is shipping to Germany?", analysis(), [match()])
        self.assertEqual(result["reply_safety_state"], "needs_review")


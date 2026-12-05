import unittest

from app.services.ai_service import _build_system_prompt
from app.services.brand_voice_service import _emoji_count


class BrandVoicePromptTests(unittest.TestCase):
    def test_style_guidance_is_explicitly_separate_from_facts(self):
        prompt = _build_system_prompt(
            site_name="Example Store",
            tone="friendly",
            language="en",
            knowledge_context="Shipping takes 3-5 days.",
            page_context="",
            custom_instructions="",
            brand_voice_context="Style guidance only. Preferred response length: short.",
        )
        self.assertIn("Site knowledge to use when replying", prompt)
        self.assertIn("Brand voice style guidance", prompt)
        self.assertIn("Style guidance only", prompt)

    def test_emoji_count_detects_emoji_for_controlled_learning(self):
        self.assertEqual(_emoji_count("Thanks!"), 0)
        self.assertGreater(_emoji_count("Thanks! 🙂"), 0)

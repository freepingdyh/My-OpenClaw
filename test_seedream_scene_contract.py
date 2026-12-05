# -*- coding: utf-8 -*-
"""Regression checks for the Seedream v4.5 single-Scene contract.

Run: python -m unittest test_seedream_scene_contract
No Discord connection, API keys, or image-generation calls are required.
"""
import ast
from pathlib import Path
import unittest


SOURCE = Path(__file__).with_name("lobster_discord.py").read_text(encoding="utf-8")


def load_helpers():
    tree = ast.parse(SOURCE)
    names = {
        "_ordinary_scene_contract",
        "_ordinary_scene_payload",
        "_ordinary_diary_backup_scene",
        "_ordinary_scene_technical_error",
        "_is_fal_content_policy_error",
        "_is_fal_file_download_error",
    }
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    env = {
        "SEEDREAM_V45_MODEL_ID": "v45",
        "_context_seedream_model_id": lambda trace_context=None: (trace_context or {}).get("model", "v45"),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<scene-contract>", "exec"), env)
    return env


class SceneContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = load_helpers()

    def test_diary_uses_visible_scene_not_narrative(self):
        scene = "午後舞蹈教室，小俠穿深咖色運動套裝，正在整理舞鞋。"
        ctx = {"action": "diary_initial", "authoritative_scene": scene,
               "story": "EXCLUDED_FULL_DIARY", "user_input": "EXCLUDED_USER_DIARY"}
        picked = self.env["_ordinary_scene_contract"]("diary", ctx)
        self.assertEqual(picked, scene)
        final = self.env["_ordinary_scene_payload"](picked, has_reference=True)
        self.assertTrue(final.startswith("場景：" + scene + "\n"))
        self.assertNotIn("EXCLUDED", final)
        self.assertNotIn("DIARY SCENE CONTRACT", final)
        self.assertNotIn("XIAOXIA BODY IDENTITY", final)
        self.assertIn("clothing and accessories only", final)

    def test_cosplay_uses_caption_not_story(self):
        ctx = {"action": "cosplay_initial", "cosplay_scene_caption": "在城堡圖書室閱讀。",
               "story": "EXCLUDED_LONG_STORY"}
        self.assertEqual(self.env["_ordinary_scene_contract"]("cosplay", ctx), "在城堡圖書室閱讀。")

    def test_normal_photo_uses_authoritative_scene(self):
        ctx = {"semantic_contract_locked": True, "authoritative_scene": "在舞蹈教室練習。",
               "semantic_contract": "EXCLUDED_TITLE_AND_WRAPPERS"}
        self.assertEqual(self.env["_ordinary_scene_contract"]("photo_reference", ctx), "在舞蹈教室練習。")
        self.assertEqual(self.env["_ordinary_scene_contract"]("photo_reference", dict(ctx, pose_generation_contract="pose")), "")
        self.assertEqual(self.env["_ordinary_scene_contract"]("photo_reference", dict(ctx, model="v5")), "")

    def test_missing_scene_is_not_silently_replaced_by_full_story(self):
        with self.assertRaises(ValueError):
            self.env["_ordinary_scene_contract"]("diary", {"action": "diary_initial", "story": "long"})

    def test_technical_fallback_has_three_independent_outfit_designs(self):
        visual = {"scene_summary": "舞蹈教室", "action_summary": "整理舞鞋",
                  "mood": "自然光", "camera_framing": "half_body",
                  "authoritative_scene": "OLD_OUTFIT W129",
                  "outfit_summary": "OLD_OUTFIT W129"}
        prompts = [self.env["_ordinary_diary_backup_scene"](visual, level) for level in (3, 4, 5)]
        self.assertEqual(len(set(prompts)), 3)
        for prompt in prompts:
            self.assertIn("舞蹈教室", prompt)
            self.assertIn("整理舞鞋", prompt)
            self.assertIn("自創", prompt)
            self.assertNotIn("W129", prompt)
            self.assertNotIn("OLD_OUTFIT", prompt)

    def test_policy_error_is_not_a_download_or_technical_error(self):
        policy = "[{'loc': ['body', 'image_urls', 0], 'type': 'content_policy_violation'}]"
        self.assertTrue(self.env["_is_fal_content_policy_error"](policy))
        self.assertFalse(self.env["_is_fal_file_download_error"](policy))
        self.assertFalse(self.env["_ordinary_scene_technical_error"](policy))
        self.assertTrue(self.env["_ordinary_scene_technical_error"]("connection reset"))
        self.assertTrue(self.env["_is_fal_file_download_error"]("file_download_error"))


if __name__ == "__main__":
    unittest.main()

import copy
import math
import unittest

from ranker import rank


class RankerTests(unittest.TestCase):
    def assert_result_shape(self, item):
        self.assertEqual(set(item), {"path", "line", "text", "score"})
        self.assertIsInstance(item["path"], str)
        self.assertIsInstance(item["line"], int)
        self.assertIsInstance(item["text"], str)
        self.assertIsInstance(item["score"], float)
        self.assertGreaterEqual(item["line"], 1)
        self.assertGreater(item["score"], 0.0)
        self.assertTrue(math.isfinite(item["score"]))

    def test_chinese_bigram_literal_ranking_and_line_numbers(self):
        docs = {
            "b.txt": "第一行无关\n这里讨论新能源汽车电池。\n最后一行",
            "a.txt": "新能源汽车\n其他",
            "noise.txt": "今天天气晴朗。",
        }
        results = rank("新能源汽车", docs)
        self.assertEqual([item["path"] for item in results], ["a.txt", "b.txt"])
        for item in results:
            self.assert_result_shape(item)
        self.assertEqual(results[0]["line"], 1)
        self.assertEqual(results[1]["line"], 2)
        self.assertEqual(results[1]["text"], "这里讨论新能源汽车电池。")

    def test_english_words_are_case_insensitive_and_boundary_aware(self):
        docs = {
            "sub.txt": "The CAT sat on the mat.\nCategory theory.\nconcatenate",
            "other.txt": "A cat runs.",
        }
        results = rank("Cat", docs)
        self.assertEqual(
            [(item["path"], item["line"]) for item in results],
            [("other.txt", 1), ("sub.txt", 1)],
        )

    def test_literal_outranks_expansion_even_when_expansion_repeats(self):
        docs = {
            "literal.txt": "这里讨论电脑。",
            "semantic.txt": "计算机 " * 30,
        }
        results = rank("电脑", docs, expansions=["计算机"])
        self.assertEqual(
            [item["path"] for item in results], ["literal.txt", "semantic.txt"]
        )
        self.assertGreater(results[0]["score"], results[1]["score"])

    def test_expansion_hit_is_returned_below_literal_and_irrelevant_is_dropped(self):
        docs = {
            "doctor.txt": "医生很耐心。",
            "synonym.txt": "大夫很耐心。",
            "weather.txt": "天气晴朗。",
        }
        results = rank("医生", docs, expansions=["大夫"])
        self.assertEqual(
            [item["path"] for item in results], ["doctor.txt", "synonym.txt"]
        )
        self.assertGreater(results[0]["score"], results[1]["score"])

    def test_mixed_chinese_english_and_partial_coverage(self):
        docs = {
            "both.txt": "AI芯片发布",
            "partial.txt": "国产芯片发布",
            "air.txt": "air 模型发布",
            "ai_only.txt": "AI 模型发布",
        }
        results = rank("AI 芯片", docs)
        self.assertEqual(results[0]["path"], "both.txt")
        self.assertEqual(
            {item["path"] for item in results},
            {"both.txt", "partial.txt", "ai_only.txt"},
        )
        by_path = {item["path"]: item for item in results}
        self.assertGreater(
            by_path["both.txt"]["score"], by_path["partial.txt"]["score"]
        )
        self.assertGreater(
            by_path["both.txt"]["score"], by_path["ai_only.txt"]["score"]
        )

    def test_long_line_excerpt_is_centered_near_hit_and_bounded(self):
        prefix = "甲" * 500
        hit = "关键命中"
        suffix = "乙" * 500
        line = prefix + hit + suffix
        results = rank("关键命中", {"long.txt": line})
        self.assertEqual(len(results), 1)
        text = results[0]["text"]
        self.assertIn(hit, text)
        self.assertEqual(len(text), 240)
        self.assertIn(text, line)

    def test_at_most_three_hits_per_document_and_limit(self):
        docs = {
            "many.txt": "苹果手机\n" * 5,
            "other.txt": "苹果手机\n" * 3,
            "noise.txt": "无关内容\n" * 2,
        }
        results = rank("苹果手机", docs)
        self.assertEqual(
            [item["path"] for item in results],
            ["many.txt"] * 3 + ["other.txt"] * 3,
        )
        self.assertEqual(
            [item["line"] for item in results if item["path"] == "many.txt"],
            [1, 2, 3],
        )
        self.assertEqual(len(rank("苹果手机", docs, limit=2)), 2)
        self.assertEqual(rank("苹果手机", docs, limit=0), [])

    def test_deterministic_across_mapping_order_and_no_input_mutation(self):
        docs_a = {
            "c.txt": "量子计算",
            "a.txt": "量子计算",
            "b.txt": "量子计算",
            "z.txt": "无关",
        }
        docs_b = dict(reversed(list(docs_a.items())))
        expansions = ["量子运算"]
        docs_snapshot = copy.deepcopy(docs_a)
        expansions_snapshot = list(expansions)
        first = rank("量子计算", docs_a, expansions, limit=2)
        second = rank("量子计算", docs_b, tuple(expansions), limit=2)
        self.assertEqual(first, second)
        self.assertEqual([item["path"] for item in first], ["a.txt", "b.txt"])
        self.assertEqual(docs_a, docs_snapshot)
        self.assertEqual(expansions, expansions_snapshot)

    def test_empty_punctuation_or_unmatched_query_returns_nothing(self):
        docs = {"a.txt": "任意内容。", "b.txt": "abc"}
        self.assertEqual(rank("", docs, expansions=["任意"]), [])
        self.assertEqual(rank("   ，。！？  ", docs, expansions=["任意"]), [])
        self.assertEqual(rank("完全不存在", docs), [])

    def test_result_shape_and_scores_sorted_descending(self):
        docs = {
            "b.txt": "人工智能与机器学习\n人工智能\n机器学习",
            "a.txt": "机器学习",
            "c.txt": "无关",
        }
        results = rank("人工智能 机器学习", docs, limit=8)
        self.assertGreaterEqual(len(results), 3)
        for item in results:
            self.assert_result_shape(item)
        scores = [item["score"] for item in results]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual((results[0]["path"], results[0]["line"]), ("b.txt", 1))

    def test_single_character_chinese_query(self):
        docs = {"a.txt": "这辆车很好", "b.txt": "天气不错"}
        results = rank("车", docs)
        self.assertEqual([item["path"] for item in results], ["a.txt"])

    def test_long_line_excerpt_around_expansion_hit(self):
        line = "前" * 400 + "大夫" + "后" * 400
        results = rank("医生", {"long.txt": line}, expansions=["大夫"])
        self.assertEqual(len(results), 1)
        text = results[0]["text"]
        self.assertIn("大夫", text)
        self.assertEqual(len(text), 240)
        self.assertIn(text, line)


if __name__ == "__main__":
    unittest.main()
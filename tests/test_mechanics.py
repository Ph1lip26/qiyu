import unittest

from mechanics import solve


class TestLoadTransfer(unittest.TestCase):
    def test_front_acceleration_example(self):
        text = ("水平路面，车重1500 kg，轴距2.5米，质心高0.5米，向前加速度4 m/s²，"
                "不计阻力。仅回答前轴法向载荷变化量（带正负号，单位 N）。")
        out = solve(text)
        self.assertIsNotNone(out)
        self.assertIn("ΔN前 = -m·a·h/L", out)
        self.assertIn("-1500×4×0.5/2.5", out)
        self.assertIn("-1200 N", out)
        self.assertIn("ΔN后 = +1200 N", out)
        self.assertIn("ΔN前 + ΔN后 = 0 N", out)

    def test_rear_acceleration_mm(self):
        text = ("水平路面，质量1000 kg，轴距2500 mm，质心高度500 mm，向前加速度2 m/s²，"
                "忽略空气阻力。求后轴法向载荷变化量。")
        out = solve(text)
        self.assertIsNotNone(out)
        self.assertIn("ΔN后 = +m·a·h/L", out)
        self.assertIn("+400 N", out)
        self.assertIn("ΔN前 + ΔN后 = 0 N", out)

    def test_braking_front_positive(self):
        text = ("水平路面，车重1500 kg，轴距2.5 m，质心高0.5 m，制动减速度4 m/s²，"
                "不计阻力。前轴法向载荷变化量是多少？")
        out = solve(text)
        self.assertIsNotNone(out)
        self.assertIn("+1200 N", out)
        self.assertIn("ΔN后 = -1200 N", out)

    def test_braking_rear_negative(self):
        text = ("水平路面，车重1500 kg，轴距2.5 m，重心高0.5 m，刹车减速度4 m/s^2，"
                "不计阻力。后轴法向载荷变化量。")
        out = solve(text)
        self.assertIsNotNone(out)
        self.assertIn("-1200 N", out)
        self.assertIn("ΔN前 = +1200 N", out)

    def test_mm_and_decimal_values(self):
        text = ("水平路面，车重1200 kg，轴距3000 mm，质心高400 mm，向前加速度3 m/s²，"
                "不计阻力。前轴法向载荷变化量？")
        out = solve(text)
        self.assertIsNotNone(out)
        self.assertIn("-480 N", out)

    def test_signed_acceleration(self):
        text = ("水平路面，车重1500 kg，轴距2.5米，质心高0.5米，加速度-4 m/s²，"
                "不计阻力。前轴法向载荷变化量？")
        out = solve(text)
        self.assertIsNotNone(out)
        self.assertIn("+1200 N", out)

    def test_without_only_answer_returns_full_check(self):
        text = ("水平路面，质量1000 kg，轴距2500 mm，质心高500 mm，向前加速度1 m/s²，"
                "忽略阻力。后轴法向载荷变化量是多少？")
        out = solve(text)
        self.assertIsNotNone(out)
        self.assertIn("+200 N", out)
        self.assertIn("复核", out)
        self.assertIn("0 N", out)

    def test_accelerating_phrase_and_no_resistance(self):
        text = ("水平路面，车重1500 kg，轴距2.5米，质心高0.5米，以4 m/s²加速，"
                "无阻力。前轴法向载荷变化量？")
        out = solve(text)
        self.assertIsNotNone(out)
        self.assertIn("-1200 N", out)

    def test_direction_after_comma(self):
        text = ("水平路面，车重1500 kg，轴距2.5米，质心高0.5米，加速度4 m/s²，"
                "方向向后，不计阻力。前轴法向载荷变化量？")
        out = solve(text)
        self.assertIsNotNone(out)
        self.assertIn("+1200 N", out)


class TestOpenDifferential(unittest.TestCase):
    def test_locked_left_only_number(self):
        text = "理想对称开放式差速器，壳体转速300 rpm，左半轴锁止，右半轴转速是多少？仅答数字。"
        self.assertEqual(solve(text), "600")

    def test_locked_right_swap_only_number(self):
        text = "理想对称开放式差速器，壳体转速300 rpm，右半轴锁止，左半轴转速是多少？只答数字。"
        self.assertEqual(solve(text), "600")

    def test_nonzero_left_shaft(self):
        text = ("理想对称开放式差速器，壳体转速300 rpm，左半轴转速120 rpm，"
                "右半轴转速是多少？仅答数字。")
        self.assertEqual(solve(text), "480")

    def test_nonzero_right_shaft_swap(self):
        text = ("理想对称开放式差速器，壳体转速300 rpm，右半轴转速120 rpm，"
                "左半轴转速是多少？仅答数字。")
        self.assertEqual(solve(text), "480")

    def test_structured_output_has_check(self):
        text = ("理想对称开放式差速器，壳体转速250 rpm，右半轴锁止，"
                "左半轴转速是多少？")
        out = solve(text)
        self.assertIsNotNone(out)
        self.assertIn("2n壳 = n左 + n右", out)
        self.assertIn("n左 = +500 rpm", out)
        self.assertIn("复核", out)
        self.assertIn("250 rpm", out)

    def test_shaft_speed_with_r_per_min_and_swap_question(self):
        text = ("理想对称开放式差速器，壳体转速300 r/min，左半轴转速120 r/min，"
                "求右半轴转速。仅答数字。")
        self.assertEqual(solve(text), "480")


class TestRejections(unittest.TestCase):
    def test_missing_ignore_resistance(self):
        text = ("水平路面，车重1500 kg，轴距2.5米，质心高0.5米，向前加速度4 m/s²。"
                "前轴法向载荷变化量？")
        self.assertIsNone(solve(text))

    def test_missing_units(self):
        text = ("水平路面，不计阻力，车重1500，轴距2.5，质心高0.5，向前加速度4。"
                "前轴法向载荷变化量？")
        self.assertIsNone(solve(text))

    def test_ambiguous_acceleration_direction(self):
        text = ("水平路面，不计阻力，车重1500 kg，轴距2.5米，质心高0.5米，加速度4 m/s²。"
                "前轴法向载荷变化量？")
        self.assertIsNone(solve(text))

    def test_slope_not_applicable(self):
        text = ("上坡路面，不计阻力，车重1500 kg，轴距2.5米，质心高0.5米，"
                "向前加速度4 m/s²。前轴法向载荷变化量？")
        self.assertIsNone(solve(text))

    def test_resistance_counted(self):
        text = ("水平路面，计入空气阻力，车重1500 kg，轴距2.5米，质心高0.5米，"
                "向前加速度4 m/s²。前轴法向载荷变化量？")
        self.assertIsNone(solve(text))

    def test_both_axles_ambiguous(self):
        text = ("水平路面，不计阻力，车重1500 kg，轴距2.5米，质心高0.5米，"
                "向前加速度4 m/s²。求前轴和后轴法向载荷变化量。")
        self.assertIsNone(solve(text))

    def test_static_load_not_load_change(self):
        text = ("水平路面，不计阻力，车重1500 kg，轴距2.5米，质心高0.5米。"
                "前轴法向载荷是多少？")
        self.assertIsNone(solve(text))

    def test_incomplete_parameters(self):
        text = ("水平路面，不计阻力，车重1500 kg，质心高0.5米，向前加速度4 m/s²。"
                "前轴法向载荷变化量？")
        self.assertIsNone(solve(text))

    def test_limited_slip_not_open(self):
        text = "理想对称限滑差速器，壳体转速300 rpm，左半轴锁止，右半轴转速是多少？仅答数字。"
        self.assertIsNone(solve(text))

    def test_asymmetric_not_applicable(self):
        text = "非对称开放式差速器，壳体转速300 rpm，左半轴锁止，右半轴转速是多少？仅答数字。"
        self.assertIsNone(solve(text))

    def test_differential_missing_rpm_unit(self):
        text = "理想对称开放式差速器，壳体转速300，左半轴锁止，右半轴转速是多少？仅答数字。"
        self.assertIsNone(solve(text))

    def test_halfshaft_missing_unit(self):
        text = ("理想对称开放式差速器，壳体转速300 rpm，左半轴转速120，"
                "右半轴转速是多少？仅答数字。")
        self.assertIsNone(solve(text))

    def test_both_halfshafts_given_ambiguous(self):
        text = ("理想对称开放式差速器，壳体转速300 rpm，左半轴转速120 rpm，"
                "右半轴转速120 rpm，左半轴转速是多少？仅答数字。")
        self.assertIsNone(solve(text))

    def test_unrelated_or_invalid(self):
        self.assertIsNone(solve("今天天气怎么样？"))
        self.assertIsNone(solve("理想对称开放式差速器，左半轴锁止，右半轴转速是多少？"))
        self.assertIsNone(solve(""))
        self.assertIsNone(solve(None))


if __name__ == "__main__":
    unittest.main(verbosity=2)
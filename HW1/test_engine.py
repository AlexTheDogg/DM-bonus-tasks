"""Проверки программы. Запуск из HW1: python -m unittest -v."""

import unittest

from engine import (
    check, complement, difference, first_block, parse, power_set, show, subset,
    universe,
)
from task_a import EXAMPLES, operations


class SetTests(unittest.TestCase):
    def test_mask_and_display(self):
        self.assertEqual(universe(4), 15)
        self.assertEqual(show(5), "{1, 3}")
        self.assertEqual(show(0), "{}")
        self.assertEqual((5).bit_count(), 2)

    def test_operations(self):
        u = universe(4)
        eq = parse("(A | B) ^ (A & B) = A - B")
        self.assertEqual(eq.sides([5, 6], u), (3, 1))
        self.assertEqual(complement(5, u), 10)
        self.assertEqual(difference(5, 6), 1)
        self.assertTrue(subset(1, 5))
        self.assertFalse(subset(5, 6))

    def test_power_set(self):
        for a in range(64):
            expected = [s for s in reversed(range(64)) if (s | a) == a]
            self.assertEqual(list(power_set(a)), expected)
            self.assertEqual(len(expected), 2 ** a.bit_count())

    def test_invalid_masks(self):
        for n, a, b in [(3, -1, 2), (3, 1, 8), (-1, 0, 0)]:
            with self.assertRaises(ValueError):
                operations(n, a, b)
        with self.assertRaises(ValueError):
            list(power_set(-1))


class ParserTests(unittest.TestCase):
    def test_names(self):
        eq = parse("name_1 | A = A | name_1")
        self.assertEqual(eq.names, ("name_1", "A"))
        self.assertFalse(check(parse("a = A"), 1).law)

    def test_precedence_and_associativity(self):
        for text in (
            "A | B & C = A | (B & C)", "A - B - C = (A - B) - C",
            "A | B ^ C = (A | B) ^ C", "A - B & C = (A - B) & C",
            "~A & B = (~A) & B", " ~ ~ A = A ",
        ):
            with self.subTest(text=text):
                self.assertTrue(check(parse(text), 3, "full").law)

    def test_symbols(self):
        for text in ("¬(A ∪ B) = ~A ∩ ~B", r"A △ B = (A ∖ B) ∪ (B \ A)", "A Δ B = B ^ A"):
            self.assertTrue(check(parse(text), 3, "full").law)

    def test_bad_input(self):
        for text in ("", "A", "A = ", "A B = B", "A = B =", "A = ()", "(A = A",
                     "A | = C", "A $ B = A", "A = (B & )", "A = B C", "~ = A"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "Позиция"):
                parse(text)

    def test_extra_bracket_position(self):
        for text in ("A = B)", "A ∩ B) = A"):
            with self.assertRaisesRegex(ValueError, r"Позиция 6\. Лишняя"):
                parse(text)


class EngineTests(unittest.TestCase):
    def test_seven_predictions(self):
        counts = [(64, 4), (64, 4), (512, 8), (8, 2), (10, 4), (64, 4), (66, 6)]
        self.assertEqual(len(EXAMPLES), len(counts))
        for (text, predicted), pair in zip(EXAMPLES, counts):
            for mode, value in zip(("full", "fast"), pair):
                with self.subTest(text=text, mode=mode):
                    result = check(parse(text), 3, mode)
                    self.assertEqual(result.law, predicted)
                    self.assertEqual(result.checked if predicted else result.first_bad, value)

    def test_witnesses(self):
        for mode in ("full", "fast"):
            one = check(parse("A - B = A"), 3, mode)
            two = check(parse("(A - B) - C = A - (B - C)"), 3, mode)
            self.assertEqual(one.witness, {"A": 1, "B": 1})
            self.assertEqual(two.witness, {"A": 1, "B": 0, "C": 1})
            for result in (one, two):
                self.assertEqual((result.left, result.right), (0, 1))

    def test_empty_universe(self):
        for text, _ in EXAMPLES:
            for mode in ("full", "fast"):
                result = check(parse(text), 0, mode)
                self.assertTrue(result.law)
                self.assertEqual(result.checked, 1)

    def test_complement_lifted_to_original_universe(self):
        for n in (1, 5, 100):
            result = check(parse("~A = A"), n, "fast")
            self.assertEqual((result.left, result.right), ((1 << n) - 1, 0))

    def test_column_construction(self):
        for n in range(1, 6):
            bits = min(9, 3 * n)
            columns, ones = first_block(3, n, bits)
            for row in range(1 << bits):
                self.assertEqual((ones >> (n * row)) & universe(n), 1)
                for i, column in enumerate(columns):
                    actual = (column >> (n * row)) & universe(n)
                    expected = (row >> (n * i)) & universe(n)
                    self.assertEqual(actual, expected)

    def test_blocks_against_single_rows(self):
        for text, _ in EXAMPLES:
            eq = parse(text)
            for mode in ("full", "fast"):
                for n in (1, 2, 3, 4):
                    ref = check(eq, n, mode, block_bits=0)
                    for bits in (1, 3, 5, 16):
                        got = check(eq, n, mode, block_bits=bits)
                        self.assertEqual(got.first_bad, ref.first_bad)
                        self.assertEqual(got.witness, ref.witness)
                        self.assertEqual((got.left, got.right), (ref.left, ref.right))
                        if got.law:
                            self.assertEqual(got.checked, ref.checked)

    def test_cross_block_counterexample(self):
        eq = parse("A & B & C & D = A - A")
        result = check(eq, 6, "full")
        self.assertEqual(result.first_bad, 1 + sum(1 << (6 * i) for i in range(4)))
        self.assertEqual(result.witness, dict.fromkeys("ABCD", 1))
        self.assertEqual(result.checked, 5 * 65536)

    def test_large_true_identity(self):
        eq = parse("(A & B) | (C & D) = (D & C) | (B & A)")
        for mode, expected in (("full", 2 ** 24), ("fast", 16)):
            result = check(eq, 6, mode)
            self.assertTrue(result.law)
            self.assertEqual(result.checked, expected)

    def test_invalid_parameters(self):
        eq = parse("A = A")
        with self.assertRaises(ValueError):
            check(eq, -1)
        with self.assertRaises(ValueError):
            check(eq, 4, "unknown")
        with self.assertRaises(ValueError):
            check(eq, 4, block_bits=-1)


if __name__ == "__main__":
    unittest.main()

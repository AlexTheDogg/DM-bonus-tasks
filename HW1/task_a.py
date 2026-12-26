"""Консольная программа к задаче A. Запуск без параметров показывает примеры."""

import argparse

from engine import (
    Result, check, complement, difference, parse, power_set, show, subset, universe,
)

EXAMPLES = (
    ("~(A | B) = ~A & ~B", True),
    ("~(A & B) = ~A | ~B", True),
    ("A & (B | C) = (A & B) | (A & C)", True),
    ("~~A = A", True),
    ("A - B = A", False),
    ("A ^ B = B ^ A", True),
    ("(A - B) - C = A - (B - C)", False),
)


def verdict(law: bool) -> str:
    return "закон" if law else "опечатка"


def report(result: Result) -> None:
    if result.law:
        print(f"закон, проверено наборов: {result.checked}")
    else:
        print(f"опечатка, первый контрпример в строке {result.first_bad}")
        print("  " + "  ".join(f"{key} = {show(value)}"
                               for key, value in result.witness.items()))
        print(f"  слева {show(result.left)}, справа {show(result.right)}")


def demo() -> None:
    print("U = {1, 2, 3}")
    for text, predicted in EXAMPLES:
        print(f"\n{text}\nПрогноз: {verdict(predicted)}")
        eq = parse(text)
        for mode in ("full", "fast"):
            result = check(eq, 3, mode)
            print(f"{mode}: ", end="")
            report(result)
            if result.law != predicted:
                raise RuntimeError(f"Прогноз не совпал с вердиктом для {text}")


def operations(n: int, a: int, b: int) -> None:
    u = universe(n)
    if min(a, b) < 0 or max(a, b) > u:
        raise ValueError("Маски должны быть от 0 до 2**n - 1.")
    print(f"A = {show(a)}, B = {show(b)}")
    print(f"|A| = {a.bit_count()}, |B| = {b.bit_count()}")
    print("A | B =", show(a | b))
    print("A & B =", show(a & b))
    print("A - B =", show(difference(a, b)))
    print("A ^ B =", show(a ^ b))
    print("~A =", show(complement(a, u)))
    print("A является подмножеством B:", "да" if subset(a, b) else "нет")
    print("|P(A)| =", 1 << a.bit_count())
    if a.bit_count() <= 12:
        print("P(A) = {" + ", ".join(show(s) for s in power_set(a)) + "}")
    else:
        print("Перечисление P(A) в консоли отключено при |A| > 12.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Движок тождеств над множествами")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("demo", help="семь равенств из условия")
    verify = commands.add_parser("check", help="проверить одно равенство")
    verify.add_argument("mode", choices=["full", "fast"])
    verify.add_argument("n", type=int, help="число элементов универсума")
    verify.add_argument("equation", help="равенство в кавычках")
    sets = commands.add_parser("sets", help="операции с десятичными масками A и B")
    for name in ("n", "a", "b"):
        sets.add_argument(name, type=int)

    args = parser.parse_args()
    try:
        if args.command == "check":
            report(check(parse(args.equation), args.n, args.mode))
        elif args.command == "sets":
            operations(args.n, args.a, args.b)
        else:
            demo()
    except ValueError as exc:
        parser.exit(1, f"Ошибка. {exc}\n")


if __name__ == "__main__":
    main()

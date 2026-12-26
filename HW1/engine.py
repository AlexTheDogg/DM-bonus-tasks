"""Движок равенств над подмножествами конечного универсума."""

from dataclasses import dataclass
from operator import and_, or_, xor
import re
from typing import Iterator


def universe(n: int) -> int:
    if n < 0:
        raise ValueError("Размер универсума не может быть отрицательным.")
    return (1 << n) - 1


def difference(a: int, b: int) -> int:
    return a & ~b


def complement(a: int, u: int) -> int:
    return u & ~a


def subset(a: int, b: int) -> bool:
    return difference(a, b) == 0


def power_set(a: int) -> Iterator[int]:
    """Все подмаски a в убывающем порядке, включая нулевую."""
    if a < 0:
        raise ValueError("Маска должна быть неотрицательной.")
    s = a
    while True:
        yield s
        if s == 0:
            return
        s = (s - 1) & a


def show(mask: int) -> str:
    """Биту 0 соответствует элемент 1, биту 1 — элемент 2 и т. д."""
    return "{" + ", ".join(str(i + 1) for i in range(mask.bit_length())
                           if mask & (1 << i)) + "}"


ALIASES = str.maketrans({
    "∪": "|", "∩": "&", "∖": "-", "\\": "-", "△": "^", "Δ": "^", "¬": "~",
})
NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
BINARY = {"|": or_, "&": and_, "-": difference, "^": xor}
Program = tuple[int | str, ...]


def evaluate(code: Program, values: list[int], u: int) -> int:
    stack = []
    for token in code:
        if isinstance(token, int):
            stack.append(values[token])
        elif token == "~":
            stack[-1] = complement(stack[-1], u)
        else:
            right = stack.pop()
            stack[-1] = BINARY[token](stack[-1], right)
    return stack[0]


@dataclass(frozen=True)
class Equation:
    names: tuple[str, ...]
    left: Program
    right: Program

    def sides(self, values: list[int], u: int) -> tuple[int, int]:
        return evaluate(self.left, values, u), evaluate(self.right, values, u)


class Parser:
    """Рекурсивный спуск. Порядок переменных определяется первым появлением."""

    def __init__(self, source: str):
        self.text = source.translate(ALIASES)
        self.pos = 0
        self.indices = {}
        self.code = []

    def error(self, reason: str) -> None:
        raise ValueError(f"Позиция {self.pos + 1}. {reason}")

    def peek(self) -> str:
        while self.pos < len(self.text) and self.text[self.pos].isspace():
            self.pos += 1
        return self.text[self.pos:self.pos + 1]

    def factor(self) -> None:
        token = self.peek()
        if token == "~":
            self.pos += 1
            self.factor()
            self.code.append("~")
        elif token == "(":
            self.pos += 1
            self.expression()
            if self.peek() != ")":
                self.error("Ожидалась закрывающая скобка ')'.")
            self.pos += 1
        else:
            match = NAME.match(self.text, self.pos)
            if not match:
                self.error("Ожидалась переменная, дополнение или открывающая скобка.")
            index = self.indices.setdefault(match.group(), len(self.indices))
            self.code.append(index)
            self.pos = match.end()

    def term(self) -> None:
        self.factor()
        while self.peek() in {"&", "-"}:
            op = self.text[self.pos]
            self.pos += 1
            self.factor()
            self.code.append(op)

    def expression(self) -> None:
        self.term()
        while self.peek() in {"|", "^"}:
            op = self.text[self.pos]
            self.pos += 1
            self.term()
            self.code.append(op)

    def side(self) -> Program:
        self.code = []
        self.expression()
        if self.peek() == ")":
            self.error("Лишняя закрывающая скобка ')'.")
        return tuple(self.code)

    def parse(self) -> Equation:
        left = self.side()
        if self.peek() != "=":
            self.error("Между частями равенства нужен знак '='.")
        self.pos += 1
        right = self.side()
        if self.peek():
            self.error("Лишние символы после правой части.")
        return Equation(tuple(self.indices), left, right)


def parse(text: str) -> Equation:
    try:
        return Parser(text).parse()
    except RecursionError:
        raise ValueError("Слишком глубокая вложенность скобок или дополнений.") from None


@dataclass(frozen=True)
class Result:
    checked: int 
    first_bad: int | None = None  
    witness: dict[str, int] | None = None
    left: int | None = None
    right: int | None = None

    @property
    def law(self) -> bool:
        return self.first_bad is None


def first_block(k: int, width: int, bits: int) -> tuple[list[int], int]:
    """Упаковать строки 0, ..., 2**bits - 1. Одно целое число на переменную."""
    columns = [0] * k
    ones = 1
    for bit in range(bits):
        shift = width * (1 << bit)
        variable, offset = divmod(bit, width)
        for i in range(variable + 1):
            columns[i] |= columns[i] << shift
        columns[variable] |= ones << (shift + offset)
        ones |= ones << shift
    return columns, ones


def check(eq: Equation, n: int, mode: str = "fast", *, block_bits: int = 16) -> Result:
    """Проверить равенство. При block_bits=0 обрабатывается одна строка за раз."""
    if mode not in {"full", "fast"}:
        raise ValueError("Выберите режим full или fast.")
    if not 0 <= block_bits <= 16:
        raise ValueError("Показатель размера блока должен быть от 0 до 16.")
    original = universe(n)
    if n == 0:
        return Result(checked=1) 

    k = len(eq.names)
    width = n if mode == "full" else 1
    mask = universe(width)
    total = 1 << (k * width)
    bits = min(block_bits, k * width, max(0, 19 - (width - 1).bit_length()))
    size = 1 << bits
    base, ones = first_block(k, width, bits)
    packed_u = mask * ones

    for start in range(0, total, size):
        columns = base.copy()
        for i in range(bits // width, k):
            fixed = (start >> (i * width)) & mask
            columns[i] |= fixed * ones

        left, right = eq.sides(columns, packed_u)
        unequal = left ^ right
        if not unequal:
            continue

        position = (unequal & -unequal).bit_length() - 1
        row = start + position // width
        values = [(row >> (i * width)) & mask for i in range(k)]
        a, b = eq.sides(values, original)
        return Result(start + size, row + 1, dict(zip(eq.names, values)), a, b)
    return Result(checked=total)

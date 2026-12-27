"""ДЗ 4, A. Анализ четырёхбитной подстановки по таблице истинности."""

import argparse


PRESENT = tuple(int(c, 16) for c in "C56B90AD3EF84712")
AFFINE = tuple(x ^ 1 for x in range(16))
SIZE = 16


def inverse_table(table):
    """Обратное отображение для перестановки четырёхбитных слов."""
    if len(table) != SIZE or set(table) != set(range(SIZE)):
        raise ValueError("S-блок должен содержать каждый выход от 0 до F ровно один раз")
    inverse = [0] * SIZE
    for x, y in enumerate(table):
        inverse[y] = x
    return tuple(inverse)


def coordinates(table):
    """Таблицы S0, S1, S2, S3, младший бит имеет индекс 0."""
    return [[(y >> i) & 1 for y in table] for i in range(4)]


def anf(truth):
    """Булево преобразование Мёбиуса. Бит маски включает переменную."""
    coeff = list(truth)
    for i in range(4):
        for mask in range(SIZE):
            if mask & (1 << i):
                coeff[mask] ^= coeff[mask ^ (1 << i)]
    return [mask for mask, bit in enumerate(coeff) if bit]


def polynomial(masks):
    return " ⊕ ".join(
        "·".join(f"x{i}" for i in range(4) if mask & (1 << i)) or "1"
        for mask in masks
    ) or "0"


def evaluate_anf(masks, x):
    return sum((mask & x) == mask for mask in masks) % 2


def difference_table(table):
    """Строка a, столбец b: число входов x с заданной XOR-разностью."""
    ddt = [[0] * SIZE for _ in range(SIZE)]
    for a in range(SIZE):
        for x in range(SIZE):
            b = table[x] ^ table[x ^ a]
            ddt[a][b] += 1
    return ddt


def nonlinearity(truth):
    """Расстояние до ближайшей аффинной функции и все минимизаторы."""
    best = SIZE + 1
    nearest = []
    for mask in range(SIZE):
        for constant in range(2):
            distance = sum(
                bit != (((x & mask).bit_count() & 1) ^ constant)
                for x, bit in enumerate(truth)
            )
            if distance < best:
                best = distance
                nearest.clear()
            if distance == best:
                nearest.append((mask, constant))
    return best, nearest


def affine_polynomial(mask, constant):
    masks = ([0] if constant else []) + [
        1 << i for i in range(4) if mask & (1 << i)
    ]
    return polynomial(masks)


def lut_words(truths):
    """Бит x числа памяти соответствует входному адресу x."""
    return [sum(bit << x for x, bit in enumerate(t)) for t in truths]


def lut_value(words, x):
    return sum(((word >> x) & 1) << i for i, word in enumerate(words))


def show(title, table):
    print(f"\n{title}")
    inverse = inverse_table(table)
    print("x:     ", " ".join(f"{x:X}" for x in range(SIZE)))
    print("S(x):  ", " ".join(f"{x:X}" for x in table))
    print("S^-1:  ", " ".join(f"{x:X}" for x in inverse))
    print("Биекция: да")

    truths = coordinates(table)
    degrees = []
    print("\nАНФ и нелинейность:")
    for i, truth in enumerate(truths):
        masks = anf(truth)
        degree = max((m.bit_count() for m in masks), default=0)
        degrees.append(degree)
        assert all(evaluate_anf(masks, x) == truth[x] for x in range(SIZE))
        nl, nearest = nonlinearity(truth)
        print(f"S{i} = {polynomial(masks)}")
        print(f"  степень {degree}, мономов {len(masks)}, NL = {nl}")
        print("  ближайшие аффинные:", ", ".join(
            affine_polynomial(mask, constant) for mask, constant in nearest
        ))
        if i == 0:
            mask, constant = nearest[0]
            mismatches = [
                x for x, bit in enumerate(truth)
                if bit != (((x & mask).bit_count() & 1) ^ constant)
            ]
            print("  проверка расстояния до", affine_polynomial(mask, constant),
                  ": несовпадения на", " ".join(f"{x:X}" for x in mismatches) or "нет")
    print("Степень S-блока:", max(degrees))

    ddt = difference_table(table)
    print("\nDDT (строка a, столбец b):")
    print("     " + " ".join(f"{b:>2X}" for b in range(SIZE)))
    for a, row in enumerate(ddt):
        print(f" {a:X} | " + " ".join(f"{value:2d}" for value in row))
    assert all(sum(row) == SIZE for row in ddt)
    assert all(ddt[a][0] == 0 for a in range(1, SIZE))
    maximum = max(max(row) for row in ddt[1:])
    a, b = next(
        (a, b) for a in range(1, SIZE) for b in range(SIZE)
        if ddt[a][b] == maximum
    )
    pairs = [(x, x ^ a) for x in range(SIZE) if table[x] ^ table[x ^ a] == b]
    assert len(pairs) == maximum
    print(f"Максимум при a != 0: {maximum}. Пример: a={a:X}, b={b:X}")
    print("Упорядоченные пары:", " ".join(f"({x:X},{y:X})" for x, y in pairs))
    print(f"Доля входов для этого дифференциала: {maximum}/{SIZE} = {maximum / SIZE:g}")

    words = lut_words(truths)
    print("\nLUT4 (бит x отвечает адресу x):")
    for i, (truth, word) in enumerate(zip(truths, words)):
        print(f"LUT{i}: {''.join(map(str, truth))}  (0x{word:04X})")
    print(" x   y3y2y1y0  S(x)  S^-1(y)")
    for x in range(SIZE):
        y = lut_value(words, x)
        assert y == table[x] and inverse[y] == x
        print(f" {x:X}   {y:04b}       {table[x]:X}     {inverse[y]:X}")
    print("Схема из 4 параллельных LUT4: 64 бита памяти, 1 уровень. Проверены 16/16 входов.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table", metavar="HEX16",
                        help="своя перестановка из 16 шестнадцатеричных цифр")
    args = parser.parse_args()
    try:
        table = PRESENT if args.table is None else tuple(int(c, 16) for c in args.table)
        inverse_table(table)
    except ValueError as error:
        parser.error(str(error))
    show("PRESENT" if args.table is None else "Заданная таблица", table)
    if args.table is None:
        show("Аффинная подстановка S'(x) = x XOR 1", AFFINE)


if __name__ == "__main__":
    main()

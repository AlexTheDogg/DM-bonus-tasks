"""ДЗ 4, C. Декодер восьми команд из таблицы задания."""

import argparse


COMMANDS = (
    (0x33, 0, 0x00, "R", "ADD",  "10000"),
    (0x33, 0, 0x20, "R", "SUB",  "10000"),
    (0x33, 7, 0x00, "R", "AND",  "10000"),
    (0x33, 6, 0x00, "R", "OR",   "10000"),
    (0x13, 0, None, "I", "ADDI", "10010"),
    (0x03, 2, None, "I", "LW",   "11010"),
    (0x23, 2, None, "S", "SW",   "00110"),
    (0x63, 0, None, "B", "BEQ",  "00001"),
)
SIGNALS = ("RegWrite", "MemRead", "MemWrite", "ALUSrc", "Branch")

LUT = ("11011101", "10001000", "00100000", "11100000")


def controls(opcode):
    address = (opcode >> 4) & 7
    return "".join(row[address] for row in LUT) + str(address >> 2)


def check_table():
    print("Команда  opcode   funct3  funct7    " + " ".join(SIGNALS))
    for opcode, f3, f7, _, name, expected in COMMANDS:
        result = controls(opcode)
        if result != expected:
            raise RuntimeError(f"Ошибка схемы для {name}: {result} вместо {expected}")
        mask = "-------" if f7 is None else f"{f7:07b}"
        print(f"{name:<8} {opcode:07b}  {f3:03b}     {mask}    " + " ".join(result))
    vectors = {controls(row[0]) for row in COMMANDS}
    print(f"Таблица проверена. Команд: {len(COMMANDS)}, разных векторов: {len(vectors)}.")


def signed(value, width):
    sign = 1 << (width - 1)
    return (value ^ sign) - sign


def decode(word):
    if not 0 <= word < 2**32:
        raise ValueError("Нужно беззнаковое 32-битное слово")
    op = word & 127
    rd = (word >> 7) & 31
    f3 = (word >> 12) & 7
    rs1 = (word >> 15) & 31
    rs2 = (word >> 20) & 31
    high = word >> 25

    for opcode, funct3, funct7, fmt, name, _ in COMMANDS:
        if (op, f3) == (opcode, funct3) and (funct7 is None or high == funct7):
            break
    else:
        raise ValueError(f"Для 0x{word:08X} в таблице задания нет команды")

    fields = {"opcode": f"{op:07b}", "funct3": f"{f3:03b}", "rs1": f"x{rs1}"}
    if fmt in ("R", "I"):
        fields["rd"] = f"x{rd}"
    if fmt in ("R", "S", "B"):
        fields["rs2"] = f"x{rs2}"
    if fmt == "R":
        fields["funct7"] = f"{high:07b}"
        operands = f"x{rd}, x{rs1}, x{rs2}"
    elif fmt == "I":
        imm = signed(word >> 20, 12)
        fields["imm"] = imm
        if name == "LW":
            operands = f"x{rd}, {imm}(x{rs1})"
        else:
            operands = f"x{rd}, x{rs1}, {imm}"
    elif fmt == "S":
        imm = signed((high << 5) | rd, 12)
        fields["imm"] = imm
        operands = f"x{rs2}, {imm}(x{rs1})"
    else:
        imm = ((high >> 6) << 12) | ((rd & 1) << 11) | ((high & 63) << 5) | (rd & 30)
        imm = signed(imm, 13)
        fields["imm"] = imm
        operands = f"x{rs1}, x{rs2}, {imm:+d}"
    return fmt, f"{name} {operands}", fields, controls(op)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("word", nargs="?", help="32-битное слово, например 0x00832283")
    args = parser.parse_args()
    if args.word is None:
        check_table()
        print()
    try:
        word = int(args.word, 0) if args.word is not None else 0x00832283
        fmt, instruction, fields, result = decode(word)
    except ValueError as error:
        parser.error(str(error))
    print(f"0x{word:08X} = {word:032b}")
    print(f"Формат {fmt}. Команда {instruction}")
    print(", ".join(f"{key}={value}" for key, value in fields.items()))
    print(", ".join(f"{key}={bit}" for key, bit in zip(SIGNALS, result)))


if __name__ == "__main__":
    main()

"""ДЗ 4, B. Поиск минимальных сборок и конфликтов в конечной книге."""

import argparse
import json
import operator
import re
from itertools import combinations, product
from pathlib import Path


BOOK = {
    "versions": {
        "smelter": ["1.0"], "belt": ["1.0", "2.0"],
        "inserter": ["1.0", "2.0"], "power": ["1.0", "2.0"],
        "station": ["1.0"],
    },
    "rules": [
        ["smelter=1.0", "belt>=1.0", "inserter>=1.0"],
        ["belt=1.0", "inserter=1.0", "power=2.0"],
        ["belt=2.0", "inserter=2.0", "power=1.0"],
        ["inserter=2.0", "!power=2.0"],
        ["station=1.0", "belt=2.0", "power=2.0"],
    ],
}

OPS = {"=": operator.eq, ">=": operator.ge, "<=": operator.le,
       ">": operator.gt, "<": operator.lt}
NAME = r"[A-Za-z][A-Za-z0-9_-]*"


def number(value):
    """Сравниваем версии по числовым частям, 1.10 > 1.9, 1.0 = 1."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", value):
        raise ValueError(f"Некорректная версия {value!r}")
    parts = [int(x) for x in value.split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def predicate(text, versions):
    """Переводим условие в имя и набор подходящих значений, включая отсутствие."""
    if not isinstance(text, str):
        raise ValueError("Условие должно быть строкой")
    match = re.fullmatch(rf"(!?)({NAME})(.*)", text)
    if not match or match[2] not in versions:
        raise ValueError(f"Неизвестный чертёж или неверная запись {text!r}")
    negated, name, suffix = match.groups()
    allowed = set(versions[name])
    for part in suffix.split(",") if suffix else ():
        token = re.fullmatch(r"(>=|<=|=|>|<)(.+)", part)
        if not token:
            raise ValueError(f"Неверное ограничение {part!r}")
        compare, bound = OPS[token[1]], number(token[2])
        allowed = {v for v in allowed if compare(number(v), bound)}
    if negated:
        allowed = (set(versions[name]) | {None}) - allowed
    return name, allowed


def parse(book, requirements):
    if not isinstance(book, dict) or set(book) != {"versions", "rules"}:
        raise ValueError("В книге нужны поля versions и rules")
    versions, rows = book["versions"], book["rules"]
    if not isinstance(versions, dict) or not isinstance(rows, list):
        raise ValueError("versions должен быть объектом, rules — списком")
    for name, values in versions.items():
        if not re.fullmatch(NAME, name) or not isinstance(values, list) or not values:
            raise ValueError(f"Проверьте имя и список версий {name!r}")
        if len(set(map(number, values))) != len(values):
            raise ValueError(f"Повтор версии у {name}")
    domains = {name: [None, *values] for name, values in versions.items()}
    for text in requirements:
        name, allowed = predicate(text, versions)
        domains[name] = [v for v in domains[name] if v in allowed]
    rules = []
    for i, row in enumerate(rows, 1):
        if not isinstance(row, list) or len(row) < 2:
            raise ValueError(f"В строке {i} нужны условие и следствие")
        condition, *effects = (predicate(s, versions) for s in row)
        rules.append((condition, effects))
    return domains, rules


def violations(assignment, rules):
    """Одна запись книги остаётся одной причиной, даже если у неё два следствия."""
    bad = set()
    for i, ((name, allowed), effects) in enumerate(rules, 1):
        if assignment[name] in allowed and any(
            assignment[key] not in values for key, values in effects
        ):
            bad.add(i)
    return frozenset(bad)


def conflicts(failures, rule_count):
    """Каждая допустимая по запросу сборка должна нарушать хотя бы одну строку ядра."""
    if not failures:
        return [()]
    cores = []
    for size in range(1, rule_count + 1):
        for candidate in combinations(range(1, rule_count + 1), size):
            chosen = set(candidate)
            if any(chosen.issuperset(core) for core in cores):
                continue
            if all(chosen & bad for bad in failures):
                cores.append(candidate)
    return cores


def resolve(book, requirements, limit=None):
    """Возвращает пару списков (кратчайшие сборки, минимальные конфликты)."""
    if limit is not None and limit < 0:
        raise ValueError("Лимит должен быть неотрицательным")
    domains, rules = parse(book, requirements)
    best = limit if limit is not None else len(domains)
    solutions, failures = [], set()
    for values in product(*domains.values()):
        count = sum(v is not None for v in values)
        if count > best:
            continue
        selected = dict(zip(domains, values))
        bad = violations(selected, rules)
        if bad:
            if not solutions:
                failures.add(bad)
            continue
        if count < best:
            best = count
            solutions.clear()
        solutions.append({key: v for key, v in selected.items() if v is not None})
    if solutions:
        return solutions, []
    return [], conflicts(failures, len(rules))


def show(book, requirements, limit=None):
    print("Запрос:", " ".join(requirements) or "(пустой)")
    if limit is not None:
        print("Лимит:", limit)
    solutions, cores = resolve(book, requirements, limit)
    if solutions:
        print(f"Минимум чертежей: {len(solutions[0])}. Сборок: {len(solutions)}")
        for choice in solutions:
            print("  " + (", ".join(f"{p}={v}" for p, v in choice.items()) or "∅"))
    elif cores == [()]:
        print("Сборки нет даже без правил книги. Конфликт строк: ∅")
    else:
        print("Сборки нет. Минимальные по включению конфликты:")
        for core in cores:
            print("  {" + ", ".join(f"R{i}" for i in core) + "}")
            for i in core:
                left, *right = book["rules"][i - 1]
                print(f"    R{i}: {left} -> {', '.join(right)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--book", type=Path, help="путь к книге в JSON")
    parser.add_argument("--require", nargs="+", metavar="SPEC", help="условия запроса")
    parser.add_argument("--limit", type=int, help="максимальное число чертежей")
    args = parser.parse_args()
    try:
        if args.book is None and args.require is None and args.limit is None:
            for extra in ([], ["station=1.0"], ["!inserter=1.0"]):
                show(BOOK, ["smelter=1.0", *extra])
                print()
        else:
            book = BOOK if args.book is None else json.loads(args.book.read_text("utf-8-sig"))
            show(book, args.require or [], args.limit)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()

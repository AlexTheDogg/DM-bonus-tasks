"""ДЗ 2, задача A. Проверка шести рукопожатий для всех пар записей."""

import argparse
import csv
from collections import Counter, deque
from pathlib import Path
from random import Random

GROUPS = 12
SIZE = 900
N = GROUPS * SIZE
M = 5 * N
SEED = 558995


def fill_arcs(arcs, target, start, stop, rng):
    """Доводит число дуг до target, выбирая оба конца из [start, stop)."""
    while len(arcs) < target:
        u = rng.randrange(start, stop)
        v = rng.randrange(start, stop)
        if u != v:
            arcs.add((u, v))


def model(step=2, reach=2, seed=SEED):
    """step — шаг по циклу группы, reach — число следующих групп."""
    arcs = set()
    for g in range(GROUPS):
        hub = g * SIZE
        first = hub + 1
        stop = hub + SIZE
        for u in range(first, stop):
            arcs.add((u, u + 1 if u + 1 < stop else first))
        for v in range(first, stop, step):
            arcs.add((hub, v))
        for offset in range(1, reach + 1):
            arcs.add((hub, ((g + offset) % GROUPS) * SIZE))

        fill_arcs(arcs, (g + 1) * (M // GROUPS), first, stop, Random(seed + g))
    return arcs


def random_graph(seed):
    arcs = set()
    fill_arcs(arcs, M, 0, N, Random(seed))
    return arcs


def largest_hubs(arcs):
    degrees = Counter(v for arc in arcs for v in arc)
    top = sorted(range(N), key=lambda v: (-degrees[v], v))[:GROUPS]
    return {v: degrees[v] for v in top}


def undirected(arcs, removed):
    graph = {v: set() for v in range(N) if v not in removed}
    for u, v in arcs:
        if u in graph and v in graph:
            graph[u].add(v)
            graph[v].add(u)
    return graph


def components(graph):
    """Метки и размеры компонент, в том числе изолированных вершин."""
    labels = {}
    sizes = []
    for root in graph:
        if root in labels:
            continue
        index = len(sizes)
        labels[root] = index
        queue = deque([root])
        size = 0
        while queue:
            u = queue.popleft()
            size += 1
            for v in graph[u]:
                if v not in labels:
                    labels[v] = index
                    queue.append(v)
        sizes.append(size)
    return labels, sizes


def distances(graph, labels, sizes):
    """Распределение конечных расстояний, диаметры и пара на максимуме."""
    balls = {u: 1 << u for u in graph}
    diameters = [0] * len(sizes)
    histogram = []
    witness = None
    while True:
        expanded = {}
        count = 0
        for u, neighbors in graph.items():
            mask = balls[u]
            for v in neighbors:
                mask |= balls[v]
            expanded[u] = mask
            added = mask ^ balls[u]
            if added:
                if count == 0:
                    witness = (u, (added & -added).bit_length() - 1)
                count += added.bit_count()
                diameters[labels[u]] = len(histogram) + 1
        if not count:
            break
        histogram.append(count // 2)  
        balls = expanded
    return histogram, diameters, witness


def shortest_path(graph, start, end):
    parent = {start: None}
    queue = deque([start])
    while queue:
        u = queue.popleft()
        if u == end:
            break
        for v in sorted(graph[u]):
            if v not in parent:
                parent[v] = u
                queue.append(v)
    path = []
    while end is not None:
        path.append(end)
        end = parent[end]
    return path[::-1]


def report(title, arcs, removed=()):
    graph = undirected(arcs, removed)
    labels, sizes = components(graph)
    hist, diameters, witness = distances(graph, labels, sizes)
    n = len(graph)
    total = n * (n - 1) // 2
    good = sum(hist[:6])
    internal = sum(u // SIZE == v // SIZE for u, v in arcs)
    largest = sizes.index(max(sizes))
    print(f"\n{title}")
    print(f"Записей {n}, дуг {len(arcs)}, внутри групп {internal} ({internal / len(arcs):.4%})")
    print(f"Компонент {len(sizes)}, крупнейшая {max(sizes)} ({max(sizes) / n:.4%})")
    print(f"Диаметр крупнейшей {diameters[largest]}, максимум по компонентам {max(diameters)}")
    if len(sizes) > 1:
        print("Размеры компонент и диаметры:", list(zip(sizes, diameters)))
    print("Число пар по расстояниям от 1:", hist)
    print(f"Не длиннее шести: {good} из {total} ({good / total:.4%})")
    print(f"Дальше шести: {sum(hist[6:])}, без пути: {total - sum(hist)}")
    if witness:
        print("Кратчайший путь для пары на максимуме:", *shortest_path(graph, *witness))
    print("Обещание выполнено" if good == total else "Обещание нарушено")


def remove_hubs(title, arcs):
    hubs = largest_hubs(arcs)
    print("Удаляемые вершины и их степени:", hubs)
    remaining = {(u, v) for u, v in arcs if u not in hubs and v not in hubs}
    report(title, remaining, hubs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SEED,
                        help=f"начальное число генератора (по умолчанию {SEED})")
    parser.add_argument("--edges", type=Path, help="сохранить дуги основной модели в CSV")
    args = parser.parse_args()
    base = model(seed=args.seed)
    if args.edges:
        try:
            with args.edges.open("x", encoding="utf-8", newline="") as file:
                table = csv.writer(file)
                table.writerow(["source", "target"])
                table.writerows(sorted(base))
        except FileExistsError:
            parser.error(f"Файл {args.edges} уже существует. Укажите другое имя.")
        except OSError as error:
            parser.error(str(error))

    print(f"seed = {args.seed}")
    report("Основная модель (d=2, r=2)", base)
    remove_hubs("Основная модель без 12 хабов", base)

    control = random_graph(args.seed + GROUPS)
    report("Случайный граф", control)
    remove_hubs("Случайный граф без 12 хабов", control)

    for step, reach in [(2, 1), (2, 3), (1, 2), (3, 2)]:
        report(f"Модель (d={step}, r={reach})", model(step, reach, args.seed))


if __name__ == "__main__":
    main()

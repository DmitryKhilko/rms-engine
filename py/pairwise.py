"""Выбор комбинаций each и pairwise.

Перенесено без изменений логики из экспериментального фреймворка комбинаторики автора (utils/pairwise.py).
Используется генератором сценариев gen_list.py для правила TD-PAIRWISE.
"""
from itertools import combinations


def select_pairwise(candidates, core=()):
    """
    Выбирает из допустимых комбинаций минимальный набор, в котором каждая пара
    значений любых двух параметров встречается хотя бы раз.

    candidates -- допустимые комбинации (после фильтра исключений);
                  каждая комбинация -- кортеж ИНДЕКСОВ значений по параметрам.
    core       -- номера параметров, для которых нужен полный перебор (критичное ядро).
    Возвращает отсортированный список позиций выбранных комбинаций в candidates.
    Детерминирован: при одинаковом входе результат всегда одинаков.
    """
    if not candidates:
        return []

    n = len(candidates[0])
    # параметры, у которых больше одного значения: остальные пар не создают
    dims = [d for d in range(n) if len({c[d] for c in candidates}) > 1]
    dim_pairs = list(combinations(dims, 2))

    def pairs_of(c):
        return {(a, c[a], b, c[b]) for a, b in dim_pairs}

    pairs = [pairs_of(c) for c in candidates]
    uncovered = set().union(*pairs) if pairs else set()

    chosen = []

    # 1. Ядро: по одной комбинации на каждое сочетание значений ядра.
    #    Из всех комбинаций с одним и тем же сочетанием берётся та, что закрывает больше
    #    всего ещё непокрытых пар (а не первая попавшаяся), поэтому набор получается меньше.
    if core:
        by_core = {}
        for pos, c in enumerate(candidates):
            by_core.setdefault(tuple(c[d] for d in core), []).append(pos)
        for positions in by_core.values():
            best = max(positions, key=lambda p: (len(pairs[p] & uncovered), -p))
            chosen.append(best)
            uncovered -= pairs[best]

    # 2. Жадно добираем комбинации, закрывающие больше всего непокрытых пар
    while uncovered:
        best = max(range(len(candidates)), key=lambda p: (len(pairs[p] & uncovered), -p))
        chosen.append(best)
        uncovered -= pairs[best]

    return sorted(set(chosen))


def select_each_choice(candidates):
    """
    Каждое значение каждого параметра встречается хотя бы в одной комбинации (1-wise).
    candidates -- допустимые комбинации (кортежи индексов значений).
    Возвращает отсортированный список позиций выбранных комбинаций.
    Детерминирован: при одинаковом входе результат всегда одинаков.
    """
    if not candidates:
        return []

    n = len(candidates[0])
    items = [{(d, c[d]) for d in range(n)} for c in candidates]
    need = set().union(*items)

    chosen = []
    while need:
        best = max(range(len(candidates)), key=lambda p: (len(items[p] & need), -p))
        chosen.append(best)
        need -= items[best]

    return sorted(chosen)

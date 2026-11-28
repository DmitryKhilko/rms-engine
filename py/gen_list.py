"""Типовые сценарии API детальной функциональности вида LIST по правилам тест-дизайна.

Правила и значения — методика, «Правила тест-дизайна» (разделы «Значения для генерации», «Ключевые слова схемы и коды
ошибок», правила TD-*, «Правила по видам SF»). Данные — из требований SF и фичи:

* параметры, их типы, границы, перечни, `x-scale`, `default` и `dependentRequired` — схема `<AR>.request.schema.json`;
* роли — строка SF в матрице прав фичи; название операции — таблица «Операции» в ar.md фичи;
* параметры сочетаний — раздел «Параметры сочетаний» FR-…-001;
* эталон ответа `400` со многими ошибками — `<AR>.request.invalid.json` (для правила TD-ORDER), если есть.

Результат — ac/<папка SF>.generated.feature. С ключом full — ещё ac/<папка SF>.full.generated.feature со всеми
сочетаниями (@full); в репозиторий его не коммитят.
"""

from __future__ import annotations

import itertools
from decimal import Decimal

from config import AC_DIR, GENERATED_SUFFIX, PAIRWISE_LIMIT
from gen_common import (Problem, Sf, bullet, feature_file, load_json, properties, quote, requirement, table,
                        write_if_changed)
from pairwise import select_each_choice, select_pairwise

DIRECTION = {"asc": "по возрастанию", "desc": "по убыванию"}


# --- Значения по схеме ---

def step(prop: dict) -> Decimal:
    scale = prop.get("x-scale")
    return Decimal(1).scaleb(-int(scale)) if scale is not None else Decimal(1)


def bounds(prop: dict) -> tuple[Decimal | None, Decimal | None]:
    """Наименьшее и наибольшее допустимое значение числа или целого."""
    lo = hi = None
    if "minimum" in prop:
        lo = Decimal(str(prop["minimum"]))
    if "exclusiveMinimum" in prop:
        lo = Decimal(str(prop["exclusiveMinimum"])) + step(prop)
    if "maximum" in prop:
        hi = Decimal(str(prop["maximum"]))
    if "exclusiveMaximum" in prop:
        hi = Decimal(str(prop["exclusiveMaximum"])) - step(prop)
    return lo, hi


def middle(lo: Decimal, hi: Decimal, prop: dict) -> Decimal:
    st = step(prop)
    return ((lo + hi) / 2 / st).to_integral_value() * st


def valid_values(prop: dict) -> list[tuple[object, str]]:
    """Допустимые классы значения: (значение, правило)."""
    if "enum" in prop:
        return [(v, "TD-EP-ENUM") for v in prop["enum"]]
    kind = prop.get("type")
    if kind == "boolean":
        return [(False, "TD-EP-TYPE"), (True, "TD-EP-TYPE")]
    if kind in ("number", "integer"):
        lo, hi = bounds(prop)
        rule = "TD-BVA-NUM"
        if lo is not None and hi is not None:
            vals = [lo, middle(lo, hi, prop), hi]
        else:
            vals = [v for v in (lo, hi) if v is not None] or [Decimal(1)]
        return [(v, rule) for v in dict.fromkeys(vals)]
    if kind == "string" and prop.get("format") == "date-time":
        return [("2026-01-01T00:00:00Z", "TD-EP-TYPE")]
    if kind == "string":
        top = prop.get("maxLength")
        if top:
            low = max(int(prop.get("minLength", 1)), 1)
            return [(f"строка({n})", "TD-BVA-STR") for n in dict.fromkeys([low, max(low, top // 2), top])]
        return [("а", "TD-EP-TYPE")]
    return []


def invalid_values(prop: dict) -> list[tuple[object, str, str]]:
    """Недопустимые значения: (значение, код ошибки, правило)."""
    out: list[tuple[object, str, str]] = []
    if "enum" in prop:
        enum = prop["enum"]
        bad = max(enum) + 1 if all(isinstance(v, int) for v in enum) else "INVALID"
        return [(bad, "INVALID_VALUE", "TD-EP-ENUM")]
    kind = prop.get("type")
    if kind == "boolean":
        return [("yes", "INVALID_TYPE", "TD-EP-TYPE")]
    if kind in ("number", "integer"):
        lo, hi = bounds(prop)
        st = step(prop)
        if lo is not None:
            out.append((lo - st, "OUT_OF_RANGE", "TD-BVA-NUM"))
        if hi is not None:
            out.append((hi + st, "OUT_OF_RANGE", "TD-BVA-NUM"))
        if kind == "number" and prop.get("x-scale") is not None and lo is not None and hi is not None:
            out.append((middle(lo, hi, prop) + st / 10 * 5, "INVALID_SCALE", "TD-BVA-NUM"))
        if kind == "integer":
            base = lo if lo is not None else Decimal(1)
            out.append((base + Decimal("0.5"), "INVALID_TYPE", "TD-BVA-NUM"))
        out.append(("abc", "INVALID_TYPE", "TD-EP-TYPE"))
        return out
    if kind == "string" and prop.get("format") == "date-time":
        return [("23.11.2026", "INVALID_FORMAT", "TD-EP-TYPE")]
    if kind == "string" and prop.get("maxLength"):
        return [(f"строка({prop['maxLength'] + 1})", "TOO_LONG", "TD-BVA-STR")]
    return out


def cell(value) -> str:
    """Значение в таблице «Примеры»: как значение шага (строки в кавычках)."""
    return quote(value)


# --- Сценарии ---

def outline(tags: str, title: str, steps: list[str], blocks: list[tuple[str, list[list[str]]]]) -> list[str]:
    lines = [f"  {tags}", f"  Структура сценария: {title}", *[f"    {s}" for s in steps]]
    for tag, rows in blocks:
        if len(rows) < 2:
            continue
        lines.append("")
        if tag:
            lines.append(f"    {tag}")
        lines += ["    Примеры:", *table(rows, "      ")]
    return lines


def scenario(tags: str, title: str, steps: list[str]) -> list[str]:
    return [f"  {tags}", f"  Сценарий: {title}", *[f"    {s}" for s in steps]]


def combinations_section(sf: Sf) -> tuple[list[str], list[str]]:
    text = requirement(sf.text("fr.md"), sf.req("FR", 1))
    try:
        params = [p.strip() for p in bullet(text, "Параметры").split(",") if p.strip()]
    except Problem:
        return [], []
    try:
        core = [p.strip() for p in bullet(text, "Ядро").split(",") if p.strip() and p.strip() != "—"]
    except Problem:
        core = []
    return params, core


def generate(sf: Sf, check: bool, log, full: bool = False) -> bool:
    op, _ = sf.operation()
    ar = sf.ar_id
    fr1, fr4 = sf.req("FR", 1), sf.req("FR", 4)
    schema_path = sf.request_schema()
    props = properties(schema_path)
    depends: dict[str, list[str]] = load_json(schema_path).get("dependentRequired", {})
    allowed, denied = sf.roles()
    if not allowed:
        raise Problem(f"в матрице прав нет роли с «Да» для {sf.sf_id}")
    viewer = allowed[0]
    fixture = sf.fixture()
    given = [f'Дано в справочнике записи из файла "{fixture}"'] if fixture else ["Дано в справочнике 25 записей"]
    user = f'И аутентифицированный пользователь с ролью "{viewer}"'
    invalid_file = f"{ar}.request.invalid.json"
    has_invalid = (sf.folder / "api" / invalid_file).is_file()
    scenarios: list[list[str]] = []

    # TD-ACCESS
    scenarios.append(outline(f"@api @TD-ACCESS @{fr1}", "Роль с правом просмотра получает список",
                             [*given, 'И аутентифицированный пользователь с ролью "<роль>"',
                              f'Когда он вызывает операцию "{op}"', "Тогда код ответа равен 200"],
                             [("", [["роль"], *[[r] for r in allowed]])]))
    if denied:
        scenarios.append(outline(f"@api @TD-ACCESS @{fr4}", "Роль без права просмотра получает отказ",
                                 ['Дано аутентифицированный пользователь с ролью "<роль>"',
                                  f'Когда он вызывает операцию "{op}"', "Тогда код ответа равен 403",
                                  'И тело ответа равно содержимому файла "error.403.json"'],
                                 [("", [["роль"], *[[r] for r in denied]])]))
    scenarios.append(scenario(f"@api @TD-ACCESS @{fr4}", "Пользователь без ролей подсистемы получает отказ",
                              ["Дано аутентифицированный пользователь без ролей подсистемы",
                               f'Когда он вызывает операцию "{op}"', "Тогда код ответа равен 403",
                               'И тело ответа равно содержимому файла "error.403.json"']))

    # TD-ORDER
    bad_call = (f'Когда он вызывает операцию "{op}" с параметрами из файла "{invalid_file}"' if has_invalid else
                f'Когда он вызывает операцию "{op}" с параметром "unknown_parameter" = 1')
    scenarios.append(scenario(f"@api @TD-ORDER @{fr4}", "Аутентификация проверяется раньше параметров",
                              ["Дано пользователь без аутентификации", bad_call, "Тогда код ответа равен 401",
                               'И тело ответа равно содержимому файла "error.401.json"']))
    scenarios.append(scenario(f"@api @TD-ORDER @{fr4}", "Право просмотра проверяется раньше параметров",
                              ["Дано аутентифицированный пользователь без ролей подсистемы", bad_call,
                               "Тогда код ответа равен 403", 'И тело ответа равно содержимому файла "error.403.json"']))

    # Допустимые и недопустимые значения одного параметра
    single = {n: p for n, p in props.items() if n not in depends}
    dependent = {n: p for n, p in props.items() if n in depends}

    def by_rule(rows: list[tuple], width: int) -> list[tuple[str, list[list[str]]]]:
        groups: dict[str, list[list[str]]] = {}
        for row in rows:
            groups.setdefault(row[-1], []).append(list(row[:width]))
        return [(f"@{rule}", rows) for rule, rows in groups.items()]

    valid_rows = [(n, cell(v), rule) for n, p in single.items() for v, rule in valid_values(p)]
    if valid_rows:
        blocks = [(tag, [["параметр", "значение"], *rows]) for tag, rows in by_rule(valid_rows, 2)]
        scenarios.append(outline(f"@api @{fr1}", "Допустимое значение параметра",
                                 [*given, user, f'Когда он вызывает операцию "{op}" с параметром "<параметр>" = <значение>',
                                  "Тогда код ответа равен 200", "И каждая запись в ответе удовлетворяет параметрам запроса"],
                                 blocks))
    invalid_rows = [(n, cell(v), code, rule) for n, p in single.items() for v, code, rule in invalid_values(p)]
    invalid_rows.append(("unknown_parameter", "1", "UNKNOWN_PARAMETER", "TD-EP-EXTRA"))
    for name in dependent:
        first_valid = valid_values(dependent[name])
        if first_valid:
            invalid_rows.append((name, cell(first_valid[0][0]), "INVALID_COMBINATION", "TD-EP-EXTRA"))
    blocks = [(tag, [["параметр", "значение", "код"], *rows]) for tag, rows in by_rule(invalid_rows, 3)]
    scenarios.append(outline(f"@api @{fr4}", "Недопустимое значение параметра",
                             [user.replace("И ", "Дано ", 1),
                              f'Когда он вызывает операцию "{op}" с параметром "<параметр>" = <значение>',
                              "Тогда код ответа равен 400",
                              'И тело ответа содержит только ошибку с полем "<параметр>" и кодом "<код>"'], blocks))

    # Параметры, которые передаются только вместе с другими (dependentRequired)
    for name, prop in dependent.items():
        fixed = []
        for dep in depends[name]:
            dv = valid_values(props.get(dep, {}))
            if not dv:
                log(f"  {sf.sf_id}: параметр {dep} (нужен для {name}) не найден в схеме")
                break
            fixed.append([dep, cell(dv[0][0])])
        else:
            rows_ok = [[cell(v)] for v, _ in valid_values(prop)]
            if len(rows_ok):
                scenarios.append(outline(f"@api @TD-EP-ENUM @{fr1}", f"Допустимое значение {name}",
                                         [*given, user, f'Когда он вызывает операцию "{op}" с параметрами:',
                                          *table([*fixed, [name, "<значение>"]], "  "),
                                          "Тогда код ответа равен 200"],
                                         [("", [["значение"], *rows_ok])]))
            bad = invalid_values(prop)
            if bad:
                scenarios.append(scenario(f"@api @{bad[0][2]} @{fr4}", f"Недопустимое значение {name}",
                                          [user.replace("И ", "Дано ", 1),
                                           f'Когда он вызывает операцию "{op}" с параметрами:',
                                           *table([*fixed, [name, cell(bad[0][0])]], "  "),
                                           "Тогда код ответа равен 400",
                                           f'И тело ответа содержит только ошибку с полем "{name}" и кодом "{bad[0][1]}"']))

    # Значения по умолчанию, которые возвращаются в ответе
    sample = sf.folder / "api" / f"{ar}.response.200.json"
    echoed = load_json(sample) if sample.is_file() else {}
    for name, prop in props.items():
        if "default" in prop and name in echoed:
            scenarios.append(scenario(f"@api @TD-EP-TYPE @{fr1}", f"Значение {name} по умолчанию",
                                      [*given, user, f'Когда он вызывает операцию "{op}"', "Тогда код ответа равен 200",
                                       f'И в теле ответа "{name}" равно {quote(prop["default"])}']))

    # TD-PAIRWISE
    params, core = combinations_section(sf)
    if not params:
        params = [n for n in props if n not in depends]     # без раздела перебираются все параметры схемы
    full_rows: list[list[str]] = []
    if params:
        missing = [p for p in params if p not in props]
        if missing:
            raise Problem(f"параметров сочетаний нет в схеме запроса: {', '.join(missing)}")
        values = [[v for v, _ in valid_values(props[p])] for p in params]
        candidates = [c for c in itertools.product(*[range(len(v)) for v in values])]
        each = select_each_choice(candidates)
        core_idx = [params.index(c) for c in core if c in params]
        pairs = [p for p in select_pairwise(candidates, core=core_idx) if p not in each]
        sort_by = "sort_by" in params
        header = [*params, *(["порядок"] if sort_by else [])]

        def row(c):
            vals = [values[i][k] for i, k in enumerate(c)]
            out = [cell(v) for v in vals]
            if sort_by:
                order = vals[params.index("sort_order")] if "sort_order" in params else "asc"
                out.append(DIRECTION.get(str(order), "по возрастанию"))
            return out

        steps = [*given, user, f'Когда он вызывает операцию "{op}" с параметрами:',
                 *table([[p, f"<{p}>"] for p in params], "  "), "Тогда код ответа равен 200",
                 "И каждая запись в ответе удовлетворяет параметрам запроса"]
        if sort_by:
            steps.append('И в теле ответа записи "items" упорядочены по <sort_by> <порядок>')
        blocks = [("@each", [header, *[row(candidates[i]) for i in each]]),
                  ("@pairwise", [header, *[row(candidates[i]) for i in pairs]])]
        if len(each) + len(pairs) > PAIRWISE_LIMIT:
            log(f"  {sf.sf_id}: TD-PAIRWISE — {len(each) + len(pairs)} строк @each и @pairwise больше предела "
                f"{PAIRWISE_LIMIT}: сократите параметры или ядро")
        sc = outline(f"@api @TD-PAIRWISE @{fr1}", "Сочетания параметров", steps, blocks)
        sc.insert(0, f"  # Сочетаний всего: {len(candidates)}; @each — {len(each)}, @pairwise — {len(pairs)}; "
                     f"остальные (@full) строятся ключом --full")
        scenarios.append(sc)
        if full:
            rest = [i for i in range(len(candidates)) if i not in each and i not in pairs]
            full_rows = [header, *[row(candidates[i]) for i in rest]]
            full_sc = outline(f"@api @TD-PAIRWISE @{fr1}", "Сочетания параметров (все)", steps, [("@full", full_rows)])
            write_if_changed(sf.folder / AC_DIR / f"{sf.folder.name}.full{GENERATED_SUFFIX}",
                             feature_file(f"@{sf.sf_id} @{ar}", f"Все сочетания параметров {sf.sf_id}", [full_sc]),
                             False)

    text = feature_file(f"@{sf.sf_id} @{ar}", f"Типовые сценарии {sf.sf_id} (вид LIST)", scenarios)
    return write_if_changed(sf.folder / AC_DIR / f"{sf.folder.name}{GENERATED_SUFFIX}", text, check)

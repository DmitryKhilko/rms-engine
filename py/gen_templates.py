"""Разворачивание шаблонов сценариев глобальных функциональностей (SF-G) для детальной функциональности.

Шаблоны лежат в global/sf-g-<код>/ac/*.template.feature. Для SF берутся шаблоны тех SF-G, которые перечислены в её
пункте «Использует». Плейсхолдеры {…} заменяются значениями из требований SF (таблица плейсхолдеров и их источников —
методика, «Правила тест-дизайна», раздел «Шаблоны глобальных функциональностей»). Все сценарии пишутся в один файл
ac/<папка SF>.global.generated.feature: предыстория шаблона переносится в начало каждого его сценария, теги
функционала шаблона — в теги сценария. Сценарий с плейсхолдером без значения не строится.
"""

from __future__ import annotations

import re
from pathlib import Path

from config import AC_DIR, DOCS_DIR, GLOBAL_DIR, GLOBAL_GENERATED_SUFFIX, TEMPLATE_SUFFIX
from gen_common import (CODE_RE, QUOTE_RE, Problem, Sf, bullet, column, feature_file, find_table, plain, properties,
                        requirement, write_if_changed)

PLACEHOLDER_RE = re.compile(r"\{([^{}\"\n]+)\}")


class Values:
    """Значения плейсхолдеров для SF; значение считается при первом обращении, ошибка запоминается."""

    def __init__(self, sf: Sf):
        self.sf = sf
        self.cache: dict[str, str | Problem] = {}

    def get(self, name: str) -> str:
        if name not in self.cache:
            try:
                self.cache[name] = self.compute(name)
            except Problem as exc:
                self.cache[name] = exc
        value = self.cache[name]
        if isinstance(value, Problem):
            raise value
        return value

    # --- источники ---

    def screen(self) -> str:
        return requirement(self.sf.text("fr.md"), self.sf.req("FR", 5))

    def capabilities(self) -> tuple[list[str], list[list[str]]]:
        return find_table(self.sf.text("dr.md"), "Поле", "Поиск", "Фильтр", "Вид условия", "Сортировка")

    def fields_where(self, col: str, value: str) -> list[str]:
        header, rows = self.capabilities()
        fields = column(header, rows, "Поле")
        marks = column(header, rows, col)
        return [plain(f) for f, m in zip(fields, marks) if plain(m).lower() == value.lower()]

    def compute(self, name: str) -> str:
        sf = self.sf
        if name == "операция":
            return sf.operation()[0]
        if name == "роль просмотра":
            allowed, _ = sf.roles()
            if not allowed:
                raise Problem(f"в матрице прав нет роли с «Да» для {sf.sf_id}")
            return allowed[0]
        labels = {"экран": ("Название", QUOTE_RE), "описание в каталоге": ("Описание в каталоге", QUOTE_RE),
                  "p": ("Приставка `data-testid`", CODE_RE), "адрес": ("Адрес экрана", CODE_RE),
                  "пункт каталога": ("Пункт каталога", CODE_RE)}
        if name in labels:
            label, pattern = labels[name]
            m = pattern.search(bullet(self.screen(), label))
            if not m:
                raise Problem(f"в пункте «{label}» FR экрана нет значения")
            return m.group(1)
        if name == "объект":
            m = QUOTE_RE.search(bullet(self.screen(), "Объект в тексте «Нет доступа»"))
            if not m:
                raise Problem("в пункте «Объект в тексте «Нет доступа»» нет значения в «кавычках»")
            return m.group(1)
        if name == "столбец":
            header, rows = find_table(self.screen(), "Заголовок", "data-field", "Формат")
            fields = [plain(f) for f in column(header, rows, "data-field") if plain(f) not in ("", "—")]
            if not fields:
                raise Problem("в таблице столбцов нет data-field")
            return fields[0]
        if name == "поле поиска":
            return self.first(self.fields_where("Поиск", "Да"), "поле с «Да» в столбце «Поиск»")
        if name in ("поле сортировки", "поле сортировки 2"):
            fields = self.fields_where("Сортировка", "Да")
            index = 0 if name == "поле сортировки" else 1
            if len(fields) <= index:
                raise Problem(f"меньше {index + 1} полей с «Да» в столбце «Сортировка»")
            return fields[index]
        if ":" in name:
            prefix, kind = (p.strip() for p in name.split(":", 1))
            field_name = self.first(self.fields_where("Вид условия", kind), f"поле с видом условия «{kind}»")
            if prefix == "поле":
                return field_name
            if prefix == "значение поля":
                prop = properties(sf.request_schema()).get(field_name, {})
                if not prop.get("enum"):
                    raise Problem(f"у параметра {field_name} в схеме запроса нет enum")
                return str(prop["enum"][0])
            if prefix == "testid поля":
                text = requirement(sf.text("fr.md"), sf.req("FR", 6))
                header, rows = find_table(text, "Подпись", "data-testid", "data-field")
                for testid, fname in zip(column(header, rows, "data-testid"), column(header, rows, "data-field")):
                    if plain(fname) == field_name:
                        return plain(testid)
                raise Problem(f"в таблице «Поля фильтра» нет строки с data-field {field_name}")
        raise Problem(f"неизвестный плейсхолдер {{{name}}}")

    @staticmethod
    def first(items: list[str], what: str) -> str:
        if not items:
            raise Problem(f"в таблице «Поиск, фильтры и сортировка» DR нет: {what}")
        return items[0]


def parse_template(text: str) -> tuple[str, list[str], list[list[str]]]:
    """(теги функционала, шаги предыстории, сценарии с тегами) из файла шаблона."""
    lines = [l for l in text.splitlines() if not l.lstrip().startswith("#") or l.lstrip().startswith("# language")]
    tags, background, scenarios, current, pending_tags, mode = "", [], [], None, [], None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("# language") or not stripped and mode is None:
            continue
        if stripped.startswith("@") and mode is None and not tags:
            tags = stripped
            continue
        if stripped.startswith("Функционал:"):
            continue
        if stripped.startswith("Предыстория:"):
            mode = "background"
            continue
        if stripped.startswith("@"):
            pending_tags = [stripped]
            mode = "tags"
            continue
        if stripped.startswith(("Сценарий:", "Структура сценария:")):
            current = pending_tags + [line]
            pending_tags = []
            scenarios.append(current)
            mode = "scenario"
            continue
        if mode == "background" and stripped:
            background.append(stripped)
        elif mode == "scenario":
            current.append(line)
    return tags, background, scenarios


def expand(sf: Sf, check: bool, log) -> bool:
    """Разворачивает шаблоны SF-G для SF; возвращает True, если файл устарел."""
    values = Values(sf)
    out: list[list[str]] = []
    for g_id in sf.uses:
        if not g_id.startswith("SF-G-"):
            continue
        ac = DOCS_DIR / GLOBAL_DIR / g_id.lower() / AC_DIR
        for template in sorted(ac.glob(f"*{TEMPLATE_SUFFIX}")):
            tags, background, scenarios = parse_template(template.read_text(encoding="utf-8"))
            for scenario in scenarios:
                tag_lines = [l for l in scenario if l.strip().startswith("@")]
                rest = [l for l in scenario if not l.strip().startswith("@")]
                while rest and not rest[-1].strip():
                    rest.pop()
                head, steps = rest[0], rest[1:]
                keyword, _, title = head.partition(":")
                head = f"{keyword}: {template.name.removesuffix(TEMPLATE_SUFFIX)}. {title.strip()}"
                lines = [f"  {tags} {' '.join(t.strip() for t in tag_lines)}".rstrip(), head]
                lines += [f"    {s}" for s in background] + steps
                try:
                    text = "\n".join(lines)
                    text = PLACEHOLDER_RE.sub(lambda m: values.get(m.group(1)), text)
                except Problem as exc:
                    log(f"  {sf.sf_id}: {template.name}: «{head.strip()}» не построен — {exc}")
                    continue
                out.append(text.split("\n"))
    target = sf.folder / AC_DIR / f"{sf.folder.name}{GLOBAL_GENERATED_SUFFIX}"
    if not out:
        return False
    text = feature_file(f"@{sf.sf_id}", f"Глобальные функциональности на {sf.sf_id}", out)
    return write_if_changed(target, text, check)

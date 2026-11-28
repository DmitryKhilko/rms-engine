"""Общая часть генераторов: чтение требований (Markdown, JSON-схемы, матрица прав) и запись сценариев.

Генераторы читают данные только из мест, перечисленных в анкете вида (методика, catalog/methodology/kinds/), и
только в постоянной форме: таблицы с постоянными столбцами, пункты с постоянными метками. Если место не найдено или
записано иначе, генератор сообщает об этом (Problem) и не строит то, что от него зависит.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from common import load, save
from config import FRONT_MATTER_RE, GENERATED_HEADER

QUOTE_RE = re.compile(r"«([^»]+)»")
CODE_RE = re.compile(r"`([^`]+)`")
LINK_ID_RE = re.compile(r"\[((?:SF|F)-[A-Z0-9]+(?:-[A-Z0-9]+)*)\]")
SF_HEADING_RE = re.compile(r"^## (SF-[A-Z0-9]+-[A-Z0-9]+)\. (.+?) \{", re.MULTILINE)
F_HEADING_RE = re.compile(r"^## (F-[A-Z0-9]+)\. (.+?) \{", re.MULTILINE)
AR_HEADING_RE = re.compile(r"^## (AR-[A-Z0-9]+-[A-Z]+-\d+)\. ", re.MULTILINE)


class Problem(Exception):
    """Данные требований не найдены или записаны не в постоянной форме."""


# --- Markdown ---

def read(path: Path) -> str:
    """Текст файла с концами строк LF (исходные концы строк сохраняет write_if_changed)."""
    return load(path)[0]


def body(text: str) -> str:
    """Текст без метаданных (Front Matter)."""
    return FRONT_MATTER_RE.sub("", text, count=1)


def plain(cell: str) -> str:
    """Ячейка без обрамляющих `…` и **…**."""
    return cell.strip().strip("*").strip("`").strip()


def tables(text: str):
    """Все таблицы Markdown: (заголовок, строки); ячейки без обрамляющих пробелов."""
    block: list[list[str]] = []
    for line in text.splitlines() + [""]:
        if line.startswith("|"):
            block.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif block:
            if len(block) > 2:
                yield block[0], block[2:]
            block = []


def find_table(text: str, *columns: str) -> tuple[list[str], list[list[str]]]:
    """Таблица, в заголовке которой есть все столбцы `columns` (без учёта регистра и `…`)."""
    want = [c.lower() for c in columns]
    for header, rows in tables(text):
        names = [plain(h).lower() for h in header]
        if all(w in names for w in want):
            return [plain(h) for h in header], rows
    raise Problem(f"нет таблицы со столбцами: {', '.join(columns)}")


def column(header: list[str], rows: list[list[str]], name: str) -> list[str]:
    idx = [h.lower() for h in header].index(name.lower())
    return [r[idx] if idx < len(r) else "" for r in rows]


def bullet(text: str, label: str) -> str:
    """Значение пункта `- **<label>**: …` (с продолжением на следующих строках); Problem, если пункта нет."""
    m = re.search(rf"^\s*- \*\*{re.escape(label)}\*\*:[ \t]*(?P<v>[^\n]*(?:\n(?![ \t]*(?:[-|#<]|\d+\.|$))[^\n]*)*)",
                  text, re.MULTILINE)
    if not m:
        raise Problem(f"нет пункта «{label}»")
    return " ".join(part.strip() for part in m.group("v").splitlines())


def section(text: str, anchor: str) -> str:
    """Текст раздела Markdown с якорем `{#anchor …}` до следующего заголовка того же или более высокого уровня."""
    m = re.search(rf"^(?P<h>#+) [^\n]*\{{#{re.escape(anchor)}[ }}][^\n]*$", text, re.MULTILINE)
    if not m:
        raise Problem(f"нет раздела #{anchor}")
    level = len(m.group("h"))
    out, fence = [], None
    for line in text[m.end():].split("\n"):
        marker = re.match(r"^(```|~~~)", line)
        if marker:
            fence = None if fence == marker.group(1) else fence or marker.group(1)
        elif fence is None and re.match(rf"^#{{1,{level}}} ", line):
            break
        out.append(line)
    return "\n".join(out)


def requirement(text: str, req_id: str) -> str:
    """Текст требования `## <ID>. …` до следующего заголовка второго уровня."""
    m = re.search(rf"^## {re.escape(req_id)}\. [^\n]*$", text, re.MULTILINE)
    if not m:
        raise Problem(f"нет требования {req_id}")
    rest = text[m.end():]
    end = re.search(r"^## ", rest, re.MULTILINE)
    return rest[: end.start()] if end else rest


TOKEN_RE = re.compile(r"(?:\[[^\]\n]*\]\[[^\]\n]*\]|\[[^\]\n]*\]\([^)\n]*\)|`[^`\n]*`|[^\s\[`]+|[\[`])+")
ITEM_RE = re.compile(r"^(?P<lead>[ \t]*)(?P<mark>- |\d+\. )?")


def wrap(text: str, width: int = 120) -> str:
    """Переносит строки абзацев и пунктов по словам до `width` символов, не разрывая ссылки и `код`.

    Таблицы, заголовки, блоки кода и комментарии HTML не меняются. Продолжение пункта верхнего уровня пишется с начала
    строки, вложенного — под текстом пункта (как в документах проекта)."""
    out: list[str] = []
    item: list[str] = []
    lead = first = ""
    fence = None

    def flush():
        nonlocal item
        if not item:
            return
        words = TOKEN_RE.findall(" ".join(part.strip() for part in item))
        line, cont = first, (" " * len(first) if first.strip() and first.startswith(" ") else "")
        current = line
        started = False
        for word in words:
            candidate = f"{current}{' ' if started else ''}{word}"
            if started and len(candidate) > width:
                out.append(current)
                current = cont + word
            else:
                current = candidate
            started = True
        out.append(current)
        item = []

    for raw in text.split("\n"):
        stripped = raw.strip()
        marker = re.match(r"^\s*(```|~~~)", raw)
        if fence or marker or not stripped or stripped.startswith(("|", "#", "<!--")):
            flush()
            if marker:
                fence = None if fence == marker.group(1) else fence or marker.group(1)
            out.append(raw)
            continue
        m = ITEM_RE.match(raw)
        if m.group("mark") or not item:
            flush()
            first = m.group("lead") + (m.group("mark") or "")
            item = [raw[len(first):]]
        else:
            item.append(raw)
    flush()
    return "\n".join(out)


# --- JSON-схемы ---

def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def resolve(node: dict, base: Path) -> dict:
    """Разворачивает $ref (файл + JSON Pointer) и сливает соседние ключи (description и т. п.)."""
    if "$ref" not in node:
        return node
    file_part, _, pointer = node["$ref"].partition("#")
    target_path = (base.parent / file_part).resolve() if file_part else base
    target = load_json(target_path)
    for part in [p for p in pointer.split("/") if p]:
        target = target[part]
    merged = dict(resolve(target, target_path))
    merged.update({k: v for k, v in node.items() if k != "$ref"})
    return merged


def properties(schema_path: Path) -> dict[str, dict]:
    """Свойства схемы запроса с развёрнутыми $ref, в порядке схемы."""
    schema = load_json(schema_path)
    return {name: resolve(prop, schema_path) for name, prop in schema.get("properties", {}).items()}


# --- Фича и детальная функциональность ---

@dataclass
class Sf:
    """Детальная функциональность и то, что о ней известно из требований фичи."""
    folder: Path                      # папка SF (sf-list)
    feature: Path                     # папка фичи
    sf_id: str                        # SF-PT-LIST
    kind: str                         # LIST
    uses: list[str] = field(default_factory=list)    # ID из пункта «Использует» (SF-G-PAG, …)

    @property
    def code(self) -> str:            # PT
        return self.sf_id.split("-")[1]

    @property
    def kind_code(self) -> str:       # LIST
        return self.sf_id.split("-", 2)[2]

    def req(self, req_type: str, number: int) -> str:     # FR-PT-LIST-004
        return f"{req_type}-{self.code}-{self.kind_code}-{number:03d}"

    def text(self, name: str) -> str:
        path = self.folder / name
        if not path.is_file():
            raise Problem(f"нет файла {path}")
        return body(read(path))

    def feature_text(self, name: str) -> str:
        return body(read(self.feature / name))

    @property
    def f_id(self) -> str:
        m = F_HEADING_RE.search(self.feature_text("index.md"))
        if not m:
            raise Problem(f"нет заголовка F в {self.feature / 'index.md'}")
        return m.group(1)

    @property
    def ar_id(self) -> str:
        m = AR_HEADING_RE.search(self.text("fr.md"))
        if not m:
            raise Problem(f"нет требования AR в {self.folder / 'fr.md'}")
        return m.group(1)

    def operation(self) -> tuple[str, str]:
        """(название, «метод путь») операции — строка таблицы «Операции» в ar.md фичи со ссылкой на AR этой SF."""
        header, rows = find_table(self.feature_text("ar.md"), "Операция", "Метод и путь")
        for row in rows:
            if f"[{self.ar_id}]" in "|".join(row):
                return plain(row[0]), plain(row[1])
        raise Problem(f"нет строки {self.ar_id} в таблице «Операции» ar.md фичи")

    def roles(self, sf_id: str | None = None) -> tuple[list[str], list[str]]:
        """(роли с «Да», роли с «Нет») в строке матрицы прав фичи, где есть ссылка на SF."""
        sf_id = sf_id or self.sf_id
        header, rows = find_table(self.feature_text("index.md"), "Операция")
        names = [plain(h) for h in header[1:]]
        for row in rows:
            if f"[{sf_id}]" in row[0]:
                values = [c.strip().lower() for c in row[1:]]
                return ([n for n, v in zip(names, values) if v == "да"],
                        [n for n, v in zip(names, values) if v == "нет"])
        raise Problem(f"нет строки {sf_id} в матрице прав index.md фичи")

    def request_schema(self) -> Path:
        path = self.folder / "api" / f"{self.ar_id}.request.schema.json"
        if not path.is_file():
            raise Problem(f"нет схемы {path}")
        return path

    def fixture(self) -> str | None:
        found = sorted((self.feature / "api").glob("*.fixture.json"))
        return found[0].name if found else None


def load_sf(folder: Path) -> Sf | None:
    """SF по папке: ID и вид из карточки index.md; None, если это не SF."""
    index = folder / "index.md"
    if not index.is_file():
        return None
    text = body(read(index))
    m = SF_HEADING_RE.search(text)
    if not m:
        return None
    card = text[m.end():]
    try:
        kind = plain(bullet(card, "Вид").split("(")[0])
    except Problem:
        kind = ""
    try:
        uses = LINK_ID_RE.findall(bullet(card, "Использует"))
    except Problem:
        uses = []
    return Sf(folder, folder.parent, m.group(1), kind, uses)


# --- Gherkin ---

def number(value) -> str:
    """Число для шага: без экспоненты и лишних нулей."""
    d = Decimal(str(value))
    text = format(d.normalize(), "f")
    return text


def quote(value) -> str:
    """Значение шага: строки в кавычках, числа и логические — без кавычек; особые значения — как есть."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float, Decimal)):
        return number(value)
    text = str(value)
    if text.startswith("строка(") and text.endswith(")"):
        return text
    return f'"{text}"'


def table(rows: list[list[str]], indent: str = "      ") -> list[str]:
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    return [indent + "| " + " | ".join(c.ljust(w) for c, w in zip(r, widths)) + " |" for r in rows]


def feature_file(tags: str, title: str, scenarios: list[list[str]], background: list[str] | None = None) -> str:
    lines = [GENERATED_HEADER, "# language: ru", tags, f"Функционал: {title}", ""]
    if background:
        lines += ["  Предыстория:", *[f"    {s}" for s in background], ""]
    for sc in scenarios:
        lines += sc + [""]
    return "\n".join(lines).rstrip("\n") + "\n"


def write_if_changed(path: Path, text: str, check: bool) -> bool:
    """Записывает файл, если содержимое изменилось; возвращает True, если файл устарел (или был бы изменён).

    Концы строк существующего файла (LF или CRLF) сохраняются; новый файл получает концы строк соседних файлов папки
    SF (CRLF, если они в CRLF), иначе LF."""
    if path.is_file():
        old, eol = load(path)
    else:
        old = None
        siblings = [p for p in path.parent.parent.glob("*.md")] + [p for p in path.parent.glob("*.feature")]
        eol = "\r\n" if any(b"\r\n" in p.read_bytes() for p in siblings) else "\n"
    if old == text:
        return False
    if not check:
        path.parent.mkdir(parents=True, exist_ok=True)
        save(path, text, eol)
    return True

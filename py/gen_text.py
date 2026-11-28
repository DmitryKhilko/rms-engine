"""Типовой текст требований детальной функциональности по шаблонам вида.

Шаблоны — в описании вида (методика, catalog/methodology/kinds/<вид>.md, раздел «Типовой текст»): каждый — первый
блок ```markdown в разделе с якорем `<вид>-typical-<тип>-<номер>` (например, `list-typical-fr-001`). В fr.md SF движок
заменяет текст между маркерами `<!-- BEGIN GENERATED LIST FR-001 … -->` и `<!-- END GENERATED LIST FR-001 -->`;
всё вне маркеров пишет аналитик. Блок без маркеров не вставляется (сообщение). Определения ссылок, которые нужны
сгенерированному тексту и которых нет в файле, добавляются в конец файла.
"""

from __future__ import annotations

import re
from pathlib import Path

from config import DOCS_DIR, GLOBAL_DIR, KIND_DOCS, TEXT_BEGIN, TEXT_BLOCK_RE, TEXT_END
from gen_common import Problem, Sf, read, section, wrap, write_if_changed

PLACEHOLDER_RE = re.compile(r"\{([^{}#\"\n]+)\}")
REF_USE_RE = re.compile(r"\[([^\]\n]+)\]\[\]|\]\[([^\]\n]+)\]")
REF_DEF_RE = re.compile(r"^\[([^\]]+)\]: <", re.MULTILINE)
LIST_GLOBALS = ["SF-G-PAG", "SF-G-SEARCH", "SF-G-FILTER", "SF-G-SORT"]


def templates(kind: str) -> dict[str, str]:
    """Шаблоны вида: ключ блока («LIST FR-001») → текст."""
    doc = KIND_DOCS / f"{kind.lower()}.md"
    if not doc.is_file():
        raise Problem(f"нет описания вида {doc}")
    text = read(doc)
    out = {}
    for m in re.finditer(rf"\{{#{kind.lower()}-typical-([a-z]+)-(\d+)[ }}]", text):
        anchor = f"{kind.lower()}-typical-{m.group(1)}-{m.group(2)}"
        block = re.search(r"^```markdown\n(.*?)^```$", section(text, anchor), re.MULTILINE | re.DOTALL)
        if block:
            out[f"{kind} {m.group(1).upper()}-{m.group(2)}"] = block.group(1).replace("~~~", "```").replace(";--8<--", "--8<--")
    return out


def values(sf: Sf) -> dict[str, str]:
    op, method_path = sf.operation()
    used = [g for g in LIST_GLOBALS if g in sf.uses]
    globals_fr = ", ".join(f"[{g.replace('SF-G-', 'FR-G-')}-001][]" for g in used)
    rel_api = (sf.folder / "api").relative_to(DOCS_DIR).as_posix()
    return {"FR-001": sf.req("FR", 1), "FR-004": sf.req("FR", 4), "DR": sf.req("DR", 1), "AR": sf.ar_id,
            "AR фичи": f"AR-{sf.code}-001", "FR глобальных": globals_fr, "операция": op, "метод и путь": method_path,
            "якорь AR": sf.ar_id.lower(), "путь api": rel_api}


def link_target(label: str, sf: Sf) -> str | None:
    """Адрес ссылки для ID требования по стандартной структуре docs/."""
    lower = label.lower()
    code, kind = sf.code, sf.kind_code
    if label == "access":
        return f"../index.md#{sf.f_id.lower()}-access"
    if re.fullmatch(rf"(FR|AR)-{code}-{kind}-\d+", label):
        return f"#{lower}"
    if re.fullmatch(rf"DR-{code}-{kind}-\d+", label):
        return f"dr.md#{lower}"
    if re.fullmatch(rf"AR-{code}-\d+", label):
        return f"../ar.md#{lower}"
    m = re.fullmatch(r"FR-G-([A-Z]+)-\d+", label)
    if m:
        return f"../../{GLOBAL_DIR.split('/')[-1]}/sf-g-{m.group(1).lower()}/fr.md#{lower}"
    if re.fullmatch(r"(AR|NFR|SR)-\d+", label):
        kind_dir = label.split('-')[0].lower()
        return f"../../{GLOBAL_DIR.split('/')[-1]}/{kind_dir}/{kind_dir}.md#{lower}"
    return None


def render(sf: Sf, check: bool, log) -> bool:
    blocks = templates(sf.kind)
    vals = values(sf)
    path = sf.folder / "fr.md"
    text = read(path)
    found = {m.group("key") for m in TEXT_BLOCK_RE.finditer(text)}
    for key in blocks:
        if key not in found:
            log(f"  {sf.sf_id}: в fr.md нет маркеров блока «{key}» — типовой текст не вставлен")

    def fill(m: re.Match) -> str:
        key = m.group("key")
        if key not in blocks:
            log(f"  {sf.sf_id}: в описании вида нет шаблона блока «{key}»")
            return m.group(0)
        body = wrap(PLACEHOLDER_RE.sub(lambda p: vals.get(p.group(1), p.group(0)), blocks[key]).rstrip("\n"))
        for p in PLACEHOLDER_RE.findall(body):
            if p in vals or p.startswith("#"):
                continue
            if re.fullmatch(r"[а-яА-ЯёЁ ]+", p):
                log(f"  {sf.sf_id}: в шаблоне «{key}» неизвестный плейсхолдер {{{p}}}")
        return f"{TEXT_BEGIN.format(key=key)}\n\n{body}\n\n{TEXT_END.format(key=key)}"

    updated = TEXT_BLOCK_RE.sub(fill, text)

    # определения ссылок, которых не хватает сгенерированному тексту
    generated = "\n".join(m.group(0) for m in TEXT_BLOCK_RE.finditer(updated))
    used = []
    for m in REF_USE_RE.finditer(generated):
        label = m.group(1) or m.group(2)
        if label not in used:
            used.append(label)
    defined = set(REF_DEF_RE.findall(updated))
    missing = []
    for label in used:
        if label in defined:
            continue
        target = link_target(label, sf)
        if target is None:
            log(f"  {sf.sf_id}: не знаю адреса ссылки [{label}] — добавьте определение вручную")
            continue
        missing.append(f"[{label}]: <{target}>")
    if missing:
        updated = updated.rstrip("\n") + "\n" + "\n".join(missing) + "\n"
    return write_if_changed(path, updated, check)

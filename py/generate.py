"""Генерация типовых сценариев и типового текста требований.

Запуск из корня репозитория продукта (в CI — общий workflow движка, после подключения каталога и до меню и дашборда):

    python engine/py/generate.py           # сформировать и записать
    python engine/py/generate.py --check   # только проверить: код возврата 1, если сформированные файлы устарели
    python engine/py/generate.py --full    # ещё и все сочетания параметров (@full) в ac/<папка SF>.full.generated.feature

Для каждой детальной функциональности (папка sf-* фичи с карточкой SF) по её виду (пункт «Вид» карточки):

1. gen_text.py — типовой текст FR и AR между маркерами в fr.md (шаблоны — описание вида в методике);
2. gen_list.py — типовые сценарии API по правилам тест-дизайна: ac/<папка SF>.generated.feature;
3. gen_templates.py — сценарии подключённых глобальных функциональностей из их шаблонов:
   ac/<папка SF>.global.generated.feature.

Поддерживаемые виды — GENERATED_KINDS в config.py (сейчас LIST); SF другого вида пропускается с сообщением.
Сообщения о данных, которых нет или которые записаны не в постоянной форме, выводятся, но сборку не останавливают:
то, что от таких данных зависит, просто не строится.
Сторонние пакеты не нужны: только стандартная библиотека Python 3.10+.
"""

from __future__ import annotations

import argparse
import sys

from config import DOCS_DIR, GENERATED_KINDS, GLOBAL_DIR, REGISTRY_DIR
import gen_list
import gen_templates
import gen_text
from gen_common import Problem, load_sf


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Типовые сценарии и типовой текст требований.")
    parser.add_argument("--check", action="store_true", help="только проверить: код возврата 1, если файлы устарели")
    parser.add_argument("--full", action="store_true", help="сформировать и все сочетания параметров (@full)")
    args = parser.parse_args(argv)

    registry = DOCS_DIR / REGISTRY_DIR
    global_dir = DOCS_DIR / GLOBAL_DIR
    stale: list[str] = []
    messages: list[str] = []
    log = messages.append
    for feature in sorted(p for p in registry.iterdir() if p.is_dir() and p != global_dir):
        for folder in sorted(p for p in feature.iterdir() if p.is_dir() and p.name.startswith("sf-")):
            sf = load_sf(folder)
            if sf is None:
                continue
            if sf.kind not in GENERATED_KINDS:
                print(f"{sf.sf_id}: вид «{sf.kind or 'не указан'}» генераторы пока не поддерживают — пропущено")
                continue
            steps = [("типовой текст", lambda: gen_text.render(sf, args.check, log)),
                     ("сценарии API", lambda: gen_list.generate(sf, args.check, log, args.full)),
                     ("сценарии глобальных функциональностей", lambda: gen_templates.expand(sf, args.check, log))]
            for title, run in steps:
                try:
                    changed = run()
                except Problem as exc:
                    log(f"  {sf.sf_id}: {title} не сформированы — {exc}")
                    continue
                state = "устарели" if args.check and changed else "обновлены" if changed else "без изменений"
                print(f"{sf.sf_id}: {title} — {state}")
                if changed:
                    stale.append(f"{sf.sf_id}: {title}")
    for message in messages:
        print(message)
    if args.check and stale:
        print("Сформированные файлы устарели: запустите python engine/py/generate.py", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

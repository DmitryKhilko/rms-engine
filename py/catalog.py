"""Подключение каталога движка к сайту продукта.

Запуск из корня репозитория продукта (в CI — общий workflow движка .github/workflows/build.yml, после пересчёта версий и
до сборки меню и дашборда):

    python engine/py/catalog.py           # скопировать каталог в docs/ продукта
    python engine/py/catalog.py --check   # только проверить, что копия совпадает с каталогом движка

Общее для всех продуктов хранится в движке, в папке catalog/: сейчас это методика ведения требований
(catalog/methodology). Скрипт копирует каждую папку каталога в docs/ продукта по таблице CATALOG_COPIES из config.py:
папка назначения удаляется и создаётся заново, поэтому в продукте всегда точная копия каталога той версии движка, на
которую ссылается продукт. Папки назначения перечислены в .gitignore продукта: в его репозиторий копия не попадает.

Версию и «Журнал изменений» методики считает changelog.py по истории движка до копирования:

    python engine/py/changelog.py --docs engine/catalog --repo-url https://github.com/<владелец>/rms-engine

Сторонние пакеты не нужны: только стандартная библиотека Python 3.10+.
"""

from __future__ import annotations

import argparse
import filecmp
import shutil
import sys
from pathlib import Path

from config import CATALOG_COPIES, DOCS_DIR, ENGINE_ROOT


def same_tree(a: Path, b: Path) -> bool:
    if not b.is_dir():
        return False
    cmp = filecmp.dircmp(a, b)
    if cmp.left_only or cmp.right_only or cmp.diff_files or cmp.funny_files:
        return False
    return all(same_tree(a / d, b / d) for d in cmp.common_dirs)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Копирование каталога движка в docs/ продукта.")
    parser.add_argument("--check", action="store_true", help="только проверить: код возврата 1, если копия устарела")
    args = parser.parse_args(argv)
    stale = 0
    for source, target in CATALOG_COPIES:
        src, dst = ENGINE_ROOT / source, DOCS_DIR / target
        if not src.is_dir():
            print(f"Нет папки каталога: {src}", file=sys.stderr)
            return 1
        if args.check:
            if not same_tree(src, dst):
                stale += 1
                print(f"Копия устарела: docs/{target} (источник — {source} движка)")
            continue
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        print(f"Каталог: {source} → docs/{target}")
    if stale:
        print("Запустите python engine/py/catalog.py", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

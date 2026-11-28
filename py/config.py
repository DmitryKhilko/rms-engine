"""Настройки движка rms-engine: пути, названия, словари, маркеры и регулярные выражения.

Файл не содержит логики: скрипты (changelog.py, status.py, nav.py, dashboard.py) берут отсюда все значения, которые
может понадобиться поменять.

Значения в этом файле — стандарт предприятия, общий для всех продуктов: структура папок docs/, неизменная часть меню,
названия папок и файлов в меню, статусы, оформление дашборда. В репозитории продукта настроек скриптов нет: аналитик
ведёт только документы (docs/) и данные продукта в zensical.toml (название сайта, адреса, трекер задач). Названия фич
и глобальных функциональностей в меню берутся из заголовков их index.md.

Скрипты запускаются из корня репозитория продукта (python engine/py/<скрипт>.py): корень продукта — текущая папка
или папка из переменной окружения RMS_PRODUCT_ROOT.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

# ---------------------------------------------------------------------------
# Пути (репозиторий продукта)
# ---------------------------------------------------------------------------
REPO_ROOT = Path(os.environ.get("RMS_PRODUCT_ROOT") or Path.cwd()).resolve()   # корень репозитория продукта
ENGINE_ROOT = Path(__file__).resolve().parents[1]    # корень движка (py/config.py → ..)
DOCS_DIR = REPO_ROOT / "docs"                        # исходники сайта
ZENSICAL_CONFIG = REPO_ROOT / "zensical.toml"        # настройки сайта: repo_url, блок меню
INDEX_NAME = "index.md"                              # индекс папки

FRONT_MATTER_RE = re.compile(r"\A---[ \t]*\n(.*?\n)---[ \t]*(?:\n|\Z)", re.DOTALL)


# ===========================================================================
# ВЕРСИИ И ЖУРНАЛ ИЗМЕНЕНИЙ (changelog.py)
# ===========================================================================
# Журнал ведётся только в index.md с заголовком журнала; такой index.md отвечает за свою папку и подпапки без
# собственного журнала. Версия X.YY.ZZ считается по сообщениям коммитов (Conventional Commits). Подробнее — changelog.py.

CHANGELOG_TITLE = "Журнал изменений"
CHANGELOG_ANCHOR = "change-history"
CHANGELOG_EMPTY = "Записей пока нет."
ENTRY_AUTHOR_LABEL = "Редактор"
FILES_SEPARATOR = ", "                  # между изменёнными файлами в записи журнала
COMMIT_URL_PATH = "/commit/"            # одинаково для GitHub и Gitea

# Метаданные версии в Front Matter index.md; обновляются, только если в нём есть поле VERSION_KEY
VERSION_KEY = "version"                 # версия раздела
DATETIME_KEY = "version_datetime"       # дата и время коммита, давшего текущую версию
EDITOR_KEY = "editor"                   # автор этого коммита

DEFAULT_VERSION = "0.00.00"
DATETIME_FORMAT = "%d.%m.%Y %H:%M:%S"   # для git: --date=format:... (ДД.ММ.ГГГГ ЧЧ:ММ:СС)
DRAFT_TYPE = "draft"                    # префикс коммита: версия и журнал не меняются
GENERATED_COMMIT_MARK = "[skip ci]"     # пометка автоматических коммитов CI: в версиях не учитываются

CHANGELOG_HEADING_RE = re.compile(
    rf"^##[ \t]+{re.escape(CHANGELOG_TITLE)}[ \t]*\{{#{CHANGELOG_ANCHOR}(?:[ \t][^}}]*)?\}}[ \t]*$")
CONVENTIONAL_RE = re.compile(r"^(?P<type>[A-Za-z]+)(\([^)\n]*\))?(?P<bang>!)?:[ \t]*\S")
REPO_URL_RE = re.compile(r'^repo_url\s*=\s*"([^"]+)"', re.MULTILINE)


# ===========================================================================
# КАТАЛОГ ДВИЖКА (catalog.py)
# ===========================================================================
# Общее для всех продуктов (методика ведения требований) хранится в папке catalog/ движка и при сборке копируется в
# docs/ продукта: (папка каталога относительно корня движка, папка назначения относительно docs/). Папки назначения
# перечислены в .gitignore продукта.

CATALOG_COPIES = [
    ("catalog/methodology", "methodology"),
]


# ===========================================================================
# ГЕНЕРАТОРЫ (generate.py)
# ===========================================================================
# Генераторы строят из требований типовые сценарии и типовой текст. Поддерживаемые виды SF — GENERATED_KINDS; SF
# другого вида пропускается с сообщением. Описание вида и шаблоны типового текста — в методике (каталог движка).

GENERATED_KINDS = {"LIST"}
KIND_DOCS = ENGINE_ROOT / "catalog" / "methodology" / "kinds"   # описание вида: <вид в нижнем регистре>.md
AC_DIR = "ac"                                                   # папка сценариев SF и SF-G
TEMPLATE_SUFFIX = ".template.feature"                           # шаблон сценариев SF-G
GENERATED_SUFFIX = ".generated.feature"                         # типовые сценарии SF: <папка SF>.generated.feature
GLOBAL_GENERATED_SUFFIX = ".global.generated.feature"           # развёрнутые шаблоны: <папка SF>.global.generated.feature
GENERATED_HEADER = "# Сформировано движком rms-engine (generate.py) по требованиям: вручную не редактировать."
TEXT_BEGIN = "<!-- BEGIN GENERATED {key} — типовой текст вида, вручную не редактируйте -->"
TEXT_END = "<!-- END GENERATED {key} -->"
TEXT_BLOCK_RE = re.compile(r"<!-- BEGIN GENERATED (?P<key>[A-Z]+ [A-Z]+-\d+)[^\n]*-->\n.*?<!-- END GENERATED (?P=key) -->",
                           re.DOTALL)
PAIRWISE_LIMIT = 50                                             # строк @each и @pairwise в одном сценарии


# ===========================================================================
# ОБЩИЕ НАСТРОЙКИ САЙТА (site_settings.py)
# ===========================================================================
# Тема и расширения Markdown общие для всех продуктов: файл SITE_BASE движка. site_settings.py переписывает им блок
# между маркерами SITE_BEGIN и SITE_END в zensical.toml продукта (нет маркеров — добавляет блок после меню).

SITE_BASE = ENGINE_ROOT / "zensical.base.toml"
SITE_BEGIN = "# BEGIN ENGINE SETTINGS — общие настройки движка rms-engine, вручную не редактируйте"
SITE_BEGIN_PREFIX = "# BEGIN ENGINE SETTINGS"
SITE_END = "# END ENGINE SETTINGS"
SITE_RE = re.compile(re.escape(SITE_BEGIN_PREFIX) + r"[^\n]*\n.*?" + re.escape(SITE_END), re.DOTALL)


# ===========================================================================
# МЕНЮ САЙТА (nav.py)
# ===========================================================================
# Блок `nav = [...]` в zensical.toml между маркерами NAV_BEGIN и NAV_END целиком формирует nav.py. Неизменная часть меню
# задаётся списком NAV ниже, а вместо элемента REGISTRY скрипт подставляет группу реестра, собранную по папкам
# REGISTRY_DIR, вместо GLOBAL_SF — пункты глобальных функциональностей из папок GLOBAL_SF_DIR. Пути страниц —
# относительно docs/. Страницы, которой нет в docs/ продукта, в меню просто нет; группа без страниц тоже не выводится.

NAV_BEGIN = "# BEGIN GENERATED NAV — не редактируйте вручную"
NAV_BEGIN_PREFIX = "# BEGIN GENERATED NAV"
NAV_END = "# END GENERATED NAV"
# Начальный маркер ищется по началу строки (после него допустим любой комментарий), конечный — как есть
NAV_RE = re.compile(re.escape(NAV_BEGIN_PREFIX) + r"[^\n]*\n.*?" + re.escape(NAV_END), re.DOTALL)

# Место группы реестра в NAV
REGISTRY = "<REGISTRY>"
# Место пунктов глобальных функциональностей в NAV (без своей группы)
GLOBAL_SF = "<GLOBAL_SF>"

# Неизменная часть меню — стандартная структура docs/. Элемент: ("Название", "путь.md") — страница; ("Название",
# [элементы]) — группа; "путь.md" без названия — индекс группы (первым элементом группы: щелчок на группе открывает
# эту страницу).
NAV = [
    ("О продукте", "index.md"),
    ("Проект", "project/index.md"),
    ("Требования", [
        ("Глоссарий", "requirements/business-context/glossary.md"),
        ("Бизнес-требования", "requirements/business-context/business-requirements.md"),
        REGISTRY,
    ]),
    ("Методика", [
        "methodology/index.md",
        ("Глоссарий", "methodology/glossary.md"),
        ("Виды функциональностей", [
            "methodology/kinds/index.md",
            ("Список (LIST)", "methodology/kinds/list.md"),
        ]),
        ("Правила тест-дизайна", "methodology/test-design.md"),
        ("Каталог шагов", "methodology/steps-catalog.md"),
    ]),
    ("Архив", "requirements-archive/index.md"),
]

# --- Группа реестра («Требования к продукту») ---
# Папка реестра: каждая её подпапка с index.md — фича. Индекс самой папки (страница с дашбордом) открывается щелчком
# на группе. Внутри группы сначала идут пункты REGISTRY_LEAD (в том же виде, что NAV), затем фичи.
REGISTRY_TITLE = "Требования к продукту"
REGISTRY_DIR = "requirements/features"
# Глобальные требования лежат внутри папки реестра, но фичей не считаются: реестр эту папку пропускает
GLOBAL_DIR = f"{REGISTRY_DIR}/global"
REGISTRY_LEAD = [
    ("Глобальные требования", [
        f"{GLOBAL_DIR}/index.md",
        ("Дизайн-система", f"{GLOBAL_DIR}/design-system/index.md"),
        ("Глобальные AR", [
            f"{GLOBAL_DIR}/ar/index.md",
            ("AR", f"{GLOBAL_DIR}/ar/ar.md"),
        ]),
        ("Глобальные NFR", [
            f"{GLOBAL_DIR}/nfr/index.md",
            ("NFR", f"{GLOBAL_DIR}/nfr/nfr.md"),
        ]),
        ("Глобальные SR", [
            f"{GLOBAL_DIR}/sr/index.md",
            ("SR", f"{GLOBAL_DIR}/sr/sr.md"),
        ]),
        GLOBAL_SF,
    ]),
]

# Название фичи — текст после ID в заголовке требования F в index.md фичи: «## F-PT. Справочник видов изделий {#f-pt}»
# → «Справочник видов изделий». Нет такого заголовка — заголовок первого уровня без якоря (с предупреждением), нет и
# его — имя папки.
FEATURE_TITLE_RE = re.compile(
    r"^#{1,6}[ \t]+F-[A-Z0-9]+(?:-[A-Z0-9]+)*\.[ \t]+(?P<title>.+?)(?:[ \t]*\{[^}\n]*\})?[ \t]*$", re.MULTILINE)
H1_RE = re.compile(r"^#[ \t]+(?P<title>.+?)(?:[ \t]*\{[^}]*\})?[ \t]*$", re.MULTILINE)

# Порядок фич: поле `order` в метаданных index.md фичи (меньше — выше), без него — после, по имени папки
ORDER_KEY = "order"

# Подпапки фичи: имя папки → название в меню. Порядок в словаре — порядок в меню; папки не из словаря идут после,
# по алфавиту. Название такой папки sf-* — текст после ID в заголовке SF её index.md («## SF-PT-EXPORT. Выгрузка»),
# иначе — имя папки (с предупреждением).
FOLDER_TITLES = {
    "f": "Общие",
    "sf-list": "Список",
}

# Файлы внутри фичи и её подпапок (кроме index.md): имя файла → название в меню. Порядок в словаре — порядок в меню;
# файлы не из словаря идут после, по алфавиту, с именем файла вместо названия (и предупреждением).
FILE_TITLES = {
    "uc.md": "UC",
    "dr.md": "DR",
    "fr.md": "FR",
    "ar.md": "AR",
    "nfr.md": "NFR",
    "ui.md": "UI",
}
# Приставка к названию файла, лежащего прямо в папке фичи (общие требования фичи): «Общие UC», «Общие DR»…
FEATURE_FILE_PREFIX = "Общие "

# --- Глобальные функциональности ---
# Подпапки GLOBAL_SF_DIR с приставкой GLOBAL_SF_PREFIX и файлом index.md — глобальные функциональности. В меню они идут
# на месте GLOBAL_SF прямо в группе «Глобальные требования», без своей группы. Внутри — как у подфункциональности
# реестра: index.md, затем файлы по FILE_TITLES («DR», «FR», «UI»…).
GLOBAL_SF_DIR = GLOBAL_DIR
GLOBAL_SF_PREFIX = "sf-g-"
# Название в меню — текст после ID в заголовке SF в index.md папки («## SF-G-PAG. Пагинация {#sf-g-pag}»), иначе имя
# папки (с предупреждением). Порядок — поле `order` в метаданных index.md (меньше — выше, как у фич), без него — после,
# по имени папки.

# Название SF — текст после ID в заголовке SF в index.md («## SF-PT-LIST. Список видов изделий {#sf-pt-list}»)
SF_TITLE_RE = re.compile(
    r"^#{1,6}[ \t]+SF-[A-Z0-9]+(?:-[A-Z0-9]+)*\.[ \t]+(?P<title>.+?)(?:[ \t]*\{[^}\n]*\})?[ \t]*$", re.MULTILINE)


# ===========================================================================
# СТАТУСЫ И ЗНАЧКИ (status.py)
# ===========================================================================
# Статус SF аналитик вписывает вручную в index.md папки sf-*: строка «- **Статус**: анализ» (первая такая строка в файле).
# По нему скрипт ведёт метаданные этого index.md: `status` (русское название статуса — его выводит «паспорт» страницы,
# custom/passport.html) и `icon` (значок в левом меню). Статус F вычисляется из статусов её SF по правилу Jira для
# эпиков (см. status.py) и пишется только в `status`: поля `icon` у F нет, в левом меню значок только у SF. `status`
# и `icon` в метаданных вручную не правят.

# Статус → значок (форма как в тексте Markdown; в поле `icon` скрипт пишет её как lucide/<имя>)
STATUS_ICONS = {
    "бэклог": ":lucide-file:",
    "анализ": ":lucide-file-pen-line:",
    "готово к разработке": ":lucide-file-check:",
    "разработка": ":lucide-file-braces:",
    "реализовано": ":lucide-file-text:",
    "архив": ":lucide-file-archive:",
    "в работе": ":lucide-file-clock:",         # только для F (вычисляется, вручную не вписывают)
}
# Статусы, которые аналитик может вписать в SF вручную
SF_STATUSES = ["бэклог", "анализ", "готово к разработке", "разработка", "реализовано", "архив"]

# Статус F по правилу Jira для эпиков (SF в архиве не учитываются):
#   все SF в бэклоге — F в бэклоге; все SF реализованы — F реализована; иначе — F в работе; все SF в архиве — F в архиве.
BACKLOG_STATUS = "бэклог"
DONE_STATUS = "реализовано"
IN_PROGRESS_STATUS = "в работе"
ARCHIVED_STATUS = "архив"

SF_FOLDER_PREFIX = "sf-"                # папки подфункциональностей внутри папки фичи
STATUS_KEY = "status"
ICON_KEY = "icon"
STATUS_LINE_RE = re.compile(r"^[-*][ \t]+\*\*Статус\*\*:[ \t]*(?P<status>.*?)[ \t]*$", re.MULTILINE)

# --- Приоритет (тот же скрипт status.py) ---
# Приоритет SF аналитик вписывает вручную в index.md папки sf-*: строка «- **Приоритет**: must». Скрипт записывает его
# в поле `priority` метаданных (первой строкой). Приоритет F вычисляется: самый строгий приоритет среди её SF (SF в архиве
# не учитываются, если есть другие). В тексте F строку «Приоритет» не ведут.
PRIORITY_KEY = "priority"
PRIORITY_ORDER = ["must", "should", "could", "won't"]   # от самого строгого к самому мягкому (MoSCoW)
PRIORITY_LINE_RE = re.compile(r"^[-*][ \t]+\*\*Приоритет\*\*:[ \t]*(?P<priority>.*?)[ \t]*$", re.MULTILINE)


# ===========================================================================
# ДАШБОРД РЕЕСТРА (dashboard.py)
# ===========================================================================
# Дашборд записывается в DASHBOARD_PAGE между маркерами DASHBOARD_BEGIN и DASHBOARD_END (если маркеров нет — сразу
# после заголовка первого уровня). Всё, что вне маркеров, ведут вручную. Оформление — custom/css/extra.css, раздел 12.

DASHBOARD_PAGE = "requirements/features/index.md"     # относительно docs/
DASHBOARD_BEGIN = "<!-- BEGIN GENERATED DASHBOARD — не редактируйте вручную -->"
DASHBOARD_BEGIN_PREFIX = "<!-- BEGIN GENERATED DASHBOARD"
DASHBOARD_END = "<!-- END GENERATED DASHBOARD -->"
DASHBOARD_RE = re.compile(re.escape(DASHBOARD_BEGIN_PREFIX) + r"[^\n]*\n.*?" + re.escape(DASHBOARD_END), re.DOTALL)

# Класс оформления каждого статуса (custom/css/extra.css)
STATUS_CSS = {
    "бэклог": "backlog",
    "анализ": "analysis",
    "готово к разработке": "ready",
    "разработка": "development",
    "реализовано": "released",
    "архив": "archived",
    "в работе": "in-progress",
}
# Пояснения в блоке «Статусы функциональностей»
STATUS_DESCRIPTIONS = {
    "бэклог": "зафиксированное сырое требование или идея",
    "анализ": "детализация и согласование требования",
    "готово к разработке": "утверждённое требование, готовое к реализации",
    "разработка": "требование в работе у команды разработки и тестирования",
    "реализовано": "код, связанный с требованием, успешно развёрнут на проде",
    "архив": "отклонённое или устаревшее требование",
    "в работе": "только у F: часть её SF уже в работе, но реализованы ещё не все",
}

# Проверки блока «Требует внимания»
FR_FILE = "fr.md"                                    # функциональные требования SF
FR_HEADING_RE = re.compile(r"^#{2,3}[ \t]+(?P<id>FR-[A-Z0-9]+(?:-[A-Z0-9]+)*)\b", re.MULTILINE)
ACCEPTANCE_MARK = "```gherkin"                       # критерии приёмки внутри блока FR
# ID требования в начале заголовка; после ID — точка и название («## FR-PT-LIST-001. Получение страницы…»), якорь или
# конец строки
REQUIREMENT_ID_RE = re.compile(
    r"^#{1,3}[ \t]+(?P<id>(?:F|SF|FR|DR|AR|UC|NFR|UI)-[A-Z0-9]+(?:-[A-Z0-9]+)*)(?=[.: \t{]|$)", re.MULTILINE)
# Вопросы (….Q01) и допущения (….H01): пункт списка «- **FR-PT-LIST-001.H01**» с вложенными атрибутами
NOTE_RE = re.compile(
    r"^[-*][ \t]+\*\*(?P<id>[A-Z0-9]+(?:-[A-Z0-9]+)*\.(?P<kind>[HQ])\d+)\*\*[ \t]*\n(?P<body>(?:[ \t]+\S.*\n?)*)",
    re.MULTILINE)
NOTE_STATUS_RE = re.compile(r"\*\*Статус\*\*:[ \t]*(?P<value>.*?)[ \t]*$", re.MULTILINE)
NOTE_OWNER_RE = re.compile(r"\*\*(?:Подтверждает|Решает)\*\*:[ \t]*(?P<value>.*?)[ \t]*$", re.MULTILINE)
NOTE_KINDS = {"Q": "вопрос", "H": "допущение"}
# Финальные статусы: пункт с таким статусом в «Неподтверждённые вопросы и допущения» не попадает
NOTE_FINAL = {"Q": {"закрыт"}, "H": {"принято", "подтверждено", "отвергнуто"}}
# Папки, где ищутся вопросы и допущения, повторяющиеся коды, битые ссылки и записи журналов (относительно docs/)
ATTENTION_DIRS = [REGISTRY_DIR]                      # глобальные требования — внутри неё
HEADING_ANCHOR_RE = re.compile(r"^#{1,6}[ \t]+.*?\{#(?P<id>[\w-]+)[^}\n]*\}[ \t]*$", re.MULTILINE)
ANCHOR_RE = re.compile(r"\{#(?P<id>[\w-]+)|\bid=[\"'](?P<html>[\w-]+)[\"']")
REF_LINK_RE = re.compile(r"^\[(?P<label>[^\]]+)\]:[ \t]*<?(?P<url>[^>\s]+)>?", re.MULTILINE)
INLINE_LINK_RE = re.compile(r"\]\((?P<url>[^)\s]+)\)")

# «Последние изменения»: записи журналов за последние CHANGES_DAYS календарных дней, считая сегодняшний. «Сегодня» —
# по часовому поясу CHANGES_TIMEZONE (время записей журнала — время коммита по часам аналитика).
CHANGES_DAYS = 10
CHANGES_TIMEZONE = "Europe/Minsk"
JOURNAL_ENTRY_RE = re.compile(
    r"^- \[Версия (?P<version>[\d.]+) \((?P<when>\d\d\.\d\d\.\d{4} \d\d:\d\d(?::\d\d)?)(?:; (?P<files>[^)]*))?\)\]"
    r"\((?P<url>[^)]+)\)(?:\{[^}]*\})?\. [^:\n]+:[ \t]*(?P<author>.+?)[ \t]*$", re.MULTILINE)

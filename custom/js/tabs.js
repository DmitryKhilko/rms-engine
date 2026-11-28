/* ==========================================================================
   tabs.js — страница, которую открывает вкладка горизонтального меню

   Встраивается в каждую страницу из custom/main.html (блок scripts).

   Тема ведёт вкладку на первую страницу её группы. Если первым пунктом левого меню
   группы должна стоять другая страница (например, «Глоссарий» в «Методике»), а вкладка
   должна открывать главную страницу группы (index.md папки), вкладка перечисляется
   в TAB_HOME. Скрипт меняет адрес такой вкладки: вместо первой страницы группы —
   index.md той же папки. Пункт этой страницы в левом меню становится активным.

   Порядок пунктов левого меню задаёт NAV в py/config.py движка; для вкладки из TAB_HOME
   страница index.md записывается в группе обычным пунктом с названием, а не первой
   строкой без названия.

   Файл встраивается как шаблон Jinja, поэтому в нём (и в комментариях) нельзя писать:
   две открывающие фигурные скобки подряд, фигурную скобку с процентом, фигурную скобку
   с решёткой и закрывающий тег script.
   ========================================================================== */

(function () {
  "use strict";

  if (window.__tabsLoaded) {
    return;
  }
  window.__tabsLoaded = true;

  /* Названия вкладок (как в меню), которые открывают index.md папки своей первой страницы */
  var TAB_HOME = ["Методика"];

  /* Ссылки вкладок: если Zensical изменит разметку, править только здесь */
  var TAB_LINK = ".md-tabs__link";

  /* Адрес index.md папки, в которой лежит страница с адресом href:
     .../methodology/glossary/ → .../methodology/, .../methodology/glossary.html → .../methodology/index.html */
  function folderIndex(href) {
    var url = new URL(href, document.baseURI);
    var path = url.pathname;
    if (/\/$/.test(path)) {
      path = path.replace(/[^\/]+\/$/, "");
    } else {
      path = path.replace(/[^\/]+$/, "index.html");
    }
    url.pathname = path;
    url.hash = "";
    return url.href;
  }

  function retarget() {
    var links = document.querySelectorAll(TAB_LINK);
    for (var i = 0; i < links.length; i++) {
      var link = links[i];
      if (link.dataset.tabHome) {
        continue;
      }
      if (TAB_HOME.indexOf(link.textContent.trim()) < 0) {
        continue;
      }
      link.setAttribute("href", folderIndex(link.getAttribute("href")));
      link.dataset.tabHome = "1";
    }
  }

  /* document$ — поток событий темы: срабатывает после загрузки каждой страницы,
     в том числе при мгновенной навигации (шапка с вкладками при этом может перерисоваться). */
  if (typeof document$ !== "undefined" && document$ && typeof document$.subscribe === "function") {
    document$.subscribe(retarget);
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", retarget);
  } else {
    retarget();
  }
})();

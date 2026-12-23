/* excel2suso — textes des fenêtres de l'extension dans la langue du navigateur (français, anglais). */
"use strict";
(function () {
  var api = typeof browser !== "undefined" ? browser : chrome;
  function t(cle) { return api.i18n.getMessage(cle) || cle; }
  document.documentElement.lang = /^fr/i.test(api.i18n.getUILanguage()) ? "fr" : "en";
  document.querySelectorAll("[data-i18n]").forEach(function (el) { el.textContent = t(el.getAttribute("data-i18n")); });
  document.querySelectorAll("[data-i18n-title]").forEach(function (el) { el.title = t(el.getAttribute("data-i18n-title")); });
  var titre = document.querySelector("title[data-i18n]");
  if (titre) document.title = titre.textContent;
  window.excel2susoT = t;
})();

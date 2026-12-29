(function () {
  "use strict";
  document.documentElement.classList.add("js");

  // Mobile menu
  var menu = document.querySelector(".menu-button");
  var nav = document.getElementById("nav");
  if (menu && nav) {
    menu.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      menu.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // Project photo gallery
  var main = document.getElementById("main-photo");
  document.querySelectorAll(".thumb").forEach(function (thumb) {
    thumb.addEventListener("click", function () {
      main.src = thumb.dataset.src;
      main.closest("a").href = thumb.dataset.src;
      document.querySelectorAll(".thumb").forEach(function (t) { t.removeAttribute("aria-pressed"); });
      thumb.setAttribute("aria-pressed", "true");
    });
  });

  // Keep the calculator selections when the language is switched
  var form = document.getElementById("calc-form");
  var langForm = document.querySelector(".lang");
  var STORE = "calc-draft";
  if (form && langForm) {
    langForm.addEventListener("submit", function () {
      var entries = [];
      new FormData(form).forEach(function (value, key) {
        if (key !== "csrfmiddlewaretoken") entries.push([key, value]);
      });
      try { sessionStorage.setItem(STORE, JSON.stringify({ url: location.pathname + location.search, entries: entries })); } catch (e) {}
    });
    try {
      var draft = JSON.parse(sessionStorage.getItem(STORE) || "null");
      sessionStorage.removeItem(STORE);
      if (draft && draft.url === location.pathname + location.search) {
        form.querySelectorAll("input[type=checkbox],input[type=radio]").forEach(function (el) { el.checked = false; });
        draft.entries.forEach(function (pair) {
          form.querySelectorAll('[name="' + pair[0] + '"]').forEach(function (el) {
            if (el.type === "radio" || el.type === "checkbox") { if (el.value === pair[1]) el.checked = true; }
            else if (el.type !== "hidden") el.value = pair[1];
          });
        });
      }
    } catch (e) {}
  }

  // Copy and share the calculation
  var textBox = document.getElementById("calc-text");
  var copyButton = document.getElementById("copy-button");
  if (textBox && copyButton) {
    var status = document.getElementById("copy-status");
    var done = function (ok) {
      status.textContent = ok ? copyButton.dataset.ok : copyButton.dataset.fail;
      if (!ok) { textBox.closest("details").open = true; textBox.focus(); textBox.select(); }
    };
    var legacyCopy = function () {
      var area = document.createElement("textarea");
      area.value = textBox.value;
      area.style.cssText = "position:fixed;top:0;left:0;opacity:0";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) {}
      area.remove();
      done(ok);
    };
    copyButton.addEventListener("click", function () {
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(textBox.value).then(function () { done(true); }, legacyCopy);
      } else {
        legacyCopy();
      }
    });
    var share = document.getElementById("share-button");
    if (share && navigator.share) {
      share.hidden = false;
      share.addEventListener("click", function () {
        navigator.share({ title: "Shahzoda.Premium", text: textBox.value }).catch(function () {});
      });
    }
  }
})();

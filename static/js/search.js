// Client-side search over /index.json (built by build.py).
// Markup and keyboard behaviour follow hugo-PaperMod's fastsearch (MIT).

(function () {
  var input = document.getElementById("searchInput");
  var list = document.getElementById("searchResults");
  var box = document.getElementById("searchbox");
  if (!input || !list) return;

  var posts = [];
  var first = null;
  var last = null;

  fetch("/index.json")
    .then(function (r) { return r.json(); })
    .then(function (data) {
      posts = data.map(function (p) {
        p._title = p.title.toLowerCase();
        p._text = (p.title + " " + p.summary + " " + p.tags.join(" ") + " " + p.content).toLowerCase();
        return p;
      });
      input.disabled = false;
      input.focus();
      if (input.value) render();
    })
    .catch(function (err) { console.error("Search index failed to load", err); });

  function search(query) {
    var terms = query.toLowerCase().split(/\s+/).filter(Boolean);
    if (!terms.length) return [];
    return posts
      .filter(function (p) {
        return terms.every(function (t) { return p._text.indexOf(t) !== -1; });
      })
      .map(function (p) {
        var score = terms.reduce(function (s, t) { return s + (p._title.indexOf(t) !== -1 ? 1 : 0); }, 0);
        return { post: p, score: score };
      })
      .sort(function (a, b) { return b.score - a.score; })
      .slice(0, 20)
      .map(function (r) { return r.post; });
  }

  function render() {
    var results = search(input.value.trim());
    list.innerHTML = "";
    results.forEach(function (p) {
      var li = document.createElement("li");
      li.appendChild(document.createTextNode(p.title));
      li.insertAdjacentHTML("beforeend",
        '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
        'stroke-linecap="round" stroke-linejoin="round"><polyline points="13 17 18 12 13 7"></polyline>' +
        '<polyline points="6 17 11 12 6 7"></polyline></svg>');
      var a = document.createElement("a");
      a.className = "entry-link";
      a.href = p.permalink;
      a.setAttribute("aria-label", p.title);
      li.appendChild(a);
      list.appendChild(li);
    });
    first = list.firstElementChild;
    last = list.lastElementChild;
  }

  function focusResult(link) {
    document.querySelectorAll(".focus").forEach(function (el) { el.classList.remove("focus"); });
    if (!link) return;
    link.focus();
    if (link.parentElement) link.parentElement.classList.add("focus");
  }

  var timer;
  input.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(render, 120);
  });

  document.addEventListener("keydown", function (e) {
    var active = document.activeElement;
    if (e.key === "Escape") {
      input.value = "";
      list.innerHTML = "";
      first = last = null;
      input.focus();
      return;
    }
    if (!first || !box.contains(active)) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (active === input) focusResult(first.querySelector(".entry-link"));
      else if (active.parentElement !== last) focusResult(active.parentElement.nextElementSibling.querySelector(".entry-link"));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (active.parentElement === first) focusResult(input);
      else if (active !== input) focusResult(active.parentElement.previousElementSibling.querySelector(".entry-link"));
    } else if (e.key === "ArrowRight" && active.matches(".entry-link")) {
      active.click();
    }
  });
})();

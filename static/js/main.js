// Theme toggle, scroll-to-top button and smooth in-page anchors.
// Behaviour follows hugo-PaperMod (MIT).

(function () {
  var toggle = document.getElementById("theme-toggle");
  if (toggle) {
    toggle.addEventListener("click", function () {
      var html = document.documentElement;
      var next = html.dataset.theme === "dark" ? "light" : "dark";
      html.dataset.theme = next;
      localStorage.setItem("pref-theme", next);
    });
  }

  var topLink = document.getElementById("top-link");
  if (topLink) {
    var ticking = false;
    window.addEventListener("scroll", function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () {
        var threshold = window.innerHeight;
        var shown = document.documentElement.scrollTop > threshold || document.body.scrollTop > threshold;
        topLink.classList.toggle("hidden", !shown);
        ticking = false;
      });
    }, { passive: true });
  }

  document.querySelectorAll('a[href^="#"]').forEach(function (anchor) {
    anchor.addEventListener("click", function (e) {
      var id = decodeURIComponent(this.getAttribute("href").slice(1));
      var target = id === "top" ? document.body : document.getElementById(id);
      if (!target) return;
      e.preventDefault();
      var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      target.scrollIntoView(reduce ? undefined : { behavior: "smooth" });
      if (id === "top") {
        history.replaceState(null, "", " ");
      } else {
        history.pushState(null, "", "#" + id);
      }
    });
  });
})();

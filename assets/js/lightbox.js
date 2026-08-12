/* Gallery lightbox.
   Progressive enhancement: without JS the .shot buttons simply do nothing and the
   grid still reads fine. Photo data comes from the data-* attributes the build
   already wrote onto each frame, so there's no second source of truth. */

(function () {
  "use strict";

  var rows = document.querySelector(".rows");
  if (!rows || !window.HTMLDialogElement) return;

  var shots = Array.prototype.slice.call(rows.querySelectorAll(".shot"));
  if (!shots.length) return;

  var frames = shots.map(function (el) {
    return {
      full: el.dataset.full,
      w: +el.dataset.w,
      h: +el.dataset.h,
      alt: el.querySelector("img").alt
    };
  });

  var dialog = document.createElement("dialog");
  dialog.className = "lightbox";
  dialog.setAttribute("aria-label", "Photo viewer");
  dialog.innerHTML =
    '<div class="lightbox-stage"><img alt=""></div>' +
    '<div class="lightbox-bar">' +
      '<button type="button" class="lb-btn" data-nav="-1" aria-label="Previous photo">←</button>' +
      '<button type="button" class="lb-btn" data-nav="1" aria-label="Next photo">→</button>' +
      '<span class="counter" aria-live="polite"></span>' +
      '<span class="spacer"></span>' +
      '<button type="button" class="lb-btn" data-close aria-label="Close viewer">Close</button>' +
    "</div>";
  document.body.appendChild(dialog);

  var img = dialog.querySelector("img");
  var counter = dialog.querySelector(".counter");
  var prevBtn = dialog.querySelector('[data-nav="-1"]');
  var nextBtn = dialog.querySelector('[data-nav="1"]');
  var index = 0;
  var opener = null;

  function preload(i) {
    if (i < 0 || i >= frames.length) return;
    new Image().src = frames[i].full;
  }

  function show(i) {
    index = Math.max(0, Math.min(frames.length - 1, i));
    var f = frames[index];
    img.src = f.full;
    img.width = f.w;
    img.height = f.h;
    img.alt = f.alt;
    counter.textContent = index + 1 + " / " + frames.length;
    prevBtn.disabled = index === 0;
    nextBtn.disabled = index === frames.length - 1;
    preload(index + 1);
    preload(index - 1);
  }

  function open(i, from) {
    opener = from || null;
    show(i);
    document.body.classList.add("lb-open");
    dialog.showModal();
  }

  /* Teardown is called directly from every close path rather than hung off the
     dialog's "close" event: not every engine fires that event reliably, and when it
     doesn't, the scroll lock stays on and the page is stuck. The listener below is
     kept only as a safety net for closes we did not initiate. */
  function close() {
    if (dialog.open) dialog.close();
    document.body.classList.remove("lb-open");
    img.removeAttribute("src");
    if (opener) { opener.focus(); opener = null; }
  }

  dialog.addEventListener("close", close);

  shots.forEach(function (el, i) {
    el.addEventListener("click", function () { open(i, el); });
  });

  dialog.addEventListener("click", function (e) {
    var nav = e.target.closest("[data-nav]");
    if (nav) return show(index + +nav.dataset.nav);
    if (e.target.closest("[data-close]")) return close();
    // A click on the empty space around the photo closes, same as the backdrop.
    if (!e.target.closest("img")) close();
  });

  dialog.addEventListener("keydown", function (e) {
    if (e.key === "ArrowRight") { e.preventDefault(); show(index + 1); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); show(index - 1); }
    else if (e.key === "Home") { e.preventDefault(); show(0); }
    else if (e.key === "End") { e.preventDefault(); show(frames.length - 1); }
    // Take Escape over from the native cancel path so teardown always runs.
    else if (e.key === "Escape") { e.preventDefault(); close(); }
  });

  var touchX = null;
  var touchY = null;
  dialog.addEventListener("touchstart", function (e) {
    touchX = e.changedTouches[0].clientX;
    touchY = e.changedTouches[0].clientY;
  }, { passive: true });

  dialog.addEventListener("touchend", function (e) {
    if (touchX === null) return;
    var dx = e.changedTouches[0].clientX - touchX;
    var dy = e.changedTouches[0].clientY - touchY;
    touchX = touchY = null;
    if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy)) show(index + (dx < 0 ? 1 : -1));
  }, { passive: true });
})();

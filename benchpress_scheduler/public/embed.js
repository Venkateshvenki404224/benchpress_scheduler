/*! Benchpress Scheduler inline embed. MIT. No dependencies.
 *
 * <div data-benchpress-inline
 *      data-url="https://sched.example.com/book/e/<host>/<event>"
 *      data-name="Asha Demo" data-email="asha@example.com"
 *      data-utm-source="newsletter"></div>
 * <script async src="https://sched.example.com/assets/benchpress_scheduler/embed.js"></script>
 *
 * Forwards name, email and utm_* (data attributes win over the page URL).
 * Popup and floating button (same script, no dependency):
 * <button data-benchpress-popup data-url="..." data-label="Book a time">Book a time</button>
 * <div data-benchpress-floating data-url="..." data-label="Book a time" data-color="#0e7c66"></div>
 * Both open the booking page in a plain overlay that closes on Esc, on a click
 * outside the panel, or with the Close button. While it is open, Tab stays inside it,
 * the page behind it is inert, and on close focus goes back to the button that opened it
 * (WAI-ARIA APG modal dialog: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/). A booking posts
 * {type:'benchpress:booked', uid, start} from the frame; the script re-dispatches
 * it on the parent page as a 'benchpress:booked' window message and CustomEvent.
 *
 * Resizes on a 'benchpress:resize' message from the booking page, only when
 * the message comes from that iframe's own window and origin.
 */
(function () {
  "use strict";
  if (window.__benchpressEmbedLoaded) return;
  window.__benchpressEmbedLoaded = true;

  var SELECTOR = "[data-benchpress-inline]";
  var PATH_RE = /^\/book\/e\/[A-Za-z0-9._~\/-]+$/;
  var UTM_RE = /^utm_[a-z0-9_]{1,40}$/;
  var MIN_H = 320;
  var MAX_H = 5000;
  var frames = [];

  function pageParams() {
    var out = {};
    try {
      new URLSearchParams(window.location.search).forEach(function (v, k) {
        k = k.toLowerCase();
        if (k === "name" || k === "email" || UTM_RE.test(k)) out[k] = String(v).slice(0, 254);
      });
    } catch (e) {}
    return out;
  }

  function attrParams(el) {
    var out = {};
    ["name", "email"].forEach(function (k) {
      var v = el.getAttribute("data-" + k);
      if (v) out[k] = v.slice(0, 254);
    });
    for (var i = 0; i < el.attributes.length; i++) {
      var a = el.attributes[i];
      var m = /^data-(utm-[a-z0-9-]{1,40})$/.exec(a.name);
      if (m && a.value) out[m[1].replace(/-/g, "_")] = a.value.slice(0, 254);
    }
    return out;
  }

  function buildSrc(raw, extra) {
    var u;
    try {
      u = new URL(raw, window.location.href);
    } catch (e) {
      return null;
    }
    if (u.protocol !== "https:" && u.protocol !== "http:") return null;
    if (!PATH_RE.test(u.pathname)) return null;
    for (var k in extra) {
      if (Object.prototype.hasOwnProperty.call(extra, k)) u.searchParams.set(k, extra[k]);
    }
    return u;
  }

  function mount(el) {
    if (el.getAttribute("data-benchpress-mounted")) return;
    var params = pageParams();
    var own = attrParams(el);
    for (var k in own) params[k] = own[k];
    var u = buildSrc(el.getAttribute("data-url"), params);
    if (!u) {
      if (window.console) console.warn("Benchpress embed: data-url must be an http(s) /book/e/<path> link", el);
      return;
    }
    el.setAttribute("data-benchpress-mounted", "1");
    var f = document.createElement("iframe");
    f.src = u.toString();
    f.title = el.getAttribute("data-title") || "Book a time";
    f.loading = "lazy";
    f.setAttribute("allow", "clipboard-write");
    f.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
    f.style.cssText = "width:100%;border:0;display:block;min-height:" + MIN_H + "px;height:" + MIN_H + "px;";
    el.appendChild(f);
    frames.push({ frame: f, origin: u.origin });
  }

  var COLOR_RE = /^#[0-9a-fA-F]{3,8}$/;
  var overlay = null;

  // The page behind an open popup is made inert (https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes/inert):
  // only siblings of the overlay that were not inert already are marked, and exactly those are unmarked on close,
  // so an element the page made inert itself stays inert.
  function inertSiblings(root) {
    var marked = [];
    var kids = root.parentNode ? root.parentNode.children : [];
    for (var i = 0; i < kids.length; i++) {
      var s = kids[i];
      if (s === root || s.hasAttribute("inert")) continue;
      s.setAttribute("inert", "");
      marked.push(s);
    }
    return marked;
  }

  function closeOverlay() {
    if (!overlay) return;
    var o = overlay;
    overlay = null;
    document.removeEventListener("keydown", o.onKey, true);
    document.removeEventListener("focusin", o.onFocusIn, true);
    // inert comes off before focus returns: focus() on an inert opener does nothing.
    for (var i = 0; i < o.inerted.length; i++) o.inerted[i].removeAttribute("inert");
    if (o.root.parentNode) o.root.parentNode.removeChild(o.root);
    var back = o.opener;
    if (back && back.focus) back.focus();
  }

  // Zero-size, invisible focus stops at both ends of the overlay: Tab out of the frame's last control lands on the
  // end stop and goes back to Close; Shift+Tab from Close lands on the start stop and goes into the frame.
  function focusStop() {
    var s = document.createElement("span");
    s.tabIndex = 0;
    s.setAttribute("data-benchpress-focus-stop", "");
    s.style.cssText = "position:fixed;width:1px;height:1px;overflow:hidden;opacity:0;outline:none;pointer-events:none;";
    return s;
  }

  function openOverlay(el, opener) {
    if (overlay) return;
    var params = pageParams();
    var own = attrParams(el);
    for (var k in own) params[k] = own[k];
    var u = buildSrc(el.getAttribute("data-url"), params);
    if (!u) {
      if (window.console) console.warn("Benchpress embed: data-url must be an http(s) /book/e/<path> link", el);
      return;
    }
    var root = document.createElement("div");
    root.setAttribute("role", "dialog");
    root.setAttribute("aria-modal", "true");
    root.setAttribute("aria-label", el.getAttribute("data-title") || "Book a time");
    root.style.cssText = "position:fixed;inset:0;z-index:2147483000;background:rgba(15,23,42,.55);display:flex;align-items:center;justify-content:center;padding:16px;box-sizing:border-box;";
    var panel = document.createElement("div");
    panel.style.cssText = "position:relative;width:100%;max-width:920px;height:min(760px,100%);background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 20px 60px rgba(0,0,0,.35);";
    var close = document.createElement("button");
    close.type = "button";
    close.setAttribute("aria-label", "Close");
    close.textContent = "×";
    close.style.cssText = "position:absolute;top:6px;right:8px;z-index:1;width:36px;height:36px;border:0;border-radius:18px;background:rgba(255,255,255,.9);color:#1c2437;font:24px/1 system-ui,sans-serif;cursor:pointer;";
    var f = document.createElement("iframe");
    f.src = u.toString();
    f.title = el.getAttribute("data-title") || "Book a time";
    f.setAttribute("allow", "clipboard-write");
    f.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
    f.style.cssText = "width:100%;height:100%;border:0;display:block;";
    var startStop = focusStop();
    var endStop = focusStop();
    panel.appendChild(close);
    panel.appendChild(f);
    root.appendChild(startStop);
    root.appendChild(panel);
    root.appendChild(endStop);
    close.addEventListener("click", closeOverlay);
    root.addEventListener("mousedown", function (e) {
      if (e.target === root) closeOverlay();
    });
    startStop.addEventListener("focus", function () {
      f.focus();
    });
    endStop.addEventListener("focus", function () {
      close.focus();
    });
    // Keys typed inside the frame stay in the frame; these only see keys on this page (Close, the stops).
    function onKey(e) {
      if (e.key === "Escape" || e.key === "Esc") {
        e.stopPropagation();
        closeOverlay();
        return;
      }
      if (e.key !== "Tab") return;
      var a = document.activeElement;
      if (a === close && e.shiftKey) {
        e.preventDefault();
        f.focus();
      } else if (!root.contains(a) || a === startStop || a === endStop) {
        e.preventDefault();
        close.focus();
      }
    }
    // Focus that still reaches the page (a browser without inert, a node added while open) is sent back to Close.
    function onFocusIn(e) {
      if (overlay && !root.contains(e.target)) close.focus();
    }
    document.addEventListener("keydown", onKey, true);
    document.addEventListener("focusin", onFocusIn, true);
    document.body.appendChild(root);
    overlay = { root: root, frame: f, origin: u.origin, onKey: onKey, onFocusIn: onFocusIn, opener: opener || el, inerted: inertSiblings(root) };
    close.focus();
  }

  function mountPopup(el) {
    if (el.getAttribute("data-benchpress-mounted")) return;
    el.setAttribute("data-benchpress-mounted", "1");
    if (el.tagName !== "BUTTON" && el.tagName !== "A") el.setAttribute("role", "button");
    el.addEventListener("click", function (e) {
      e.preventDefault();
      openOverlay(el);
    });
  }

  function mountFloating(el) {
    if (el.getAttribute("data-benchpress-mounted")) return;
    el.setAttribute("data-benchpress-mounted", "1");
    var b = document.createElement("button");
    b.type = "button";
    b.textContent = el.getAttribute("data-label") || "Book a time";
    var c = el.getAttribute("data-color");
    if (!c || !COLOR_RE.test(c)) c = "#0e7c66";
    var left = el.getAttribute("data-position") === "left";
    b.style.cssText = "position:fixed;bottom:20px;" + (left ? "left" : "right") + ":20px;z-index:2147482000;border:0;border-radius:999px;padding:12px 20px;min-height:44px;background:" + c + ";color:#fff;font:600 15px/1 system-ui,sans-serif;cursor:pointer;box-shadow:0 6px 20px rgba(0,0,0,.28);";
    b.addEventListener("click", function () {
      openOverlay(el, b);
    });
    document.body.appendChild(b);
  }

  // Esc pressed inside the frame never reaches this page, so the frame posts 'benchpress:close'.
  function onClose(ev) {
    var d = ev.data;
    if (!overlay || !d || typeof d !== "object" || d.type !== "benchpress:close") return;
    if (ev.origin === overlay.origin && ev.source === overlay.frame.contentWindow) closeOverlay();
  }

  function onBooked(ev) {
    var d = ev.data;
    if (!d || typeof d !== "object" || d.type !== "benchpress:booked") return;
    var ok = overlay && ev.origin === overlay.origin && ev.source === overlay.frame.contentWindow;
    for (var i = 0; !ok && i < frames.length; i++) ok = ev.origin === frames[i].origin && ev.source === frames[i].frame.contentWindow;
    if (!ok) return;
    var detail = { uid: String(d.uid || "").slice(0, 64), start: String(d.start || "").slice(0, 40) };
    try {
      window.dispatchEvent(new CustomEvent("benchpress:booked", { detail: detail }));
    } catch (e) {}
  }

  function onMessage(ev) {
    var d = ev.data;
    if (!d || typeof d !== "object" || d.type !== "benchpress:resize") return;
    for (var i = 0; i < frames.length; i++) {
      var r = frames[i];
      if (ev.origin !== r.origin || ev.source !== r.frame.contentWindow) continue;
      var h = Number(d.height);
      if (!isFinite(h)) return;
      h = Math.max(MIN_H, Math.min(MAX_H, Math.ceil(h)));
      r.frame.style.height = h + "px";
      return;
    }
  }

  function init() {
    var list = document.querySelectorAll(SELECTOR);
    for (var i = 0; i < list.length; i++) mount(list[i]);
    var pops = document.querySelectorAll("[data-benchpress-popup]");
    for (var j = 0; j < pops.length; j++) mountPopup(pops[j]);
    var fl = document.querySelectorAll("[data-benchpress-floating]");
    for (var m = 0; m < fl.length; m++) mountFloating(fl[m]);
  }

  window.addEventListener("message", onMessage, false);
  window.addEventListener("message", onBooked, false);
  window.addEventListener("message", onClose, false);
  window.BenchpressEmbed = { init: init };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();

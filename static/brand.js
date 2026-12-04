// The studios' shared motion and art, one definition beside brand.css, copied as it is into every studio. Each says
// something: what just arrived rises into place, a gauge fills up to its value, a figure counts up to what it says, a
// line draws itself in, a stamp is set down, a thing sent flies off, and a page changes as one. All of it does nothing
// under reduced motion, and runs through the Web Animations API, CSS and the style API, so a page's CSP (no inline style)
// is never in the way. The art is found beside this file (art/), so a studio served from a folder finds it as well.

const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const EASE = "cubic-bezier(.22, 1, .36, 1)";

// What a box newly shows (a list on its tab, a job opened) rises into place, the first few one after another.
export function enter(box, { max = 12, gap = 26 } = {}) {
  if (!box || still()) return;
  [...box.children].slice(0, max).forEach((el, i) => el.animate(
    [{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }],
    { duration: 380, delay: i * gap, easing: EASE, fill: "backwards" }));
}

// Gauges (brand.css's --fill: a ring, a bar) fill from empty up to their value.
export function fill(gauges) {
  if (still()) return;
  for (const el of gauges) el.animate([{ "--fill": 0 }, { "--fill": 1 }], { duration: 900, easing: EASE });
}

// One of the studio's stickers (art/<name>.webp, drawn by ChatGPT in the studios' one style): an image that says
// nothing to a screen reader, its words being beside it. className adds brand.css's floats or pops, and the page's own.
export function art(name, className = "") {
  const img = document.createElement("img");
  img.className = `sticker ${className}`.trim();
  img.src = new URL(`art/${name}.webp`, import.meta.url).href;
  img.alt = "";
  img.decoding = "async";
  img.draggable = false;
  return img;
}

// Figures that count up to what they say (data-count, a whole number): the figure drawn is aria-hidden, its words for a
// screen reader beside it, so nothing is read halfway. At once under reduced motion.
export function count(figures) {
  for (const el of figures) {
    const to = Number(el.dataset.count);
    if (!Number.isFinite(to)) continue;
    if (still() || to <= 0) {
      el.textContent = String(to);
      continue;
    }
    const ms = 900 + Math.min(500, to * 3);
    let start = 0;
    const step = (now) => {
      start ||= now;
      const t = Math.min(1, (now - start) / ms);
      el.textContent = String(Math.round(to * (1 - (1 - t) ** 3)));
      if (t < 1 && el.isConnected) requestAnimationFrame(step);
    };
    el.textContent = "0";
    requestAnimationFrame(step);
  }
}

// Lines that draw themselves in (a hand's arrow, a path): each <path> drawn with pathLength="1", one after another.
export function draw(svgs, { delay = 0, gap = 140, duration = 900 } = {}) {
  if (still()) return;
  let at = 0;
  for (const svg of svgs) {
    for (const path of svg.querySelectorAll("path")) {
      path.animate([{ strokeDashoffset: 1 }, { strokeDashoffset: 0 }], { duration, delay: delay + at * gap, easing: EASE, fill: "backwards" });
      at += 1;
    }
  }
}

// A hand-drawn arrow, its line and its head, to sit by a note (brand.css .hand): which way it points ("left", "down",
// "right").
export function arrow(way = "left") {
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 48 30");
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("arrow", `arrow-${way}`);
  const lines = {
    left: ["M45 6C33 2 16 6 6 21", "M5 12.5L5.5 22l9.2-2.2"],
    right: ["M3 6c12-4 29 0 39 15", "M43 12.5L42.5 22l-9.2-2.2"],
    down: ["M8 3c14 1 22 9 24 23", "M24.5 20.5l7.5 6 4.5-8.6"],
  }[way];
  for (const d of lines) {
    const path = document.createElementNS(NS, "path");
    path.setAttribute("d", d);
    path.setAttribute("pathLength", "1");
    svg.append(path);
  }
  return svg;
}

// Something set down with a turn and a little bounce, as it arrives or changes (a sticker swapped, a gauge shown).
export function pop(el) {
  if (!el || still()) return;
  el.animate([{ opacity: 0, transform: "scale(.55) rotate(-14deg)" }, { opacity: 1, transform: "none" }],
    { duration: 640, easing: "cubic-bezier(.34, 1.56, .64, 1)", fill: "backwards" });
}

// A rubber stamp (brand.css .stamp) set down with a thud, as a state changes before the owner's eyes.
export function land(stamp) {
  if (!stamp || still()) return;
  stamp.classList.remove("lands");
  void stamp.offsetWidth;   // the animation runs again on a stamp already landed once
  stamp.classList.add("lands");
}

// Something sent off: the sticker flies from where it is, up and out to the right (Applied's paper plane), or to a
// place on the page (to: a queued post to Coming up in the menu), landing small there.
export function fly(from, name, to = null) {
  if (!from || still()) return;
  const box = from.getBoundingClientRect();
  if (!box.width) return;
  const plane = art(name, "flying");
  plane.style.left = `${box.left + box.width / 2 - 39}px`;
  plane.style.top = `${box.top + box.height / 2 - 33}px`;
  document.body.append(plane);
  const end = to ? to.getBoundingClientRect() : null;
  const dx = end ? end.left + end.width / 2 - (box.left + box.width / 2) : 0;
  const dy = end ? end.top + end.height / 2 - (box.top + box.height / 2) : 0;
  const run = plane.animate(end && end.width ? [
    { opacity: 0, transform: "translate(0, 14px) rotate(-8deg) scale(.6)" },
    { opacity: 1, transform: "translate(0, -36px) rotate(-4deg) scale(1)", offset: 0.22 },
    { opacity: 1, transform: `translate(${dx * 0.55}px, ${dy * 0.55 - 70}px) rotate(6deg) scale(.8)`, offset: 0.6 },
    { opacity: 0, transform: `translate(${dx}px, ${dy}px) rotate(10deg) scale(.36)` },
  ] : [
    { opacity: 0, transform: "translate(-30px, 18px) rotate(-8deg) scale(.6)" },
    { opacity: 1, transform: "translate(0, 0) rotate(-4deg) scale(1)", offset: 0.18 },
    { opacity: 1, transform: "translate(150px, -70px) rotate(6deg) scale(.95)", offset: 0.55 },
    { opacity: 0, transform: "translate(420px, -260px) rotate(14deg) scale(.55)" },
  ], { duration: 1300, easing: "cubic-bezier(.45, 0, .25, 1)" });
  run.finished.then(() => plane.remove(), () => plane.remove());
}

// A page changing as one (brand.css .view-turn): the page changes at once, so whatever is under the pointer can be pressed
// right away (the browser's view transitions swallow every press while they play), then its area rises in; where you
// are in the menu pops (brand.css). update() changes the page, and may return a promise (the new page drawn); its result
// is returned. Still under reduced motion.
export function turn(update) {
  return Promise.resolve(update()).then((result) => {
    if (!still()) {
      for (const area of document.querySelectorAll(".view-turn")) {
        area.animate([{ opacity: 0.3, transform: "translateY(12px)" }, { opacity: 1, transform: "none" }], { duration: 340, easing: EASE });
      }
    }
    return result;
  });
}

// A thing's options on a right-click (or the keyboard's menu key, or Shift+F10): a small list by the pointer of what the
// thing's own buttons do, in the same words and run by the same code, a danger (Delete) last and in red (brand.css
// .ctx-menu). options(el) gives the list for the thing pressed, el being the nearest match of selector inside root: each
// { label, run(el), danger, disabled }, or "-" for a line between; an empty list leaves the browser's own menu. So does a
// field being typed in, a link (its own menu opens it in a new tab), and words picked to copy. The list sits in the top
// layer (a popover), inside an open dialog when the thing is in one; it goes on Escape, Tab, a press elsewhere, a wheel
// turned elsewhere, a resize or the window losing focus, focus going back where it was; a page scrolling by itself (its
// pictures loading, a list drawn again) leaves it open. The arrow keys, Home and End move through it.
let opened = null;

function shut(back = true) {
  if (!opened) return;
  const { box, el, before, undo } = opened;
  opened = null;
  undo();
  el.classList.remove("ctx-on");
  box.remove();
  if (back && before && before.isConnected && typeof before.focus === "function") before.focus({ preventScroll: true });
}

export function menu(root, selector, options) {
  root.addEventListener("contextmenu", (event) => {
    const el = event.target.closest(selector);
    if (!el || !root.contains(el)) return;
    if (event.target.closest("input, textarea, select, a[href], [contenteditable]:not([contenteditable='false'])")) return;
    const picked = window.getSelection();
    if (picked && !picked.isCollapsed && String(picked).trim() && el.contains(picked.anchorNode)) return;
    const list = (options(el) || []).filter(Boolean);
    if (!list.some((o) => o !== "-")) return;
    event.preventDefault();
    const keyed = event.button !== 2;   // the menu key or Shift+F10 (no right button): by the thing, not the pointer
    const at = keyed ? el.getBoundingClientRect() : null;
    show(list, keyed ? at.left + 16 : event.clientX, keyed ? at.top + Math.min(at.height, 32) : event.clientY, el, keyed);
  });
}

function show(list, x, y, el, keyed) {
  shut(false);
  const before = document.activeElement;
  const box = document.createElement("div");
  box.className = "ctx-menu";
  box.setAttribute("role", "menu");
  box.tabIndex = -1;
  const items = [];
  for (const o of list) {
    if (o === "-") {
      if (items.length && box.lastElementChild?.tagName !== "HR") {
        const line = document.createElement("hr");
        line.setAttribute("role", "separator");
        box.append(line);
      }
      continue;
    }
    const item = document.createElement("button");
    item.type = "button";
    item.className = o.danger ? "ctx-item danger" : "ctx-item";
    item.setAttribute("role", "menuitem");
    item.tabIndex = -1;
    item.textContent = o.label;
    if (o.disabled) item.setAttribute("aria-disabled", "true");
    item.addEventListener("click", () => {
      if (o.disabled) return;
      shut();
      o.run(el);
    });
    box.append(item);
    items.push(item);
  }
  if (box.lastElementChild?.tagName === "HR") box.lastElementChild.remove();
  (el.closest("dialog[open]") || document.body).append(box);
  if (box.showPopover) {
    box.popover = "manual";
    box.showPopover();
  }
  const pad = 8;
  box.style.left = `${Math.max(pad, Math.min(x, innerWidth - box.offsetWidth - pad))}px`;
  box.style.top = `${y + box.offsetHeight + pad > innerHeight ? Math.max(pad, y - box.offsetHeight) : y}px`;
  el.classList.add("ctx-on");
  const move = (to) => items[(to + items.length) % items.length].focus();
  const keys = (event) => {
    const now = items.indexOf(document.activeElement);
    if (event.key === "Escape" || event.key === "Tab") { event.preventDefault(); shut(); }
    else if (event.key === "ArrowDown") { event.preventDefault(); move(now + 1); }
    else if (event.key === "ArrowUp") { event.preventDefault(); move(now < 0 ? -1 : now - 1); }
    else if (event.key === "Home") { event.preventDefault(); move(0); }
    else if (event.key === "End") { event.preventDefault(); move(-1); }
  };
  const away = (event) => { if (!box.contains(event.target)) shut(false); };
  const gone = () => shut(false);
  box.addEventListener("keydown", keys);
  document.addEventListener("pointerdown", away, true);
  document.addEventListener("wheel", away, { capture: true, passive: true });
  window.addEventListener("resize", gone);
  window.addEventListener("blur", gone);
  opened = { box, el, before, undo: () => {
    document.removeEventListener("pointerdown", away, true);
    document.removeEventListener("wheel", away, { capture: true });
    window.removeEventListener("resize", gone);
    window.removeEventListener("blur", gone);
  } };
  (keyed ? items[0] : box).focus({ preventScroll: true });
}

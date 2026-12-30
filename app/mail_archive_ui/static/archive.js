"use strict";

document.documentElement.classList.add("js-enhanced");
const desktop = matchMedia("(min-width: 1000px)");
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
const progress = document.querySelector("#archive-progress");
const sessionDialog = document.querySelector("#session-idle-dialog");
const parser = new DOMParser();
let navigation = null;
let readerRequest = null;
let activeTransition = null;
let retryNavigation = null;
let retryReader = null;

function parse(html) {
  return parser.parseFromString(html, "text/html");
}

function activate(root) {
  const panel = root.querySelector("[data-date-panel]");
  if (panel) {
    panel.hidden = true;
    root.querySelector("[data-toggle-dates]").hidden = false;
    root.querySelector("[data-cancel-dates]").hidden = false;
  }
  for (const image of root.querySelectorAll("[data-photo-img]")) {
    const showFallback = () => {
      const fallback = image.parentElement.querySelector(".photo-fallback");
      if (!fallback) return;
      image.hidden = true;
      fallback.hidden = false;
    };
    image.addEventListener("error", showFallback, {once: true});
    if (image.complete && image.naturalWidth === 0) showFallback();
  }
}

function focus(target, preventScroll = true) {
  if (!target) return;
  if (!target.matches("a,button,input,select,[tabindex]")) target.tabIndex = -1;
  target.focus({preventScroll});
}

function showNavigationError(url, push) {
  const box = document.querySelector("[data-nav-error]");
  if (!box) return;
  box.querySelector("[data-nav-error-text]").textContent =
    "No se pudo cargar la vista. Intenta de nuevo.";
  box.hidden = false;
  retryNavigation = {url, push};
  focus(box.querySelector("button"), false);
}

async function navigate(url, {push = true} = {}) {
  navigation?.abort();
  readerRequest?.abort();
  const controller = new AbortController();
  navigation = controller;
  const previous = document.querySelector("#archive-shell");
  previous.querySelector("[data-nav-error]").hidden = true;
  previous.querySelector("main").setAttribute("aria-busy", "true");
  const timer = setTimeout(() => {
    if (navigation === controller) progress.hidden = false;
  }, 120);

  try {
    const response = await fetch(url, {signal: controller.signal, credentials: "same-origin"});
    const type = response.headers.get("Content-Type") || "";
    if (!type.includes("text/html")) throw new Error("Formato inesperado");
    const documentResponse = parse(await response.text());
    const incoming = documentResponse.querySelector("#archive-shell");
    if (!incoming) {
      if (!response.ok) throw new Error("No se pudo cargar la vista");
      if (!controller.signal.aborted) location.assign(response.url || url);
      return;
    }
    if (controller.signal.aborted) return;

    const change = () => {
      if (controller.signal.aborted) return;
      document.querySelector("#archive-shell").replaceWith(incoming);
      document.title = documentResponse.title;
      if (push && (response.url || url) !== location.href) {
        history.pushState({}, "", response.url || url);
      }
      activate(incoming);
      window.scrollTo(0, 0);
      const target = incoming.querySelector("[data-focus-title], [data-reader-title], h1");
      focus(target || incoming.querySelector("main"));
      initialReader(incoming);
    };

    if (document.startViewTransition && !reducedMotion.matches) {
      activeTransition?.skipTransition();
      previous.querySelector("main").style.viewTransitionName = "archive-content";
      const transition = document.startViewTransition(() => {
        incoming.querySelector("main").style.viewTransitionName = "archive-content";
        change();
      });
      activeTransition = transition;
      // Al navegar rápido, Chrome cancela la transición visual anterior.
      transition.ready.catch(() => {});
      transition.finished.then(
        () => { if (activeTransition === transition) activeTransition = null; },
        () => { if (activeTransition === transition) activeTransition = null; },
      );
      await transition.updateCallbackDone;
    } else {
      change();
      if (!reducedMotion.matches) incoming.querySelector("main").classList.add("scene-enter");
    }
  } catch (error) {
    if (error.name !== "AbortError" && navigation === controller) showNavigationError(url, push);
  } finally {
    clearTimeout(timer);
    if (navigation === controller) {
      navigation = null;
      progress.hidden = true;
      previous.querySelector("main").removeAttribute("aria-busy");
    }
  }
}

function markSelected(link) {
  for (const row of link.closest(".messages").querySelectorAll("[data-mail-link]")) {
    if (row === link) row.setAttribute("aria-current", "true");
    else row.removeAttribute("aria-current");
  }
}

async function openReader(link, userInitiated) {
  const slot = link.closest("[data-archive-index]")?.querySelector("[data-reader-slot]");
  if (!slot) return;
  readerRequest?.abort();
  const controller = new AbortController();
  readerRequest = controller;
  slot.setAttribute("aria-busy", "true");
  slot.querySelector(".reader-loading")?.remove();
  let loading = null;
  const timer = setTimeout(() => {
    if (readerRequest !== controller) return;
    loading = document.createElement("div");
    loading.className = "reader-loading";
    loading.innerHTML = '<div class="reader-wait" role="status"><span class="spinner" aria-hidden="true"></span>Cargando correo…</div><div class="skeleton-line" aria-hidden="true"></div><div class="skeleton-line short" aria-hidden="true"></div>';
    slot.prepend(loading);
  }, 120);

  try {
    const response = await fetch(link.href, {signal: controller.signal, credentials: "same-origin"});
    if (!response.ok) throw new Error("Correo no disponible");
    const reader = parse(await response.text()).querySelector("[data-reader]");
    if (!reader) throw new Error("Respuesta sin lector");
    if (controller.signal.aborted || !slot.isConnected) return;
    reader.classList.add("inline-reader", "scene-enter");
    slot.replaceChildren(reader);
    markSelected(link);
    if (userInitiated) focus(reader.querySelector("[data-reader-title]"), false);
  } catch (error) {
    if (error.name === "AbortError" || !slot.isConnected || readerRequest !== controller) return;
    slot.querySelector(".reader-error")?.remove();
    const notice = document.createElement("div");
    notice.className = "reader-error";
    notice.setAttribute("role", "alert");
    notice.innerHTML = '<span>No se pudo abrir este correo.</span><button class="button" type="button" data-retry-reader>Reintentar</button>';
    slot.prepend(notice);
    retryReader = link;
    if (userInitiated) focus(notice.querySelector("button"), false);
  } finally {
    clearTimeout(timer);
    loading?.remove();
    if (readerRequest === controller) {
      readerRequest = null;
      slot.removeAttribute("aria-busy");
    }
  }
}

function initialReader(root) {
  const initial = root.querySelector("[data-mail-link]");
  if (desktop.matches && initial && !root.querySelector("[data-reader-slot] [data-reader]")) {
    openReader(initial, false);
  }
}

function setDatePanel(form, open) {
  const panel = form.querySelector("[data-date-panel]");
  const toggle = form.querySelector("[data-toggle-dates]");
  panel.hidden = !open;
  toggle.setAttribute("aria-expanded", String(open));
  if (open) focus(form.elements.date_from);
  else focus(toggle);
}

function validateDates(form) {
  const start = form.elements.date_from;
  const end = form.elements.date_to;
  if (!start || !end || !form.querySelector("[data-date-panel]")) return true;
  const error = form.querySelector("#date-error");
  const invalid = Boolean(start.value && end.value && start.value > end.value);
  error.hidden = !invalid;
  if (invalid) {
    error.textContent = "La fecha Hasta debe ser igual o posterior a Desde.";
    end.setAttribute("aria-invalid", "true");
    if (form.querySelector("[data-date-panel]").hidden) setDatePanel(form, true);
    focus(end);
  } else end.removeAttribute("aria-invalid");
  return !invalid;
}

document.addEventListener("click", event => {
  if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
      event.shiftKey || event.altKey) return;

  const control = event.target.closest("button");
  if (control?.matches("[data-toggle-dates], [data-cancel-dates]")) {
    const form = control.form;
    if (control.matches("[data-cancel-dates]")) {
      form.elements.date_from.value = form.elements.date_from.defaultValue;
      form.elements.date_to.value = form.elements.date_to.defaultValue;
      validateDates(form);
      setDatePanel(form, false);
    } else setDatePanel(form, form.querySelector("[data-date-panel]").hidden);
    return;
  }
  if (control?.matches("[data-retry-navigation]") && retryNavigation) {
    navigate(retryNavigation.url, {push: retryNavigation.push});
    return;
  }
  if (control?.matches("[data-retry-reader]") && retryReader?.isConnected) {
    openReader(retryReader, true);
    return;
  }
  if (control?.matches("[data-close-profile-dialog]")) {
    control.closest("dialog").close();
    return;
  }
  if (control?.matches("[data-stay-session]")) {
    renewSession();
    return;
  }

  const link = event.target.closest("a[data-ui-nav]");
  if (!link || link.origin !== location.origin || link.hasAttribute("download") ||
      (link.target && link.target !== "_self")) return;
  event.preventDefault();
  if (link.matches("[data-mail-link]") && desktop.matches) openReader(link, true);
  else navigate(link.href);
});

document.addEventListener("submit", event => {
  const form = event.target;
  if (form.matches("[data-confirm-profile]")) {
    const dialog = document.querySelector("#profile-deactivate-dialog");
    if (dialog?.showModal) {
      event.preventDefault();
      dialog.querySelector("[data-profile-name]").textContent =
        form.closest(".manager-profile").querySelector(".manager-profile-name").textContent;
      dialog.querySelector("[name=target]").value = form.elements.target.value;
      dialog.showModal();
    }
    return;
  }
  if (!form.matches("[data-ui-form]")) return;
  event.preventDefault();
  if (!validateDates(form)) return;
  const url = new URL(form.action);
  const params = new URLSearchParams([...new FormData(form)].filter(([, value]) => value));
  url.search = params.toString();
  navigate(url.href);
});

document.addEventListener("change", event => {
  const select = event.target;
  if (select.matches("[data-autosubmit] select")) select.form.requestSubmit();
});

document.addEventListener("keydown", event => {
  const datePanel = document.querySelector("[data-date-panel]:not([hidden])");
  if (event.key === "Escape" && datePanel) {
    event.preventDefault();
    datePanel.querySelector("[data-cancel-dates]").click();
    return;
  }
  const viewer = document.querySelector("[data-photo-view]");
  if (!viewer || event.altKey || event.metaKey || event.ctrlKey ||
      event.target.closest("input, select, textarea, [contenteditable]")) return;
  const selectors = {
    Escape: "[data-back-gallery]",
    ArrowLeft: "[data-previous-photo]",
    ArrowRight: "[data-next-photo]",
  };
  if (!selectors[event.key]) return;
  const action = viewer.querySelector(selectors[event.key]);
  if (action) {
    event.preventDefault();
    navigate(action.href);
  }
});

window.addEventListener("popstate", () => navigate(location.href, {push: false}));
desktop.addEventListener("change", () => initialReader(document));
activate(document);
initialReader(document);

const idleLimit = 5 * 60 * 1000;
const idleGrace = 60 * 1000;
let lastActivity = Date.now() - Number(document.body.dataset.sessionIdleAge || 0) * 1000;
let lastHeartbeat = Date.now();
let idleTimer;
let graceTimer;

function scheduleIdlePrompt() {
  clearTimeout(idleTimer);
  idleTimer = setTimeout(() => {
    if (sessionDialog?.open) return;
    sessionDialog.showModal();
    graceTimer = setTimeout(() => location.assign(document.body.dataset.profilePickerUrl), idleGrace);
  }, Math.max(0, idleLimit - (Date.now() - lastActivity)));
}

async function touchSession() {
  const response = await fetch(document.body.dataset.sessionTouchUrl, {
    method: "POST",
    credentials: "same-origin",
    body: new URLSearchParams({csrf: document.body.dataset.sessionCsrf}),
  });
  if (response.status === 401) location.assign(document.body.dataset.profilePickerUrl);
  return response.ok;
}

async function renewSession() {
  const button = sessionDialog.querySelector("[data-stay-session]");
  const error = sessionDialog.querySelector(".session-dialog-error");
  button.disabled = true;
  error.hidden = true;
  try {
    if (!await touchSession()) throw new Error("Sesión no renovada");
    clearTimeout(graceTimer);
    sessionDialog.close();
    lastActivity = lastHeartbeat = Date.now();
    scheduleIdlePrompt();
  } catch {
    error.hidden = false;
  } finally {
    button.disabled = false;
  }
}

function recordActivity() {
  if (sessionDialog?.open) return;
  lastActivity = Date.now();
  scheduleIdlePrompt();
  if (lastActivity - lastHeartbeat < 30 * 1000) return;
  lastHeartbeat = lastActivity;
  touchSession().catch(() => {});
}

document.addEventListener("pointerdown", recordActivity, {passive: true});
document.addEventListener("keydown", recordActivity);
document.addEventListener("wheel", recordActivity, {passive: true});
document.addEventListener("touchstart", recordActivity, {passive: true});
document.addEventListener("pointerdown", event => {
  for (const menu of document.querySelectorAll("[data-account-menu][open]")) {
    if (!menu.contains(event.target)) menu.open = false;
  }
});
scheduleIdlePrompt();

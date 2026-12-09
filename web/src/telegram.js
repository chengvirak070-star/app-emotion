// Telegram Mini App integration. Everything here is a no-op in a normal browser.
// SDK docs: https://core.telegram.org/bots/webapps

export const tg = window.Telegram?.WebApp;
export const inTelegram = Boolean(tg && tg.initData);
export const initData = inTelegram ? tg.initData : "";

export function initTelegram() {
  if (!inTelegram) return;
  tg.ready();
  tg.expand();
  document.body.classList.add("tg");
  applyTheme();
  tg.onEvent("themeChanged", applyTheme);
}

// Use Telegram's colours so the app looks native in light and dark mode.
function applyTheme() {
  const p = tg.themeParams || {};
  const root = document.documentElement.style;
  const set = (v, c) => c && root.setProperty(v, c);
  set("--bg", p.secondary_bg_color || p.bg_color);
  set("--card", p.bg_color);
  set("--text", p.text_color);
  set("--muted", p.hint_color);
  set("--primary", p.button_color);
  set("--primary-text", p.button_text_color);
  set("--line", p.section_separator_color || "rgba(128,128,128,.25)");
  document.documentElement.dataset.scheme = tg.colorScheme;
}

export function haptic(kind = "light") {
  try {
    if (kind === "success" || kind === "warning" || kind === "error") tg?.HapticFeedback?.notificationOccurred(kind);
    else tg?.HapticFeedback?.impactOccurred(kind);
  } catch {
    /* older Telegram versions */
  }
}

// <a download> does not work inside Telegram's in-app browser: open the file in the real browser instead.
export function openDownload(url, event) {
  if (!inTelegram) return;
  event?.preventDefault();
  tg.openLink(new URL(url, window.location.origin).href);
}

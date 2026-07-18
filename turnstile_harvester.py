"""Turnstile Harvester 1

Standalone Cloudflare Turnstile token harvest helpers.

2026-07-18: 从 grok-regkit 抽离 page_is_cloudflare_challenge /
wait_cloudflare_passthrough / getTurnstileToken，改成可注入 page 的独立模块。
"""
from __future__ import annotations

import time
from typing import Any, Callable, Optional

LogFn = Callable[[str], None]


def _log(log: Optional[LogFn], msg: str) -> None:
    if log:
        try:
            log(msg)
        except Exception:
            pass


def raise_if_cancelled(cancel_callback: Optional[Callable[[], bool]] = None) -> None:
    if cancel_callback and cancel_callback():
        raise Exception("cancelled")


def page_is_cloudflare_challenge(page_obj: Any = None) -> bool:
    """Detect Cloudflare interstitial / challenge page."""
    if page_obj is None:
        return False
    try:
        url = str(getattr(page_obj, "url", "") or "")
    except Exception:
        url = ""
    try:
        title = str(getattr(page_obj, "title", "") or "")
    except Exception:
        title = ""
    try:
        body = page_obj.run_js(
            "return String((document.body && (document.body.innerText || document.body.textContent)) || '').slice(0, 500);"
        )
        body = str(body or "")
    except Exception:
        body = ""
    blob = f"{url} {title} {body}".lower()
    markers = [
        "just a moment",
        "attention required",
        "checking your browser",
        "cf-browser-verification",
        "enable javascript and cookies",
        "cloudflare",
        "turnstile",
    ]
    # Avoid false positive on normal pages that merely mention cloudflare in footer scripts.
    if "sign-up" in blob or "sign-in" in blob:
        hard = [
            "just a moment",
            "attention required",
            "checking your browser",
            "cf-browser-verification",
        ]
        return any(m in blob for m in hard)
    return any(m in blob for m in markers)


def wait_cloudflare_passthrough(
    page: Any,
    timeout: float = 45,
    log: Optional[LogFn] = None,
    cancel_callback: Optional[Callable[[], bool]] = None,
) -> bool:
    """Wait until Cloudflare interstitial is gone."""
    deadline = time.time() + max(5.0, float(timeout))
    while time.time() < deadline:
        raise_if_cancelled(cancel_callback)
        if not page_is_cloudflare_challenge(page):
            _log(log, "[*] Cloudflare challenge not present / passed")
            return True
        _log(log, "[*] waiting Cloudflare passthrough…")
        time.sleep(0.8)
    _log(log, "[!] Cloudflare passthrough timeout")
    return False


def get_turnstile_token(
    page: Any,
    log: Optional[LogFn] = None,
    cancel_callback: Optional[Callable[[], bool]] = None,
    max_rounds: int = 20,
    sleep_s: float = 0.5,
) -> str:
    """Read a live Turnstile token from the current page context.

    Strategy:
    1) reset widget if possible
    2) read input[name=cf-turnstile-response]
    3) fallback window.turnstile.getResponse()
    4) try shadow-root iframe focus / click once
    """
    if page is None:
        raise Exception("page is None; open target site first")

    try:
        page.run_js(
            "try { if (window.turnstile && typeof turnstile.reset === 'function') turnstile.reset(); } catch(e) {}"
        )
    except Exception:
        pass

    for i in range(max(1, int(max_rounds))):
        raise_if_cancelled(cancel_callback)
        try:
            token = page.run_js(
                """
try {
  const byInput = String((document.querySelector('input[name="cf-turnstile-response"]') || {}).value || '').trim();
  if (byInput) return byInput;
  if (window.turnstile && typeof turnstile.getResponse === 'function') {
    return String(turnstile.getResponse() || '').trim();
  }
  return '';
} catch(e) { return ''; }
"""
            )
            token = str(token or "").strip()
            if len(token) >= 80:
                _log(log, f"[*] Turnstile 已通过，token长度={len(token)}")
                return token
        except Exception as exc:
            _log(log, f"[Debug] Turnstile js read fail: {exc}")

        # Best-effort interaction with widget wrapper / iframe
        try:
            challenge_input = page.ele("@name=cf-turnstile-response")
            if challenge_input:
                wrapper = challenge_input.parent()
                iframe = None
                try:
                    iframe = wrapper.shadow_root.ele("tag:iframe")
                except Exception:
                    iframe = None
                if iframe is not None:
                    try:
                        iframe.click()
                    except Exception:
                        pass
        except Exception:
            pass

        # If still stuck after several rounds, try reset again.
        if i in (5, 10, 15):
            try:
                page.run_js(
                    "try { if (window.turnstile && typeof turnstile.reset === 'function') turnstile.reset(); } catch(e) {}"
                )
                _log(log, "[*] Turnstile reset retry")
            except Exception:
                pass
        time.sleep(sleep_s)

    raise Exception("Turnstile 获取 token 失败")


def inject_turnstile_value(page: Any, token: str) -> bool:
    """Write token into cf-turnstile-response input for UI fallback submits."""
    token = str(token or "").strip()
    if not token or page is None:
        return False
    try:
        ok = page.run_js(
            """
const token = String(arguments[0] || '');
const input = document.querySelector('input[name="cf-turnstile-response"]');
if (!input) return false;
const proto = HTMLInputElement.prototype;
const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
if (setter) setter.call(input, token); else input.value = token;
input.dispatchEvent(new Event('input', {bubbles:true}));
input.dispatchEvent(new Event('change', {bubbles:true}));
return String(input.value||'').length >= 80;
""",
            token,
        )
        return bool(ok)
    except Exception:
        return False

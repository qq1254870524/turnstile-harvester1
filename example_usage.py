"""Example: harvest Turnstile token from an already-open page.

Replace open_page() with your browser automation (DrissionPage/Playwright/CDP).
"""

from turnstile_harvester import (
    get_turnstile_token,
    inject_turnstile_value,
    wait_cloudflare_passthrough,
)


def open_page():
    raise SystemExit("Wire your browser page object here")


def main():
    page = open_page()
    wait_cloudflare_passthrough(page, timeout=45, log=print)
    token = get_turnstile_token(page, log=print)
    print("token_len=", len(token))
    inject_turnstile_value(page, token)


if __name__ == "__main__":
    main()

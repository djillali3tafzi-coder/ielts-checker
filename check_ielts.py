import json
import os
import sys
import urllib.request
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

URL = "https://ieltsregistration.britishcouncil.org/ors/find-test"
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()


def send_telegram(message: str) -> None:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is not set; skipping alert.")
        return
    api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = json.dumps(
        {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "disable_web_page_preview": False,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        print(f"Telegram response: {resp.status}")


def check_availability() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            ),
            locale="en-GB",
        )
        page = context.new_page()
        page.set_default_timeout(20000)

        try:
            print(f"Opening {URL}...")
            page.goto(URL, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)

            for label in ["Accept all cookies", "Accept All", "Accept"]:
                btn = page.get_by_role("button", name=label)
                if btn.count() > 0 and btn.first.is_visible():
                    btn.first.click()
                    page.wait_for_timeout(1000)
                    break

            if page.locator("select").count() > 0:
                for i in range(page.locator("select").count()):
                    sel = page.locator("select").nth(i)
                    options = sel.locator("option").all_inner_texts()
                    if any("Algeria" in opt for opt in options):
                        algeria_opt = next(o for o in options if "Algeria" in o)
                        sel.select_option(label=algeria_opt)
                        print(f"Selected country: {algeria_opt}")
                        page.wait_for_timeout(2000)
                        break

            academic_btn = page.get_by_text("IELTS Academic", exact=False)
            if academic_btn.count() > 0 and academic_btn.first.is_visible():
                academic_btn.first.click()
                page.wait_for_timeout(2000)

            for btn_text in ["Search", "Find a test", "Continue", "Next"]:
                btn = page.get_by_role("button", name=btn_text)
                if btn.count() > 0 and btn.first.is_visible() and btn.first.is_enabled():
                    btn.first.click()
                    page.wait_for_timeout(3000)
                    break

            body_text = page.inner_text("body")
            lower_text = body_text.lower()

            no_tests_markers = [
                "we can't find any tests in this country",
                "we can’t find any tests in this country",
                "no tests available",
                "no test dates available",
            ]

            if any(marker in lower_text for marker in no_tests_markers):
                print("Result: No standard IELTS Academic tests available in Algeria.")
                return

            positive_markers = ["algiers", "book", "choose date", "select", "dzd"]
            if any(marker in lower_text for marker in positive_markers):
                snippet = " ".join(body_text.split())[:400]
                print(f"SLOTS DETECTED! Snippet: {snippet}")
                send_telegram(
                    f"🚨 IELTS Academic RDV Found (Algeria / Algiers)!\n\n"
                    f"Book now: {URL}\n\n"
                    f"Preview: {snippet}"
                )
            else:
                print("Page loaded, but availability state was unclear. No alert sent.")

        except PlaywrightTimeout as e:
            print(f"Timeout while checking page: {e}", file=sys.stderr)
            sys.exit(1)
        finally:
            browser.close()


if __name__ == "__main__":
    check_availability()

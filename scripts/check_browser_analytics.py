"""Check guest page telemetry without collecting payloads or user identifiers."""
import argparse
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("--expect", choices=["on", "off"])
    parser.add_argument("--browser")
    args = parser.parse_args()
    mismatch = False
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path=args.browser)
        for route in ("/", "/register", "/privacy"):
            page = browser.new_page()
            observed = set()

            def inspect(request):
                url = urlsplit(request.url)
                if url.hostname == "static.cloudflareinsights.com":
                    observed.add("script")
                if url.path.rstrip("/") == "/cdn-cgi/rum" and request.method == "POST":
                    observed.add("report")

            page.on("request", inspect)
            response = page.goto(args.origin.rstrip("/") + route)
            if not response or not response.ok:
                raise RuntimeError(f"Could not check {route}")
            page.wait_for_timeout(2500)
            print(route, sorted(observed))
            if args.expect:
                mismatch |= bool(observed) != (args.expect == "on")
            page.close()
        browser.close()
    return int(mismatch)


if __name__ == "__main__":
    raise SystemExit(main())

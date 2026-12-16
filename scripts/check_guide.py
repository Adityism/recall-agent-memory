"""Verify that a single downloaded page can replay the recorded cases offline."""

import argparse
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument(
        "--pdf",
        action="store_true",
        help="Print the illustrated guide to docs/Guide.pdf",
    )
    cli.add_argument("--captures", type=Path)
    args = cli.parse_args()
    html = Path("START_HERE.html").read_text(encoding="utf8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        context = browser.new_context(
            offline=True, viewport={"width": 1390, "height": 910}
        )
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        network = []
        page.on(
            "request",
            lambda req: (
                network.append(req.url[:99])
                if req.url.startswith(("http:", "https:"))
                else None
            ),
        )
        page.set_default_timeout(5000)
        page.set_content(html)
        page.evaluate("document.fonts.ready")
        expect(page.locator(".tour h1")).to_contain_text("Who approves spending")
        assert page.evaluate(
            "Array.from(document.images).every(i=>i.complete&&i.naturalWidth>0)"
        )

        def shot(name):
            if args.captures:
                args.captures.mkdir(exist_ok=True, parents=True)
                page.screenshot(
                    path=str(args.captures / (name + ".png")), full_page=True
                )

        shot("overview")
        page.emulate_media(media="print")
        clearance = page.evaluate(
            """Array.from(document.querySelectorAll('.page-foot'),f=>f.getBoundingClientRect().top-f.previousElementSibling.getBoundingClientRect().bottom)"""
        )
        print("Clearance above each footer", clearance)
        assert len(clearance) == 8 and min(clearance) > 5
        if args.pdf:
            page.pdf(
                path="docs/Guide.pdf", print_background=True, prefer_css_page_size=True
            )
        page.emulate_media(media="screen")
        page.get_by_role("button", name="Enlarge screenshot").click()
        expect(page.locator("dialog")).to_be_visible()
        page.keyboard.press("Escape")
        for i in range(5):
            page.get_by_role("button", name="Next step").click()
        page.get_by_role("button", name="Explore cases").last.click()
        expect(page.locator(".duo")).to_contain_text("Failed checks")
        options = page.locator(".controls select").nth(1).locator("option")
        assert options.count() == 96
        for case in ("scope-fallback-1", "guardrail-resume-1", "temporal-compare-1"):
            page.locator(".controls select").nth(1).select_option(case)
            expect(page.locator(".duo .card")).to_have_count(2)
        page.get_by_label("Failures only").check()
        assert options.count() == 18
        page.locator(".trace .link").first.evaluate(
            'el=>el.closest("details").open=true'
        )
        page.locator(".trace .link").first.click()
        expect(page.locator("dialog")).to_be_visible()
        page.keyboard.press("Escape")
        page.get_by_role("button", name="Research").click()
        expect(page.locator(".tour h1")).to_contain_text("Research and next steps")
        for w in (320, 390, 820, 1280):
            page.set_viewport_size({"width": w, "height": 840})
            for tab in ("Run locally", "Walkthrough", "Explore cases", "Research"):
                page.get_by_role("button", name=tab, exact=True).first.click()
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth+1"
                ), (tab, w)
                if w == 390 and tab == "Walkthrough":
                    shot("phone")
        assert not network, network
        assert not errors, errors
        print(
            "Offline tour, 96-case selector, failure filter, source dialog and four widths passed with zero HTTP requests."
        )
        browser.close()


if __name__ == "__main__":
    main()

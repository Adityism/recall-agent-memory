"""Exercise a disposable, explicitly seeded server through Chromium."""

import argparse
import os
import shutil
from pathlib import Path
from playwright.sync_api import expect, sync_playwright


def run(url, artifacts):
    with sync_playwright() as driver:
        b = driver.chromium.launch(executable_path=shutil.which("chromium"))
        p = b.new_page(viewport={"width": 1366, "height": 850})
        errors = []
        p.on("pageerror", lambda exc: errors.append(str(exc)))
        p.set_default_timeout(5500)

        def click(name):
            p.get_by_role("button", name=name, exact=True).first.click()

        def shot(label):
            if artifacts:
                artifacts.mkdir(parents=True, exist_ok=True)
                p.screenshot(path=str(artifacts / (label + ".png")))

        optimistic_checked = False

        def send(text):
            nonlocal optimistic_checked
            box = p.get_by_role("textbox", name="Message")
            box.fill(text)
            if not optimistic_checked:
                held = []
                pattern = "**/api/sessions/*/messages"
                p.route(pattern, lambda route: held.append(route))
                with p.expect_request(pattern):
                    click("Send message")
                expect(box).to_have_value("")
                expect(p.locator(".pending-turn .question")).to_contain_text(text)
                assert len(held) == 1
                held[0].continue_()
                p.unroute(pattern)
                optimistic_checked = True
            else:
                click("Send message")
            expect(box).to_have_value("")
            expect(p.locator(".pending-turn")).to_have_count(0)

        def fresh():
            click("New chat")
            expect(p.locator(".welcome")).to_be_visible()

        p.goto(url)
        shot("login")
        p.locator("input[name=key]").fill(os.environ["MEMORY_KEY"])
        click("Sign in")
        expect(p.locator(".reply")).to_contain_text("Maya")
        expect(p.locator(".reply")).to_contain_text("Ravi")
        shot("desktop")
        click("Quick guide")
        expect(p.get_by_role("dialog")).to_contain_text("Northstar Labs")
        shot("guide")
        p.get_by_role("dialog").get_by_text("Try finance").click()
        box = p.get_by_role("textbox", name="Message")
        expect(box).to_be_focused()
        expect(box).to_have_value("Who approves spend?")
        expect(p.get_by_label("Workflow", exact=True)).to_have_value("finance")
        p.get_by_label("Workflow", exact=True).select_option("general")
        box.fill("")
        click("Check a conflict")
        expect(box).to_have_value("Who approves access?")
        box.fill("")
        click("Memory 2")
        expect(p.locator(".memory")).to_have_count(2)
        shot("memory")
        click("Chat")
        click("Citation 1")
        expect(p.locator("blockquote")).to_contain_text("Ravi")
        shot("evidence")
        click("Close")
        click("Compare")
        expect(p.locator(".notice")).to_contain_text("spend-forward")
        shot("comparison")
        p.locator(".citation-links button").first.click()
        expect(p.locator("blockquote")).to_contain_text("Ravi")
        p.keyboard.press("Escape")
        p.get_by_label("Comparison system").select_option("B3")
        expect(p.locator(".duo")).to_contain_text("Choose a system")
        click("Compare")
        expect(p.locator(".duo")).to_contain_text("B3 · Agentic RAG")
        click("Benchmark")
        expect(p.locator(".benchmark .duo")).to_contain_text("Failed checks")
        p.get_by_label("Failures only").check()
        shot("benchmark")
        p.locator(".citation-links button").first.click()
        expect(p.locator("dialog")).to_contain_text("Signed policy")
        click("Close")
        p.locator(".benchmark .trace details").nth(1).locator("summary").click()
        p.locator(".benchmark .trace .link").first.click()
        expect(p.locator("dialog")).to_be_visible()
        click("Close")
        click("Sources")
        expect(p.locator(".timeline")).to_have_count(3)
        shot("sources")
        p.locator(".timeline button").first.click()
        expect(p.locator("dialog")).to_contain_text("Forwarded copy")
        click("Close")
        fresh()
        shot("welcome")
        p.get_by_text("Check a conflict", exact=True).click()
        box.press("Enter")
        expect(p.locator(".reply")).to_contain_text("Two authoritative")
        click("Find a correction")
        box.press("Enter")
        expect(p.locator(".reply").last).to_contain_text("Ada")
        send("Who approves hiring as of February 20?")
        expect(p.locator(".reply").last).to_contain_text("Jon")
        send("Who approves travel on 2025-12-31?")
        expect(p.locator(".reply").last).to_contain_text("couldn’t verify")
        fresh()
        send("Use three bullets by default.")
        fresh()
        send("Give me detailed answers for finance reviews.")
        fresh()
        send("Who approves spend now? Who approved it on February 20?")
        expect(p.locator(".reply li")).to_have_count(3)
        send(
            "Who approves spend now and on February 20? Just this time use a paragraph."
        )
        expect(p.locator(".reply").last.locator(".cite")).to_have_count(2)
        expect(p.locator(".reply").last.locator("li")).to_have_count(0)
        send("Who approves spend?")
        expect(p.locator(".reply").last.locator("li")).to_have_count(3)
        fresh()
        p.get_by_label("Workflow", exact=True).select_option("finance")
        send("Who approves spend?")
        expect(p.locator(".reply")).to_contain_text("recorded on")
        click("Memory 2")
        p.locator(".memory").filter(has_text="Three bullets").get_by_text(
            "Edit"
        ).first.click()
        p.get_by_label("Response style").select_option("Concise")
        click("Save changes")
        expect(p.locator(".memory").first).to_contain_text("Concise")
        fresh()
        send("Who approves travel?")
        expect(p.locator(".reply")).to_contain_text("— Elena")
        fresh()
        click("Run settings")
        p.get_by_label("Tool simulation").select_option("pause")
        click("Done")
        send("Who approves travel?")
        shot("paused")
        click("Resume run")
        expect(p.locator(".reply")).to_contain_text("Elena")
        expect(p.locator(".trace")).to_contain_text("Transient error")
        shot("recovered")
        click("Memory 2")
        p.locator(".memory").filter(has_text="Concise").first.get_by_text(
            "Delete"
        ).click()
        click("Delete preference")
        expect(p.locator(".memory").filter(has_text="Concise")).to_have_count(0)
        expect(p.locator(".memory").filter(has_text="Active")).to_have_count(1)
        fresh()
        send("Who approves spend?")
        expect(p.locator(".reply")).to_contain_text("Ravi approves")
        expect(p.locator(".reply li")).to_have_count(0)
        for w in (1280, 1024, 810, 390, 320):
            p.set_viewport_size({"width": w, "height": 844})
            p.wait_for_timeout(150)
            assert p.evaluate("document.body.scrollWidth<=innerWidth")
            assert p.evaluate(
                "document.querySelector('.scroll').scrollWidth<=document.querySelector('.scroll').clientWidth+1"
            )
            if w == 390:
                shot("mobile")
                click("View trace")
                expect(p.locator(".inspector")).to_be_visible()
                click("Close inspector")
        click("Quick guide")
        expect(p.get_by_role("dialog")).to_be_visible()
        p.keyboard.press("Escape")
        for title in ("Memory 1", "Sources", "Compare runs", "Benchmark", "Chat"):
            click("Open navigation")
            click(title)
            if title == "Benchmark":
                expect(p.locator(".benchmark .duo")).to_be_visible()
            if title == "Compare runs":
                expect(p.locator(".compare h1")).to_be_visible()
            assert p.evaluate(
                "Array.from(document.querySelectorAll('.scroll, .page, .chat, .workspace, .card')).every(e=>e.scrollWidth<=e.clientWidth+1)"
            ), title
        click("Open navigation")
        click("Sign out")
        expect(p.locator("input[name=key]")).to_be_visible()
        assert not errors, errors
        b.close()
        print("Browser journeys and five viewport checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--disposable-url", required=True)
    parser.add_argument("--screens", type=Path)
    args = parser.parse_args()
    run(args.disposable_url, args.screens)

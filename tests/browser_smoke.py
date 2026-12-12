"""Run against a fresh local development database after npm run build.
Use the same DATABASE_URL, PUBLIC_BASE_URL (if overridden) and Python environment as FastAPI, then run
AURAA_TEST_URL=http://127.0.0.1:8000 python tests/browser_smoke.py.
Requires Playwright, Chromium and pdftotext. Optional SCREENSHOT_DIR and CHROMIUM_PATH.
"""
import os
from pathlib import Path
import subprocess
import secrets
import sys
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


def run():
    base = os.environ["AURAA_TEST_URL"]
    if urlparse(base).hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Use a disposable local development database.")
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        client = browser.new_page(base_url=base, viewport={"width": 1360, "height": 920})
        admin = browser.new_page(base_url=base, viewport={"width": 1360, "height": 920})
        def check_response(response):
            path = urlparse(response.url).path
            expected = {
                ("/api/auth/me", 401),
                ("/api/auth/login", 400),
                ("/api/auth/login", 401),
                ("/api/proposals/preview", 503),
            }
            if response.status < 400 or (path, response.status) in expected:
                return
            if path.endswith("/pdf") and response.status == 401:
                return
            if path.endswith("/submit") and response.status == 422:
                return
            errors.append(f"{response.status} {path}")

        for page in (client, admin):
            page.on("response", check_response)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error"
                    and not msg.text.startswith("Failed to load resource:") else None)
        accounts = []
        for role, name in (("client", "Asha Rao"), ("admin", "Maya Roy")):
            email = f"{role}@example.org"
            password = secrets.token_urlsafe(20)
            result = subprocess.check_output([
                sys.executable, "-m", "backend.cli", "invite", "--role", role,
                "--email", email, "--name", name,
            ], text=True)
            invite_url = result.splitlines()[-1].strip()
            assert urlparse(invite_url).netloc == urlparse(base).netloc, "Invite points to the wrong frontend"
            admin.goto(invite_url)
            admin.get_by_label("Create password", exact=False).fill(password)
            admin.get_by_label("Confirm password").fill(password)
            admin.get_by_role("button", name="Activate account").click()
            expect(admin.get_by_text("Account activated", exact=True)).to_be_visible()
            accounts.append({"email": email, "password": password, "role": role})


        def login(page, role, entry):
            account = next(row for row in accounts if row["role"] == role)
            page.get_by_role("button", name=entry, exact=True).click()
            page.get_by_label("Email", exact=True).fill(account["email"])
            page.get_by_label("Password", exact=True).fill(account["password"])
            page.get_by_role("button", name="Sign in", exact=True).click()
            page.wait_for_url("**/admin" if role == "admin" else "**/portal")

        def capture(page, name):
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
            directory = os.getenv("SCREENSHOT_DIR")
            if directory:
                dest = Path(directory)
                dest.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=dest / f"{name}.png")

        client.goto("/")
        expect(client.get_by_role("heading", name="How proposals work")).to_be_visible()
        capture(client, "landing")
        client.get_by_role("button", name="See workspace").click()
        expect(client.get_by_role("dialog")).to_be_visible()
        client.get_by_role("dialog").locator("img").evaluate("img => img.decode()")
        client.keyboard.press("Escape")
        expect(client.get_by_role("button", name="See workspace")).to_be_focused()
        client.set_viewport_size({"width": 360, "height": 800})
        capture(client, "landing-mobile")
        client.get_by_role("button", name="Open proposal studio").click()
        expect(client.get_by_label("Password", exact=True)).to_be_visible()
        client.set_viewport_size({"width": 1360, "height": 920})
        client.goto("/portal")
        expect(client.get_by_role("heading", name="Sign in")).to_be_visible()
        capture(client, "sign-in")
        client.get_by_label("Email", exact=True).fill("invalid@example.com")
        client.get_by_label("Password", exact=True).fill("invalid")
        client.get_by_role("button", name="Sign in", exact=True).click()
        expect(client.get_by_role("alert")).to_have_text("Invalid email or password.")
        login(client, "client", "Admin")
        expect(client.get_by_text("Your saved proposals will appear", exact=False)).to_be_visible()
        client.goto("/admin")
        expect(client.get_by_text("Access denied", exact=True)).to_be_visible()
        client.get_by_role("button", name="Back to my proposals").click()
        client.reload()
        client.get_by_label("Client / business name").fill("Coastline Studio")
        client.locator("#aa-service").select_option("social-media-management")

        for mode, budget, total, difference in [
            ("fit_to_budget", "7000", "₹7,000", "₹0 left"),
            ("fit_to_budget", "10000", "₹9,000", "₹1,000 left"),
            ("standard", "10000", "₹14,000", "₹4,000 over"),
            ("standard", "15000", "₹14,000", "₹1,000 left"),
            ("fit_to_budget", "15000", "₹14,000", "₹1,000 left"),
        ]:
            client.locator(f'input[value="{mode}"]').locator("..").click()
            client.locator("#aa-budget").fill(budget)
            client.get_by_role("button", name="Generate preview").click()
            expect(client.locator(".aa-quote-value strong")).to_have_text(total)
            expect(client.locator(".aa-quote-value small")).to_contain_text(difference)
        client.get_by_role("button", name="Increase Social media posts quantity").click()
        expect(client.locator(".aa-quote-value strong")).to_have_text("₹15,000")
        client.locator("#aa-objective").fill("Promote the new collection.")
        client.get_by_role("button", name="Generate preview").click()
        expect(client.locator(".aa-quote-value strong")).to_have_text("₹15,000")
        client.get_by_label("Client / business name").fill("Scope retention check")
        client.get_by_role("button", name="Save draft").click()
        expect(client.get_by_text("Draft saved.", exact=True)).to_be_visible()
        expect(client.locator(".aa-quote-value strong")).to_have_text("₹15,000")
        client.get_by_role("button", name="Reset to suggested package").click()
        expect(client.locator(".aa-quote-value strong")).to_have_text("₹14,000")
        # Hold a real preview response, then exercise the recoverable API error state.
        pending = []
        client.route("**/api/proposals/preview", lambda route: pending.append(route))
        client.get_by_role("button", name="Generate preview").click()
        expect(client.get_by_text("Generating proposal estimate…")).to_be_visible()
        client.wait_for_timeout(50)
        pending.pop().fulfill(status=503, json={"detail": "Rates temporarily unavailable"})
        expect(client.get_by_role("alert")).to_contain_text("Rates temporarily unavailable")
        client.unroute("**/api/proposals/preview")
        client.get_by_role("button", name="Generate preview").click()
        expect(client.locator(".aa-quote-value strong")).to_have_text("₹14,000")
        client.evaluate("scrollTo(0,0)")
        capture(client, "customer")
        client.set_viewport_size({"width": 360, "height": 800})
        capture(client, "customer-mobile")
        client.get_by_role("button", name="+ New proposal").click()
        client.get_by_label("Client / business name").fill("Coastline Studio")
        client.locator("#aa-service").select_option("social-media-management")
        # A failed submission still creates one editable draft. Retrying must reuse it.
        client.locator("#aa-budget").fill("1000")
        client.get_by_role("button", name="Submit for review").click()
        expect(client.locator(".aa-banner-error")).to_contain_text("Cannot submit for review")
        client.locator("#aa-budget").fill("15000")
        client.get_by_role("button", name="Save draft").click()
        expect(client.get_by_text("Draft saved.", exact=True)).to_be_visible()
        expect(client.locator(".aa-proposal-row")).to_have_count(2)
        client.locator("#aa-budget").fill("10000")
        client.get_by_role("button", name="Submit for review").click()
        expect(client.get_by_text("Locked while awaiting admin review.")).to_be_visible()

        admin.goto("/admin")
        login(admin, "admin", "Customer")
        admin.reload()
        for tab, heading in (("Service & rate catalogue", "Services & rates"), ("Invite accounts", "Create invite")):
            admin.get_by_role("button", name=tab, exact=True).click()
            expect(admin.get_by_role("heading", name=heading, exact=True)).to_be_visible()
            assert admin.evaluate("document.documentElement.scrollWidth <= innerWidth")
        admin.get_by_role("button", name="Proposals (", exact=False).click()
        admin.get_by_label("Search proposals").fill("Missing customer")
        expect(admin.get_by_text("No matching proposals found.")).to_be_visible()
        admin.get_by_label("Search proposals").fill("Coastline")
        admin.get_by_label("Status", exact=True).select_option("in_review")
        admin.get_by_role("button", name="Coastline Studio", exact=False).click()
        expect(admin.locator(".aa-quote-value strong")).to_have_text("₹9,000")
        admin.evaluate("scrollTo(0,0)")
        capture(admin, "admin")
        admin.set_viewport_size({"width": 360, "height": 800})
        capture(admin, "admin-mobile")
        admin.locator("#aa-internal-notes").fill("Agency private note")
        admin.locator("#aa-client-feedback").fill("Please confirm the launch date.")
        admin.get_by_role("button", name="Request changes", exact=True).click()
        expect(admin.get_by_text("Returned to client with change request.")).to_be_visible()
        client.reload()
        client.get_by_role("button", name="Coastline Studio", exact=False).click()
        expect(client.get_by_text("Please confirm the launch date.", exact=False)).to_be_visible()
        client.locator("#aa-objective").fill("Launch the spring campaign in March.")
        client.get_by_role("button", name="Revise & resubmit").click()
        expect(client.get_by_text("Locked while awaiting admin review.")).to_be_visible()
        admin.get_by_role("button", name="Refresh queue").click()
        admin.get_by_role("button", name="Coastline Studio", exact=False).click()
        expect(admin.locator("#aa-objective")).to_have_value("Launch the spring campaign in March.")
        admin.locator("#aa-budget").fill("15000")
        admin.get_by_role("button", name="Approve & lock final quote").click()
        expect(admin.locator(".aa-quote-value strong")).to_have_text("₹14,000")
        expect(admin.get_by_text("Approved final quote", exact=True)).to_be_visible()
        # Later catalogue changes must not alter a previously approved document.
        admin.get_by_role("button", name="Service & rate catalogue").click()
        admin.get_by_role("button", name="social-media-management", exact=False).click()
        admin.get_by_label("Rate in INR for Social media posts").fill("2000")
        with admin.expect_response(lambda res: "/api/admin/catalogue/" in res.url and res.request.method in ("PUT", "PATCH")) as rate_save:
            admin.get_by_role("button", name="Save service & rates").click()
        assert rate_save.value.ok
        admin.get_by_role("button", name="Invite accounts").click()
        admin.get_by_label("Email", exact=True).fill("invited@example.org")
        admin.get_by_label("Full name").fill("Invited Client")
        admin.get_by_role("button", name="Generate invite link").click()
        expect(admin.locator(".aa-invite-url")).to_be_visible()
        invite_page = browser.new_page()
        invite_page.goto(admin.locator(".aa-invite-url").inner_text())
        expect(invite_page.get_by_role("heading", name="Activate client account")).to_be_visible()
        invite_page.close()

        client.reload()
        client.get_by_role("button", name="Coastline Studio", exact=False).click()
        expect(client.locator(".aa-quote-value strong")).to_have_text("₹14,000")
        expect(client.get_by_text("Agency private note")).to_have_count(0)
        with client.expect_download() as downloaded:
            client.get_by_role("button", name="Download official PDF").click()
        pdf = subprocess.check_output(["pdftotext", "-layout", downloaded.value.path(), "-"], text=True)
        assert all(value in pdf for value in ("₹14,000", "Coastline Studio"))
        assert "Agency private note" not in pdf

        admin.get_by_role("button", name="Log out").click()
        admin.goto("/admin")
        expect(admin.get_by_role("heading", name="Sign in")).to_be_visible()
        client.context.clear_cookies()
        client.get_by_role("button", name="Download official PDF").click()
        expect(client.get_by_text("Your session expired.", exact=False)).to_be_visible()
        client.set_viewport_size({"width": 320, "height": 680})
        client.emulate_media(reduced_motion="reduce")
        capture(client, "sign-in-mobile")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    run()

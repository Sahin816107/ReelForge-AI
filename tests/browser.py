"""Optional Chromium test against a running, disposable APP_MODE=local installation."""

import os
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
base = os.getenv("TEST_URL", "http://127.0.0.1:8000")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM") or None)
    p = browser.new_page(viewport={"width": 1366, "height": 900}, accept_downloads=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.set_default_timeout(20000)

    def click(s):
        p.get_by_text(s, exact=True).first.click()

    def check(s):
        assert not errors, errors
        print("PASS", s, flush=True)

    def view(width, height):
        p.set_viewport_size(dict(width=width, height=height))
        p.wait_for_timeout(350)
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), p.url

    p.goto(base)
    p.get_by_text("Upload video").wait_for()
    view(390, 855)
    view(1366, 900)
    check("Home responsive")
    p.locator(".hero input").set_input_files(str(root / "backend/samples/0.mp4"))
    click("Advanced options")
    p.get_by_label("Spoken language").select_option("en")
    click("Generate reels")
    p.locator(".reel").first.wait_for(timeout=150000)
    check("Browser upload, processing and gallery")
    click("Edit")
    p.get_by_text("Clips settings").wait_for()
    view(390, 855)
    view(1366, 900)
    v = p.locator(".stage video")
    v.evaluate(
        'v=>v.readyState>=2?true:new Promise(resolve=>v.addEventListener("loadeddata",()=>resolve(true),{once:true}))'
    )
    p.get_by_label("Play", exact=True).click()
    p.wait_for_timeout(550)
    p.get_by_label("Pause", exact=True).click()
    p.locator(".tracks").click(position=dict(x=150, y=40))
    p.get_by_label("Split (S)", exact=True).click()
    assert p.locator(".strip div").count() == 2
    p.get_by_label("Undo", exact=True).click()
    assert p.locator(".strip div").count() == 1
    check("Proxy, timeline split and undo")
    click("Captions")
    p.get_by_label("Caption 1", exact=True).fill("A studio edit")
    p.wait_for_timeout(1700)
    click("Text")
    p.get_by_label("Overlay", exact=True).fill("Test title")
    click("Proof")
    p.locator(".proof").wait_for(timeout=70000)
    p.locator(".proof").evaluate(
        'v=>v.readyState>=2?true:new Promise(resolve=>v.addEventListener("loadeddata",()=>resolve(true),{once:true}))'
    )
    p.keyboard.press("Escape")
    check("Autosave and playable rendered proof")
    click("Export")
    p.get_by_label("Resolution").select_option("480")
    click("Start export")
    p.get_by_text("Download all ZIP").wait_for(timeout=80000)
    with p.expect_download() as saved:
        click("Download all ZIP")
    assert saved.value.failure() is None
    check("Export and ZIP download")
    click("Projects")
    p.locator(".card").first.click()
    click("Edit")
    click("Social")
    click("Regenerate suggestions")
    p.wait_for_timeout(1000)
    click("Thumbnail maker")
    p.get_by_text("Best frame").wait_for()
    p.locator('canvas[width="1920"]').wait_for()
    with p.expect_download() as image:
        click("Download 1920 × 1080")
    assert image.value.failure() is None
    check("Social and thumbnail download")
    click("Brand kits")
    p.get_by_label("Brand name").fill("Test brand")
    click("Save kit")
    p.get_by_text("Test brand", exact=True).wait_for()
    click("Media library")
    p.locator("input[type=file]").first.set_input_files(
        str(root / "frontend/public/2.jpg")
    )
    p.get_by_text("2.jpg", exact=True).wait_for()
    check("Brand kit and media upload")
    click("Settings")
    p.get_by_label("Appearance").select_option("Light")
    click("Save changes")
    p.locator('html[data-theme="Light"]').wait_for()
    click("Help & support")
    p.locator("textarea").fill("Integration test ticket")
    click("Submit support ticket")
    p.get_by_text("Waiting for a reply").wait_for()
    check("Appearance and support")
    browser.close()

"""Run against this classroom only. Never send a G2 password to a custom URL."""

import asyncio
import os
import sys
import time
from pathlib import Path
from xml.etree import ElementTree

from playwright.async_api import async_playwright

LIVE = "https://sitthaveet--urdf-classroom-gateway.us-east.modal.run"
LOCAL = "http://127.0.0.1:8010"
SOURCE = Path("model/urdf/pendulum.urdf").read_text()


def password_for(url):
    if url == LOCAL:
        return "local"
    if url != LIVE:
        raise ValueError("Expected the deployed classroom or loopback URL")
    if password := os.getenv("CLASSROOM_PASSWORD"):
        return password
    return (
        Path("../agibot-g2-genie-sim-classroom/.env.classroom")
        .read_text()
        .strip()
        .split("=", 1)[1]
    )


async def status(page, expected="Live"):
    await page.wait_for_function(
        "s => document.querySelector('#status').textContent === s",
        arg=expected,
        timeout=120000,
    )


async def edit(page, text, expected="Live"):
    await page.locator(".cm-content").focus()
    await page.keyboard.press("ControlOrMeta+a")
    async with page.expect_response("**/api/validate") as result:
        await page.keyboard.insert_text(text)
    response = await result.value
    assert response.status == (200 if expected == "Live" else 422)
    await status(page, expected)
    return await response.json()


async def student(page, i, url, password):
    await page.goto(url, timeout=90000)
    await page.wait_for_selector("#enter:enabled")
    if i == 0:
        await page.screenshot(path=".cache/login.png")
    await page.fill("#password", password)
    async with page.expect_response("**/start") as login:
        await page.click("#enter")
    response = await login.value
    assert response.ok, response.status
    await status(page)
    assert await page.locator("#joint").input_value() == "pendulum_joint"
    xml = SOURCE.replace("simple_pendulum", f"student_{i}").replace(
        'radius="0.1"', f'radius="0.1{i}"'
    )
    assert f'student_{i}"' in (await edit(page, xml))["xml"]
    started = time.monotonic()
    await page.select_option("#model", "rpo")
    await status(page)
    elapsed = time.monotonic() - started
    assert await page.locator("#joint option").count() == 23
    assert (
        await page.evaluate(
            """() => performance.getEntriesByType("resource").filter(r => r.name.includes("/meshes/")).length"""
        )
        == 24
    )
    assert await page.evaluate("sessionStorage.pendulum") == xml
    longest = await page.evaluate(
        """() => Math.max(...performance.getEntriesByType('resource').filter(r => r.name.includes('/meshes/')).map(r => r.duration))"""
    )
    print(
        f"Browser {i + 1} RPO loaded in {elapsed:.1f}s, longest mesh request {longest / 1000:.1f}s",
        flush=True,
    )
    return (await response.json())["session"]


async def exercise(page):
    await page.screenshot(path=".cache/rpo.png")
    assert await page.locator(".editor").evaluate(
        "el=>el.getBoundingClientRect().right < document.querySelector('#scene').getBoundingClientRect().left"
    )
    canvas = page.locator("#view")
    initial = await canvas.screenshot()
    # Compare every generated slider to the source, including asymmetric bounds.
    for node in ElementTree.parse("model/urdf/rpo.urdf").findall("joint"):
        await page.select_option("#joint", node.get("name"))
        limit = node.find("limit")
        for attr, bound in (("min", "lower"), ("max", "upper")):
            assert float(await page.get_attribute("#angle", attr)) == float(
                limit.get(bound)
            )
    await page.select_option("#joint", "left_knee_joint")
    assert await page.get_attribute("#angle", "max") == "2.5"
    await page.fill("#angle", "1.2")
    assert await page.inner_text("#rad") == "1.20 rad"
    assert initial != await canvas.screenshot()
    await page.click("#center")
    assert await page.inner_text("#rad") == "0.00 rad"
    await page.check("#collision")
    await page.uncheck("#visual")
    assert initial != await canvas.screenshot()
    await page.click("#camera")
    await page.select_option("#model", label="PrimeBOT Q1")
    await status(page)
    assert await page.locator("#joint option").count() == 22
    await page.screenshot(path=".cache/q1.png")
    q1_pose = await canvas.screenshot()
    await page.select_option("#joint", "left_knee_joint")
    assert await page.get_attribute("#angle", "max") == "2.4435"
    await page.fill("#angle", "1.2")
    assert await page.inner_text("#rad") == "1.20 rad"
    assert q1_pose != await canvas.screenshot()
    await page.click("#center")
    await page.check("#collision")
    await page.uncheck("#visual")
    assert q1_pose != await canvas.screenshot()
    await page.select_option("#model", "pendulum")
    await status(page)
    assert "student_0" in await page.inner_text(".cm-content")
    await page.fill("#angle", "0.65")
    original = await canvas.screenshot()
    await edit(page, "<robot>\n<bad></robot>", "Paused")
    assert "Line 2" in await page.inner_text("#feedback")
    assert original == await canvas.screenshot()
    await edit(
        page,
        SOURCE.replace('radius="0.1"', 'radius="0.22"').replace("0.6 0.6 0.6", "1 0 0"),
    )
    assert await page.inner_text("#rad") == "0.65 rad"
    assert not await page.locator(".cm-lintRange-error").count()
    assert original != await canvas.screenshot()
    await page.reload()
    await status(page)
    assert "0.22" in await page.inner_text(".cm-content")
    page.once("dialog", lambda dialog: dialog.accept())
    await page.click("#reset")
    await status(page)
    assert "0.22" not in await page.inner_text(".cm-content")
    await page.screenshot(path=".cache/pendulum.png")
    await page.set_viewport_size({"width": 375, "height": 812})
    await page.select_option("#model", "rpo")
    await status(page)
    await page.select_option("#joint", "left_arm_roll_joint")
    await page.fill("#angle", "0.7")
    await page.evaluate("window.scrollTo(0,0)")
    await page.screenshot(path=".cache/mobile.png", full_page=True)
    assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    await page.click("#end")
    await page.wait_for_selector("#enter:enabled")
    assert not await page.evaluate("sessionStorage.length")


async def main(url, count):
    password = password_for(url)
    Path(".cache").mkdir(exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            channel="chrome", args=["--enable-unsafe-swiftshader"]
        )
        pages = [
            await browser.new_page(viewport={"width": 1380, "height": 880})
            for _ in range(count)
        ]
        errors = []
        for page in pages:
            page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            sessions = await asyncio.gather(
                *(student(page, i, url, password) for i, page in enumerate(pages))
            )
            assert len(set(sessions)) == count
            print(
                f"{count} unique sessions validated edits and rendered pendulum and RPO",
                flush=True,
            )
            for page in pages[1:]:
                await page.close()
            await exercise(pages[0])
            assert not errors, errors
            print(
                "Desktop and phone layouts, Q1, joint movement, collision, XML recovery, resets and logout passed"
            )
        except Exception:
            for i, page in enumerate(pages):
                if not page.is_closed():
                    print(
                        i,
                        await page.locator("#status").text_content(),
                        (await page.locator("#feedback").text_content())[:140],
                    )
            print(errors)
            raise
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(
        main(
            (sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "") or LIVE,
            int(os.environ.get("STUDENTS", "10")),
        )
    )

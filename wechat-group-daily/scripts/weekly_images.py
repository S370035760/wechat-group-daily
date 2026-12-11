"""Export the weekly report's existing feature cards at a shareable width."""
import os
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import urlencode


def browser_path(packaged):
    if Path(packaged).is_file():
        return None
    if sys.platform == "win32":
        for var, suffix in (
            ("ProgramFiles(x86)", "Microsoft/Edge/Application/msedge.exe"),
            ("ProgramFiles", "Microsoft/Edge/Application/msedge.exe"),
            ("ProgramFiles", "Google/Chrome/Application/chrome.exe"),
            ("LOCALAPPDATA", "Google/Chrome/Application/chrome.exe"),
        ):
            base = os.environ.get(var)
            if base and (candidate := Path(base) / suffix).is_file():
                return str(candidate)
    if sys.platform == "darwin":
        for candidate in (
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        ):
            if Path(candidate).is_file():
                return candidate
    for binary in ("chromium", "chromium-browser", "google-chrome"):
        if candidate := shutil.which(binary):
            return candidate
    return None


def export_weekly_images(html_path, groups, output_dir, executable=None):
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError as exc:
        raise RuntimeError("周报长图需要 Playwright。请安装 playwright，或用 --no-long-images 仅生成文档。") from exc

    files = []
    with sync_playwright() as pw:
        selected = str(executable) if executable else browser_path(pw.chromium.executable_path)
        try:
            browser = pw.chromium.launch(headless=True, executable_path=selected)
        except Error as exc:
            raise RuntimeError(
                "找不到可用的截图浏览器。可运行 python -m playwright install chromium，"
                "或用 --browser-executable 指定 Edge/Chrome。"
            ) from exc
        try:
            context = browser.new_context(viewport={"width": 1440, "height": 980}, offline=True)
            context.route("http**/*", lambda route: route.abort())
            page = context.new_page()
            for position, group in enumerate(groups, 1):
                name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", group["name"]).strip(" .")[:64] or "微信群"
                prefix = f"{html_path.stem}_{position:02d}_{name}" if len(groups) > 1 else html_path.stem
                for tab, label in (("essence", "群聊精华"), ("portraits", "群友画像")):
                    route = urlencode({"group": group["id"], "page": tab})
                    page.goto(html_path.resolve().as_uri() + "#" + route)
                    page.locator(f'[data-page-content="{tab}"] .feature-page').wait_for(state="visible")
                    page.evaluate("document.fonts.ready")
                    path = output_dir / f"{prefix}_{label}.png"
                    page.locator(f'[data-page-content="{tab}"] .feature-page').screenshot(path=str(path))
                    files.append(path)
        finally:
            browser.close()
    return files

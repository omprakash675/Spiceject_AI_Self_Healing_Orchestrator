from playwright.sync_api import sync_playwright
from utils.config_reader import read_config
from utils.smart_orchestrator import SmartOrchestrator
import os
import allure


def before_all(context):
    context.playwright = sync_playwright().start()
    headless = read_config('environment', 'headless', fallback='False').lower() == 'true'
    
    context.browser = context.playwright.chromium.launch(
        channel="chrome",  # Uses your installed Google Chrome (or use "msedge" for Microsoft Edge)
        headless=headless,
        args=["--start-maximized", "--disable-blink-features=AutomationControlled"]
    )
    
    video_dir = os.path.join(os.getcwd(), 'videos')
    os.makedirs(video_dir, exist_ok=True)
    
    context.browser_context = context.browser.new_context(
        record_video_dir=video_dir,
        no_viewport=True,
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )


def before_scenario(context, scenario):
    context.page = context.browser_context.new_page()
    # Attach the Agentic Self-Healing Orchestrator to the Behave context
    context.smart = SmartOrchestrator(context.page)


def after_step(context, step):
    if step.status == "failed":
        os.makedirs("screenshots", exist_ok=True)
        screenshot_path = f"screenshots/failed_{step.name.replace(' ', '_')[:40]}.png"
        context.page.screenshot(path=screenshot_path, full_page=True)
        allure.attach.file(
            screenshot_path,
            name="Unrecoverable Step Failure Screenshot",
            attachment_type=allure.attachment_type.PNG
        )


def after_scenario(context, scenario):
    if hasattr(context, 'page') and not context.page.is_closed():
        context.page.close()


def after_all(context):
    if hasattr(context, 'browser_context'):
        context.browser_context.close()
    if hasattr(context, 'browser'):
        context.browser.close()
    if hasattr(context, 'playwright'):
        context.playwright.stop()
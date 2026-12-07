from playwright.sync_api import Page
from utils.dom_sanitizer import DOMSanitizer
from utils.ai_healer_agent import AIHealerAgent
from utils.config_reader import read_config


class SmartOrchestrator:
    """
    Production-grade wrapper around Playwright Page that intercepts Locator
    failures, invokes the 5-Stage CoT AIHealerAgent, and retries using
    the primary and fallback healed selectors.
    """

    def __init__(self, page: Page):
        self.page = page
        self.ai_enabled = read_config("ai_agent", "enabled", fallback="True").lower() == "true"
        self.action_timeout = int(read_config("ai_agent", "action_timeout", fallback="6000"))
        self.healer = AIHealerAgent() if self.ai_enabled else None

    def _execute_with_healing(self, action_name: str, locator_str: str, intent: str, action_fn):
        # 1. Check if this broken locator was already healed in a previous run
        cached_candidates = self.healer.get_cached_selectors(locator_str) if self.ai_enabled else []
        initial_selector = cached_candidates[0] if cached_candidates else locator_str

        # 2. Attempt execution with the initial (or cached) selector
        try:
            target = self.page.locator(initial_selector).first
            target.wait_for(state="visible", timeout=self.action_timeout)
            return action_fn(target)

        except Exception as initial_err:
            if not self.ai_enabled:
                raise initial_err

            # If a previously cached selector failed, purge it so the agent inspects the fresh DOM
            if cached_candidates:
                self.healer.invalidate_cache(locator_str)

            # 3. Extract and sanitize the live DOM
            raw_html = self.page.content()
            clean_dom = DOMSanitizer.extract_clean_dom(raw_html)

            # 4. Trigger the OpenAI 5-Stage Chain-of-Thought Healer
            healed_result = self.healer.heal_locator(
                intent=intent,
                action_type=action_name,
                broken_locator=locator_str,
                error_msg=str(initial_err),
                clean_dom=clean_dom,
                page_url=self.page.url
            )

            if not healed_result:
                raise initial_err

            # Normalize into a list of candidate selectors (Primary + Fallbacks from cache)
            if isinstance(healed_result, list):
                candidates = healed_result
            else:
                cached_list = self.healer.get_cached_selectors(locator_str)
                candidates = cached_list if cached_list else [healed_result]

            # 5. Try the Primary Healed Selector first, then Fallbacks in order
            last_exception = initial_err
            for idx, candidate in enumerate(candidates, start=1):
                try:
                    print(f"[ORCHESTRATOR] Executing healed candidate #{idx}: {candidate}")
                    healed_target = self.page.locator(candidate).first
                    healed_target.wait_for(state="visible", timeout=self.action_timeout)
                    return action_fn(healed_target)
                except Exception as retry_err:
                    print(f"[ORCHESTRATOR WARNING] Candidate #{idx} ({candidate}) failed: {retry_err}")
                    last_exception = retry_err

            # If all healed candidates failed, clear cache and raise the error
            self.healer.invalidate_cache(locator_str)
            raise last_exception

    def click(self, locator_str: str, intent: str, force: bool = False):
        return self._execute_with_healing(
            action_name="click",
            locator_str=locator_str,
            intent=intent,
            action_fn=lambda loc: loc.click(force=force, timeout=self.action_timeout)
        )

    def fill(self, locator_str: str, value: str, intent: str):
        return self._execute_with_healing(
            action_name=f"fill('{value}')",
            locator_str=locator_str,
            intent=intent,
            action_fn=lambda loc: loc.fill(value, timeout=self.action_timeout)
        )

    def hover(self, locator_str: str, intent: str):
        return self._execute_with_healing(
            action_name="hover",
            locator_str=locator_str,
            intent=intent,
            action_fn=lambda loc: loc.hover(timeout=self.action_timeout)
        )

    def click_and_type(self, locator_str: str, text: str, intent: str, clear_first: bool = False):
        def _type_action(loc):
            loc.click(timeout=self.action_timeout)
            if clear_first:
                self.page.keyboard.press("Control+A")
                self.page.keyboard.press("Backspace")
            self.page.keyboard.type(text, delay=100)

        return self._execute_with_healing(
            action_name=f"click_and_type('{text}')",
            locator_str=locator_str,
            intent=intent,
            action_fn=_type_action
        )
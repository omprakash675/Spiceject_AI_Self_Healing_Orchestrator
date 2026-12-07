import os
import json
import time
import logging
from typing import List
from openai import OpenAI, OpenAIError
import allure
from utils.config_reader import read_config

# Configure console logger
logger = logging.getLogger("AIHealerAgent")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class AIHealerAgent:
    """
    Autonomous Self-Healing Test Agent using a 5-Stage Chain-of-Thought (CoT)
    reasoning prompt with OpenAI JSON Mode and local selector caching.
    """

    SYSTEM_PROMPT = (
        "You are a Principal Test Automation Architect and Autonomous Self-Healing UI Agent for Playwright (Python).\n"
        "Your job is to analyze a broken UI test locator against a live DOM snapshot and synthesize a working Playwright locator.\n\n"
        "Follow this strict 5-Stage Chain-of-Thought (CoT) reasoning process:\n"
        "1. step_1_intent_deconstruction: Identify the exact UI element and action type (click, fill, hover, type) needed.\n"
        "2. step_2_failure_root_cause: Compare the Broken Locator against the Live DOM to see why it failed (renamed attribute, typo, or structure change).\n"
        "3. step_3_dom_localization: Locate the matching element in the sanitized DOM. For fill or type actions, the target MUST be an input or textarea tag.\n"
        "4. step_4_candidate_evaluation: Evaluate 2 to 3 candidate Playwright selectors ranked by stability:\n"
        "   - Tier 1: [data-testid='...'] or [data-testid*='...']\n"
        "   - Tier 2: Semantic attributes like input[placeholder*='...'], [aria-label='...'], [name='...'], #id\n"
        "   - Tier 3: Scoped parent-to-child selector like div[data-testid='to-testID-origin'] input\n"
        "   - Tier 4: Text selector like div:has-text('...')\n"
        "5. step_5_final_verification: Confirm the chosen selector avoids dynamic CSS hashes (like css-1dbjc4n or r-1awozwy) and works in page.locator().\n\n"
        "Respond ONLY with a valid JSON object matching this exact structure:\n"
        "{\n"
        '  "chain_of_thought": {\n'
        '    "step_1_intent_deconstruction": "string",\n'
        '    "step_2_failure_root_cause": "string",\n'
        '    "step_3_dom_localization": "string",\n'
        '    "step_4_candidate_evaluation": [\n'
        '      {"selector": "string", "strategy": "string", "stability_score": 0.95, "reason": "string"}\n'
        "    ],\n"
        '    "step_5_final_verification": "string"\n'
        "  },\n"
        '  "primary_selector": "string",\n'
        '  "fallback_selectors": ["string"],\n'
        '  "confidence_score": 0.95\n'
        "}"
    )

    def __init__(self):
        self.api_key = (
            os.getenv("OPENAI_API_KEY")
            or read_config("ai_agent", "openai_api_key", fallback="")
        ).strip()

        if not self.api_key or "YOUR_OPENAI_API_KEY" in self.api_key:
            logger.warning("OpenAI API Key is missing or still set to placeholder in config.ini.")

        self.client = OpenAI(api_key=self.api_key)
        self.model = read_config("ai_agent", "model", fallback="gpt-4o-mini")
        self.min_confidence = float(read_config("ai_agent", "min_confidence", fallback="0.70"))

        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        cache_filename = read_config("ai_agent", "cache_file", fallback="healed_locators_cache.json")
        self.cache_path = os.path.join(root_dir, cache_filename)
        self.cache = self._load_cache()

    def _load_cache(self) -> dict:
        if os.path.exists(self.cache_path):
            try:
                with open(self.cache_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Could not read cache file, starting with empty cache: {e}")
        return {}

    def _save_cache(self, broken_locator: str, result_data: dict, page_url: str):
        try:
            primary = result_data.get("primary_selector", "")
            fallbacks = result_data.get("fallback_selectors", [])
            self.cache[broken_locator] = {
                "primary_selector": primary,
                "fallback_selectors": fallbacks,
                "confidence_score": result_data.get("confidence_score", 0.0),
                "page_url": page_url,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "chain_of_thought": result_data.get("chain_of_thought", {})
            }
            with open(self.cache_path, "w", encoding="utf-8") as f:
                json.dump(self.cache, f, indent=4)
        except Exception as e:
            logger.error(f"Failed to save healed locator to cache: {e}")

    def get_cached_selectors(self, broken_locator: str) -> List[str]:
        if broken_locator in self.cache:
            entry = self.cache[broken_locator]
            primary = entry.get("primary_selector") or entry.get("healed_selector")
            fallbacks = entry.get("fallback_selectors", [])
            selectors = [s for s in [primary, *fallbacks] if s]
            if selectors:
                logger.info(f"[CACHE HIT] Reusing healed selector for '{broken_locator}' -> '{selectors[0]}'")
                return selectors
        return []

    def invalidate_cache(self, broken_locator: str):
        if broken_locator in self.cache:
            logger.warning(f"[CACHE INVALIDATED] Removing stale selector for '{broken_locator}'")
            del self.cache[broken_locator]
            try:
                with open(self.cache_path, "w", encoding="utf-8") as f:
                    json.dump(self.cache, f, indent=4)
            except Exception:
                pass

    def heal_locator(
        self,
        intent: str,
        action_type: str,
        broken_locator: str,
        error_msg: str,
        clean_dom: str,
        page_url: str
    ) -> List[str]:
        # 1. Check local cache first
        cached = self.get_cached_selectors(broken_locator)
        if cached:
            return cached

        logger.info(f"[AI HEALER] Analyzing broken locator: '{broken_locator}' | Intent: '{intent}'")

        user_prompt = (
            f"FAILED STEP CONTEXT:\n"
            f"- Page URL: {page_url}\n"
            f"- User Intent: {intent}\n"
            f"- Action Type: {action_type}\n"
            f"- Broken Locator: {broken_locator}\n"
            f"- Playwright Error: {error_msg}\n\n"
            f"LIVE SANITIZED DOM SNAPSHOT:\n"
            f"{clean_dom}\n"
        )

        try:
            start_time = time.time()

            response = self.client.chat.completions.create(
                model=self.model,
                temperature=0.0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ]
            )

            elapsed = round(time.time() - start_time, 2)
            raw_content = response.choices[0].message.content
            result_data = json.loads(raw_content)

            primary_selector = result_data.get("primary_selector", "").strip()
            fallback_selectors = result_data.get("fallback_selectors", [])
            confidence = float(result_data.get("confidence_score", 0.0))

            if not primary_selector:
                logger.error("OpenAI response did not contain a primary_selector.")
                return []

            # Log full Chain-of-Thought report to terminal and Allure
            self._log_cot_telemetry(intent, broken_locator, result_data, elapsed)

            # Save to cache if confidence meets threshold
            if confidence >= self.min_confidence:
                self._save_cache(broken_locator, result_data, page_url)

            ordered_candidates = [primary_selector] + [
                fb for fb in fallback_selectors if fb and fb != primary_selector
            ]
            return ordered_candidates

        except OpenAIError as api_err:
            logger.error(f"OpenAI API Error: {api_err}")
            allure.attach(str(api_err), name="OpenAI API Error", attachment_type=allure.attachment_type.TEXT)
            return []
        except Exception as err:
            logger.error(f"AIHealerAgent unexpected error: {err}")
            allure.attach(str(err), name="AIHealerAgent Error", attachment_type=allure.attachment_type.TEXT)
            return []

    def _log_cot_telemetry(self, intent: str, broken_locator: str, result_data: dict, elapsed_sec: float):
        cot = result_data.get("chain_of_thought", {})
        candidates = cot.get("step_4_candidate_evaluation", [])

        candidate_lines = []
        for c in candidates:
            if isinstance(c, dict):
                sel = c.get("selector", "")
                strat = c.get("strategy", "")
                score = c.get("stability_score", "")
                reason = c.get("reason", "")
                candidate_lines.append(f"      * [{strat} | Score: {score}] {sel} -> {reason}")
            else:
                candidate_lines.append(f"      * {c}")

        candidates_text = "\n".join(candidate_lines) if candidate_lines else "      * None listed"
        primary = result_data.get("primary_selector", "")
        fallbacks = result_data.get("fallback_selectors", [])
        confidence = result_data.get("confidence_score", 0.0)

        console_report = (
            f"\n{'=' * 80}\n"
            f"[AGENTIC CHAIN-OF-THOUGHT SELF-HEALING REPORT] ({elapsed_sec}s)\n"
            f"{'=' * 80}\n"
            f"  User Intent      : {intent}\n"
            f"  Broken Locator   : {broken_locator}\n"
            f"  ------------------------------------------------------------------------------\n"
            f"  [Step 1 - Intent Deconstruction]\n"
            f"    {cot.get('step_1_intent_deconstruction', 'N/A')}\n\n"
            f"  [Step 2 - Failure Root Cause]\n"
            f"    {cot.get('step_2_failure_root_cause', 'N/A')}\n\n"
            f"  [Step 3 - Live DOM Localization]\n"
            f"    {cot.get('step_3_dom_localization', 'N/A')}\n\n"
            f"  [Step 4 - Candidate Evaluation]\n"
            f"{candidates_text}\n\n"
            f"  [Step 5 - Final Verification]\n"
            f"    {cot.get('step_5_final_verification', 'N/A')}\n"
            f"  ------------------------------------------------------------------------------\n"
            f"  [PRIMARY HEALED SELECTOR] : {primary} (Confidence: {confidence})\n"
            f"  [FALLBACK SELECTORS]      : {fallbacks}\n"
            f"{'=' * 80}\n"
        )
        print(console_report)

        allure.attach(
            console_report,
            name=f"CoT Self-Healing Report: {intent[:40]}",
            attachment_type=allure.attachment_type.TEXT
        )
        allure.attach(
            json.dumps(result_data, indent=2),
            name=f"CoT Structured JSON: {intent[:40]}",
            attachment_type=allure.attachment_type.JSON
        )
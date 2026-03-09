"""
Shared utilities for all US wholesale supplier scrapers.

Provides:
  - Stealth JS injection to bypass bot-detection
  - Browser context factory with anti-detection settings
  - Common price / quantity extraction helpers (USD-based)
"""

import re
from typing import Tuple, Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Page


STEALTH_JS = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
window.chrome = { runtime: {} };
Object.defineProperty(navigator, 'plugins', { get: () => [1,2,3,4,5] });
Object.defineProperty(navigator, 'languages', { get: () => ['en-US','en'] });
Object.defineProperty(navigator, 'platform', { get: () => 'Win32' });
delete navigator.__proto__.webdriver;
"""


async def launch_browser(playwright, headful: bool = False) -> Browser:
    """Launch Chromium with anti-detection flags."""
    return await playwright.chromium.launch(
        headless=not headful,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
        ],
    )


async def new_context(browser: Browser) -> BrowserContext:
    """Create a browser context with US-locale settings."""
    return await browser.new_context(
        locale="en-US",
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        viewport={"width": 1366, "height": 768},
        bypass_csp=True,
    )


async def new_stealth_page(context: BrowserContext) -> Page:
    """Create a new page with stealth JS injected."""
    page = await context.new_page()
    await page.add_init_script(STEALTH_JS)
    return page


async def scroll_page(page: Page, scrolls: int = 5, distance: int = 800, pause_ms: int = 500):
    """Scroll down to trigger lazy-loaded content, then scroll back to top."""
    for _ in range(scrolls):
        await page.evaluate(f"window.scrollBy(0, {distance})")
        await page.wait_for_timeout(pause_ms)
    await page.evaluate("window.scrollTo(0, 0)")
    await page.wait_for_timeout(500)


# ─────────────────────────────────────────────
# Price extraction
# ─────────────────────────────────────────────

def extract_price(text: str) -> Optional[float]:
    """
    Extract the first dollar-amount from a string.
    Handles: '$12.99', '12.99', '$1,234.56', 'Price: $45.00'
    """
    if not text:
        return None
    # Remove $ sign, handle commas
    cleaned = text.replace("$", "").replace(",", "")
    m = re.search(r"\d+(?:\.\d+)?", cleaned)
    return float(m.group()) if m else None


# ─────────────────────────────────────────────
# Quantity extraction
# ─────────────────────────────────────────────

def extract_quantity(text: str) -> Tuple[Optional[float], Optional[str], Optional[float]]:
    """
    Extract quantity, unit, and normalized grams/ml from product text.

    Returns (value, unit, grams_or_ml).
    Supports US units: lb, oz, kg, g, gal, qt, fl oz, ml, l, ct/pcs/pack.
    """
    if not text:
        return None, None, None

    text_lower = text.lower()

    patterns = [
        # Weight - US
        (r'(\d+(?:\.\d+)?)\s*(?:lb|lbs|pound|pounds)', 'lb', 453.592),
        (r'(\d+(?:\.\d+)?)\s*(?:oz|ounce|ounces)(?!\s*fl)', 'oz', 28.3495),
        # Weight - Metric
        (r'(\d+(?:\.\d+)?)\s*kg', 'kg', 1000),
        (r'(\d+(?:\.\d+)?)\s*g(?:m|ram|rams)?(?:\s|$|,)', 'g', 1),
        # Volume - US
        (r'(\d+(?:\.\d+)?)\s*(?:gal|gallon|gallons)', 'gal', 3785.41),
        (r'(\d+(?:\.\d+)?)\s*(?:qt|quart|quarts)', 'qt', 946.353),
        (r'(\d+(?:\.\d+)?)\s*(?:fl\s*oz|fluid\s*oz|fluid\s*ounce)', 'fl oz', 29.5735),
        # Volume - Metric
        (r'(\d+(?:\.\d+)?)\s*(?:l|liter|litre)(?:\s|$|,)', 'l', 1000),
        (r'(\d+(?:\.\d+)?)\s*ml', 'ml', 1),
        # Count
        (r'(\d+)\s*(?:ct|count|pc|pcs|piece|pieces|pack|pk|ea|each|capsule|capsules|tablet|tablets)', 'ct', None),
    ]

    for pattern, unit, multiplier in patterns:
        match = re.search(pattern, text_lower)
        if match:
            value = float(match.group(1))
            grams = value * multiplier if multiplier else None
            return value, unit, grams

    return None, None, None


def make_product(
    name: str,
    price: Optional[float],
    source: str,
    link: str = "",
    original_price: Optional[float] = None,
    discount: str = "",
    quantity: str = "",
    image_url: str = "",
    in_stock: bool = True,
) -> dict:
    """
    Build a standardized product dict.
    Automatically computes quantity_grams and unit_price.
    """
    qty_val, qty_unit, qty_grams = extract_quantity(quantity or name)

    unit_price = None
    if price and qty_grams:
        unit_price = round(price / qty_grams, 4)

    return {
        "name": name,
        "price": price,
        "original_price": original_price,
        "discount": discount,
        "quantity": f"{qty_val} {qty_unit}" if qty_val else quantity,
        "quantity_grams": qty_grams,
        "unit_price": unit_price,
        "image_url": image_url,
        "source": source,
        "in_stock": in_stock,
        "link": link,
    }

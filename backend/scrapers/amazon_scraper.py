"""
Amazon scraper — searches amazon.com for products.

DOM Structure:
  - Product cards: div[data-component-type="s-search-result"] (with data-asin attribute)
  - Product name: a.a-link-normal.s-line-clamp-3 text, or h2 span text
  - Price: .a-price .a-offscreen text, or assemble from .a-price-whole + .a-price-fraction
  - Image: img.s-image src
  - Link: first a.a-link-normal[href*="/dp/"] or h2 a href
  - Note: Amazon may show prices in local currency (INR) when accessed from India
"""

import asyncio
import re
import random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright

from backend.scrapers.scraper_base import (
    launch_browser, new_context, new_stealth_page,
    scroll_page, extract_price, make_product,
)


async def search_amazon(
    query: str,
    max_results: int = 20,
    headful: bool = False,
    timeout: int = 60000,
) -> List[Dict[str, Any]]:
    """Search Amazon for products matching *query*."""
    print(f"[AMAZON] Searching: {query}, headful={headful}")
    results: List[Dict[str, Any]] = []

    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)

        try:
            search_url = f"https://www.amazon.com/s?k={quote_plus(query)}"
            print(f"[AMAZON] Opening: {search_url}")
            await page.goto(search_url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(4000, 7000))

            # Check for CAPTCHA
            page_text = await page.inner_text("body")
            if "sorry" in page_text.lower()[:500] or "captcha" in page_text.lower()[:500]:
                print("[AMAZON] CAPTCHA detected, returning empty results")
                await browser.close()
                return results

            await scroll_page(page, scrolls=6, distance=600)

            raw_products = await page.evaluate("""() => {
                const items = document.querySelectorAll('div[data-component-type="s-search-result"]');
                const results = [];

                for (const item of items) {
                    // Skip sponsored/non-product items (items without ASIN)
                    const asin = item.getAttribute('data-asin');
                    if (!asin) continue;

                    // Product name: h2 text or link with class s-line-clamp
                    let name = '';
                    const h2 = item.querySelector('h2');
                    if (h2) {
                        name = h2.innerText.trim();
                    }
                    if (!name) {
                        const nameLink = item.querySelector('a.s-line-clamp-3, a.s-line-clamp-2');
                        if (nameLink) name = nameLink.innerText.trim();
                    }
                    if (!name || name.length < 3) continue;

                    // Price: try .a-offscreen first (hidden accessible price text)
                    let priceText = '';
                    const offscreen = item.querySelector('.a-price .a-offscreen');
                    if (offscreen) {
                        priceText = offscreen.innerText.trim();
                    } else {
                        // Assemble from whole + fraction
                        const whole = item.querySelector('.a-price-whole');
                        const fraction = item.querySelector('.a-price-fraction');
                        if (whole) {
                            const w = whole.innerText.replace(/[.,]/g, '').trim();
                            const f = fraction ? fraction.innerText.trim() : '00';
                            priceText = '$' + w + '.' + f;
                        }
                    }

                    // Image
                    let imageUrl = '';
                    const img = item.querySelector('img.s-image');
                    if (img) {
                        imageUrl = img.src || '';
                    }

                    // Link: product detail page
                    let link = '';
                    const productLink = item.querySelector('a.a-link-normal[href*="/dp/"]');
                    if (productLink) {
                        link = productLink.href || '';
                    } else {
                        const h2Link = item.querySelector('h2 a');
                        if (h2Link) link = h2Link.href || '';
                    }
                    if (link && !link.startsWith('http')) {
                        link = 'https://www.amazon.com' + link;
                    }

                    // Rating
                    const ratingEl = item.querySelector('.a-icon-alt');
                    const rating = ratingEl ? ratingEl.innerText.trim() : '';

                    results.push({ name, priceText, imageUrl, link, rating });
                }
                return results;
            }""")

            print(f"[AMAZON] Found {len(raw_products)} product cards")

            for card in raw_products:
                price = extract_price(card["priceText"])
                product = make_product(
                    name=card["name"],
                    price=price,
                    source="amazon",
                    link=card["link"],
                    image_url=card["imageUrl"],
                )
                results.append(product)
                if len(results) >= max_results:
                    break

        except Exception as exc:
            print(f"[AMAZON] Error: {exc}")
            import traceback
            traceback.print_exc()
        finally:
            await browser.close()

    print(f"[AMAZON] Returning {len(results)} results")
    return results

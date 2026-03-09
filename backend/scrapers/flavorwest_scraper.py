"""
FlavorWest scraper — searches flavorwest.com for flavoring products.

Site uses Magento.
Search URL: /catalogsearch/result/?q={query}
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


async def search_flavorwest(
    query: str,
    max_results: int = 20,
    headful: bool = False,
    timeout: int = 60000,
) -> List[Dict[str, Any]]:
    """Search FlavorWest for products matching *query*."""
    print(f"[FLAVORWEST] Searching: {query}, headful={headful}")
    results: List[Dict[str, Any]] = []

    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)

        try:
            search_url = f"https://www.flavorwest.com/catalogsearch/result/?q={quote_plus(query)}"
            print(f"[FLAVORWEST] Opening: {search_url}")
            await page.goto(search_url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))

            try:
                await page.wait_for_selector(".product-item, .product-item-info, li.product-item", timeout=15000)
            except Exception:
                print("[FLAVORWEST] Timeout waiting for product cards")

            await scroll_page(page)

            raw_products = await page.evaluate("""() => {
                // Magento uses .product-item-info or li.item.product-item
                const cards = document.querySelectorAll('.product-item-info, li.product-item .product-item-info, .products-grid .product-item');
                const results = [];

                for (const card of cards) {
                    const nameEl = card.querySelector('.product-item-link, a.product-item-link, .product.name a');
                    const name = nameEl ? nameEl.innerText.trim() : '';
                    if (!name) continue;

                    let link = nameEl ? nameEl.href : '';

                    const cardText = card.innerText || '';
                    let priceText = '';
                    const priceMatch = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    if (priceMatch) priceText = priceMatch[0];

                    let imageUrl = '';
                    const img = card.querySelector('img.product-image-photo, img');
                    if (img) imageUrl = img.src || img.getAttribute('data-src') || '';

                    results.push({ name, priceText, imageUrl, link });
                }
                return results;
            }""")

            print(f"[FLAVORWEST] Found {len(raw_products)} product cards")

            for card in raw_products:
                price = extract_price(card["priceText"])
                product = make_product(
                    name=card["name"],
                    price=price,
                    source="flavorwest",
                    link=card["link"],
                    image_url=card["imageUrl"],
                )
                results.append(product)
                if len(results) >= max_results:
                    break

        except Exception as exc:
            print(f"[FLAVORWEST] Error: {exc}")
            import traceback
            traceback.print_exc()
        finally:
            await browser.close()

    print(f"[FLAVORWEST] Returning {len(results)} results")
    return results

"""
Bulk Apothecary scraper — searches bulkapothecary.com for products.

DOM Structure (BigCommerce):
  - Search URL: /search.php?search_query={query}
  - Product cards: li.product or .card
  - Product name: second <a> link text (first is image link)
  - Price: innerText "Pricing Starting at: $X.XX" or "$X.XX"
  - Image: img.card-image from cdn11.bigcommerce.com
  - Link: first <a>[href] in the product card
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


async def search_bulkapothecary(
    query: str,
    max_results: int = 20,
    headful: bool = False,
    timeout: int = 60000,
) -> List[Dict[str, Any]]:
    """Search Bulk Apothecary for products matching *query*."""
    print(f"[BULKAPOTHECARY] Searching: {query}, headful={headful}")
    results: List[Dict[str, Any]] = []

    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)

        try:
            search_url = f"https://www.bulkapothecary.com/search.php?search_query={quote_plus(query)}"
            print(f"[BULKAPOTHECARY] Opening: {search_url}")
            await page.goto(search_url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))

            try:
                await page.wait_for_selector("li.product, .product .card", timeout=15000)
            except Exception:
                print("[BULKAPOTHECARY] Timeout waiting for product cards")

            await scroll_page(page)

            raw_products = await page.evaluate("""() => {
                const cards = document.querySelectorAll('li.product');
                const results = [];

                for (const card of cards) {
                    // Product name: find the link that has meaningful text (not "Quick view")
                    const links = card.querySelectorAll('a');
                    let name = '';
                    let link = '';
                    for (const a of links) {
                        const text = a.innerText.trim();
                        if (text && text.length > 3 && text !== 'Quick view' && text !== 'Choose Options' && text !== 'Add to Cart') {
                            name = text;
                            link = a.href || '';
                            break;
                        }
                    }
                    if (!name) continue;

                    // Price: from card text
                    const cardText = card.innerText || '';
                    let priceText = '';
                    const priceMatch = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    if (priceMatch) {
                        priceText = priceMatch[0];
                    }

                    // Image
                    let imageUrl = '';
                    const img = card.querySelector('img.card-image, img');
                    if (img) {
                        imageUrl = img.src || img.getAttribute('data-src') || '';
                    }

                    results.push({ name, priceText, imageUrl, link });
                }
                return results;
            }""")

            print(f"[BULKAPOTHECARY] Found {len(raw_products)} product cards")

            for card in raw_products:
                price = extract_price(card["priceText"])
                product = make_product(
                    name=card["name"],
                    price=price,
                    source="bulkapothecary",
                    link=card["link"],
                    image_url=card["imageUrl"],
                )
                results.append(product)
                if len(results) >= max_results:
                    break

        except Exception as exc:
            print(f"[BULKAPOTHECARY] Error: {exc}")
            import traceback
            traceback.print_exc()
        finally:
            await browser.close()

    print(f"[BULKAPOTHECARY] Returning {len(results)} results")
    return results

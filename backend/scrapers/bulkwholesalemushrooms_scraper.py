"""Bulk Wholesale Mushrooms scraper — WooCommerce site."""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_bulkwholesalemushrooms(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[BULKWHOLESALEMUSHROOMS] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://bulkwholesalemushrooms.com/?s={quote_plus(query)}&post_type=product"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))
            await scroll_page(page)
            raw = await page.evaluate("""() => {
                const cards = document.querySelectorAll('ul.products li.product, li.product, .woocommerce-loop-product');
                const results = [];
                for (const card of cards) {
                    const nameEl = card.querySelector('.woocommerce-loop-product__title, h2, h3');
                    const name = nameEl ? nameEl.innerText.trim() : '';
                    if (!name) continue;
                    let link = '';
                    const linkEl = card.querySelector('a.woocommerce-LoopProduct-link, a[href*="/product/"]');
                    if (linkEl) link = linkEl.href || '';
                    if (!link) { const a = card.querySelector('a'); if (a) link = a.href || ''; }
                    const cardText = card.innerText || '';
                    const pm = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    let imageUrl = '';
                    const img = card.querySelector('img');
                    if (img) imageUrl = img.src || '';
                    results.push({ name, priceText: pm ? pm[0] : '', imageUrl, link });
                }
                return results;
            }""")
            print(f"[BULKWHOLESALEMUSHROOMS] Found {len(raw)} product items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="bulkwholesalemushrooms", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[BULKWHOLESALEMUSHROOMS] Error: {e}")
        finally:
            await browser.close()
    print(f"[BULKWHOLESALEMUSHROOMS] Returning {len(results)} results")
    return results

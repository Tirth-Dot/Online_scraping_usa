"""Global Industrial scraper — searches globalindustrial.com for products."""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_globalindustrial(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[GLOBALINDUSTRIAL] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://www.globalindustrial.com/searchResult?q={quote_plus(query)}"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))
            await scroll_page(page)
            raw = await page.evaluate("""() => {
                const cards = document.querySelectorAll('.product-card, .product-item, [class*="product-listing"], [class*="productCard"], .product');
                const results = [];
                for (const card of cards) {
                    const links = card.querySelectorAll('a');
                    let name = '', link = '';
                    for (const a of links) {
                        const t = a.innerText.trim();
                        if (t && t.length > 5 && t.length < 200) { name = t; link = a.href || ''; break; }
                    }
                    if (!name) continue;
                    const cardText = card.innerText || '';
                    const pm = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    let imageUrl = '';
                    const img = card.querySelector('img');
                    if (img) imageUrl = img.src || '';
                    results.push({ name, priceText: pm ? pm[0] : '', imageUrl, link });
                }
                return results;
            }""")
            print(f"[GLOBALINDUSTRIAL] Found {len(raw)} product items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="globalindustrial", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[GLOBALINDUSTRIAL] Error: {e}")
        finally:
            await browser.close()
    print(f"[GLOBALINDUSTRIAL] Returning {len(results)} results")
    return results

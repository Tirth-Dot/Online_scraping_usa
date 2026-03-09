"""Exberry scraper — exberry.com — natural colors. Corporate site, may not have product search."""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_exberry(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[EXBERRY] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://exberry.com/?s={quote_plus(query)}"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))
            await scroll_page(page)
            raw = await page.evaluate("""() => {
                const cards = document.querySelectorAll('.product, article, .search-result, .entry, .post');
                const results = [];
                for (const card of cards) {
                    let name = '';
                    const h = card.querySelector('h2, h3, h4, .title');
                    if (h) name = h.innerText.trim();
                    if (!name) {
                        const links = card.querySelectorAll('a');
                        for (const a of links) { const t = a.innerText.trim(); if (t && t.length > 3) { name = t; break; } }
                    }
                    if (!name) continue;
                    let link = '';
                    const linkEl = card.querySelector('a');
                    if (linkEl) link = linkEl.href || '';
                    const cardText = card.innerText || '';
                    const pm = cardText.match(/[\\$\\u20AC]([\\d,]+\\.?\\d*)/);
                    let imageUrl = '';
                    const img = card.querySelector('img');
                    if (img) imageUrl = img.src || '';
                    results.push({ name, priceText: pm ? pm[0] : '', imageUrl, link });
                }
                return results;
            }""")
            print(f"[EXBERRY] Found {len(raw)} items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="exberry", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[EXBERRY] Error: {e}")
        finally:
            await browser.close()
    print(f"[EXBERRY] Returning {len(results)} results")
    return results

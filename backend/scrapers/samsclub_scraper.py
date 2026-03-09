"""Sam's Club scraper — searches samsclub.com for products."""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_samsclub(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[SAMSCLUB] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://www.samsclub.com/s/{quote_plus(query)}"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(4000, 7000))
            await scroll_page(page, scrolls=5, distance=600)
            raw = await page.evaluate("""() => {
                // Sam's Club uses [data-testid="productTile"] or sc-product-card
                const cards = document.querySelectorAll('[class*="sc-product-card"], [data-testid*="product"], [class*="ProductCard"]');
                const results = [];
                for (const card of cards) {
                    let name = '';
                    const nameEl = card.querySelector('[class*="sc-product-card-title"] span, [class*="ProductTitle"], h2 span, [class*="title"]');
                    if (nameEl) name = nameEl.innerText.trim();
                    if (!name) {
                        const links = card.querySelectorAll('a');
                        for (const a of links) { const t = a.innerText.trim(); if (t && t.length > 5 && t.length < 200) { name = t; break; } }
                    }
                    if (!name) continue;
                    let link = '';
                    const linkEl = card.querySelector('a[href*="/product/"], a[href*="/sams/"]');
                    if (linkEl) link = linkEl.href || '';
                    if (!link) { const anyLink = card.querySelector('a'); if (anyLink) link = anyLink.href || ''; }
                    if (link && !link.startsWith('http')) link = 'https://www.samsclub.com' + link;
                    const cardText = card.innerText || '';
                    const pm = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    let imageUrl = '';
                    const img = card.querySelector('img');
                    if (img) imageUrl = img.src || '';
                    results.push({ name, priceText: pm ? pm[0] : '', imageUrl, link });
                }
                return results;
            }""")
            print(f"[SAMSCLUB] Found {len(raw)} product items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="samsclub", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[SAMSCLUB] Error: {e}")
        finally:
            await browser.close()
    print(f"[SAMSCLUB] Returning {len(results)} results")
    return results

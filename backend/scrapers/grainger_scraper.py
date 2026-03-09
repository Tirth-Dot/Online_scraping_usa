"""Grainger scraper — searches grainger.com for industrial products."""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_grainger(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[GRAINGER] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://www.grainger.com/search?searchQuery={quote_plus(query)}"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(4000, 7000))
            await scroll_page(page, scrolls=5, distance=600)
            raw = await page.evaluate("""() => {
                // Grainger uses product-results with product cards
                const cards = document.querySelectorAll('[data-testid="product-card"], .product-card, [class*="ProductCard"], [class*="product-results"] > div');
                const results = [];
                for (const card of cards) {
                    const links = card.querySelectorAll('a');
                    let name = '', link = '';
                    for (const a of links) {
                        const t = a.innerText.trim();
                        if (t && t.length > 5 && t.length < 200 && !t.includes('Add to')) { name = t; link = a.href || ''; break; }
                    }
                    if (!name) continue;
                    if (link && !link.startsWith('http')) link = 'https://www.grainger.com' + link;
                    const cardText = card.innerText || '';
                    const pm = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    let imageUrl = '';
                    const img = card.querySelector('img');
                    if (img) imageUrl = img.src || '';
                    results.push({ name, priceText: pm ? pm[0] : '', imageUrl, link });
                }
                return results;
            }""")
            print(f"[GRAINGER] Found {len(raw)} product items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="grainger", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[GRAINGER] Error: {e}")
        finally:
            await browser.close()
    print(f"[GRAINGER] Returning {len(results)} results")
    return results

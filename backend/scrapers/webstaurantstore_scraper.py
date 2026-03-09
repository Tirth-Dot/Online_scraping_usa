"""WebstaurantStore scraper — Cloudflare-protected site with wait strategy."""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_webstaurantstore(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[WEBSTAURANTSTORE] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://www.webstaurantstore.com/search/{quote_plus(query)}.html"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(5000, 8000))
            
            # Check for Cloudflare challenge
            title = await page.title()
            if "moment" in title.lower():
                print("[WEBSTAURANTSTORE] Cloudflare challenge, waiting...")
                await page.wait_for_timeout(10000)
                title = await page.title()
                if "moment" in title.lower():
                    print("[WEBSTAURANTSTORE] Still blocked by Cloudflare")
                    await browser.close()
                    return results

            await scroll_page(page, scrolls=5, distance=600)
            raw = await page.evaluate("""() => {
                // WebstaurantStore uses #product_listing with product divs
                const cards = document.querySelectorAll('#product_listing > div, .ag-item, [data-testid="productBox"], div[id^="details_"]');
                const results = [];
                for (const card of cards) {
                    const nameEl = card.querySelector('a[data-testid="itemDescription"], .description a, a span[data-testid="itemDescription"]');
                    let name = nameEl ? nameEl.innerText.trim() : '';
                    if (!name) {
                        const links = card.querySelectorAll('a');
                        for (const a of links) { const t = a.innerText.trim(); if (t && t.length > 10) { name = t; break; } }
                    }
                    if (!name) continue;
                    let link = nameEl ? nameEl.closest('a')?.href || nameEl.href || '' : '';
                    if (!link) { const a = card.querySelector('a[href*="/"]'); if (a) link = a.href || ''; }
                    if (link && !link.startsWith('http')) link = 'https://www.webstaurantstore.com' + link;
                    const cardText = card.innerText || '';
                    const pm = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    let imageUrl = '';
                    const img = card.querySelector('img[data-src], img[src*="webstaurantstore"]');
                    if (img) imageUrl = img.getAttribute('data-src') || img.src || '';
                    if (!imageUrl) { const anyImg = card.querySelector('img'); if (anyImg) imageUrl = anyImg.src || ''; }
                    results.push({ name, priceText: pm ? pm[0] : '', imageUrl, link });
                }
                return results;
            }""")
            print(f"[WEBSTAURANTSTORE] Found {len(raw)} product items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="webstaurantstore", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[WEBSTAURANTSTORE] Error: {e}")
        finally:
            await browser.close()
    print(f"[WEBSTAURANTSTORE] Returning {len(results)} results")
    return results

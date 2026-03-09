"""
ClearBags scraper — searches clearbags.com for packaging products.
Note: Site uses Cloudflare, may block bots.
"""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_clearbags(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[CLEARBAGS] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://www.clearbags.com/search?q={quote_plus(query)}"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(5000, 8000))
            
            # Check for Cloudflare
            title = await page.title()
            if "moment" in title.lower() or "verify" in title.lower():
                print("[CLEARBAGS] Cloudflare detected, waiting longer...")
                await page.wait_for_timeout(10000)
            
            try:
                await page.wait_for_selector(".product-item, .product, .grid__item, .card-wrapper", timeout=15000)
            except Exception:
                print("[CLEARBAGS] Timeout waiting for product cards")
            await scroll_page(page)
            raw = await page.evaluate("""() => {
                const cards = document.querySelectorAll('.product-item, .product, .grid__item .card, .card-wrapper, product-card, .product-card');
                const results = [];
                for (const card of cards) {
                    const links = card.querySelectorAll('a');
                    let name = '', link = '';
                    for (const a of links) {
                        const t = a.innerText.trim(); const ti = a.getAttribute('title') || '';
                        if ((t && t.length > 3) || (ti && ti.length > 3)) { name = t || ti; link = a.href || ''; break; }
                    }
                    if (!name) continue;
                    const cardText = card.innerText || '';
                    let priceText = '';
                    const pm = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    if (pm) priceText = pm[0];
                    let imageUrl = '';
                    const img = card.querySelector('img');
                    if (img) { imageUrl = img.src || img.getAttribute('data-src') || ''; if (imageUrl.startsWith('//')) imageUrl = 'https:' + imageUrl; }
                    results.push({ name, priceText, imageUrl, link });
                }
                return results;
            }""")
            print(f"[CLEARBAGS] Found {len(raw)} product cards")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="clearbags", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[CLEARBAGS] Error: {e}")
        finally:
            await browser.close()
    print(f"[CLEARBAGS] Returning {len(results)} results")
    return results

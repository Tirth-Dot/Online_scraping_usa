"""
Home Depot scraper — searches homedepot.com for products.
Note: Home Depot has strong bot detection and may block headless browsers.
"""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_homedepot(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[HOMEDEPOT] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://www.homedepot.com/s/{quote_plus(query)}"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(4000, 7000))
            await scroll_page(page, scrolls=5, distance=600)
            
            raw = await page.evaluate("""() => {
                // Home Depot uses data-testid="product-pod"
                const cards = document.querySelectorAll('[data-testid="product-pod"], .product-pod, [class*="product-pod"]');
                const results = [];
                for (const card of cards) {
                    // Name: span in header link or data-testid="product-header"
                    let name = '';
                    const header = card.querySelector('[data-testid="product-header"] span, .product-header span, h2 span');
                    if (header) name = header.innerText.trim();
                    if (!name) {
                        const nameLink = card.querySelector('a[data-testid="product-header"]');
                        if (nameLink) name = nameLink.innerText.trim();
                    }
                    if (!name) continue;

                    let link = '';
                    const linkEl = card.querySelector('a[href*="/p/"]');
                    if (linkEl) link = linkEl.href || '';
                    if (link && !link.startsWith('http')) link = 'https://www.homedepot.com' + link;

                    const cardText = card.innerText || '';
                    let priceText = '';
                    const pm = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    if (pm) priceText = pm[0];

                    let imageUrl = '';
                    const img = card.querySelector('img[src*="images.thdstatic.com"], img');
                    if (img) imageUrl = img.src || '';

                    results.push({ name, priceText, imageUrl, link });
                }
                // Fallback: generic search
                if (results.length === 0) {
                    const allLinks = document.querySelectorAll('a[href*="/p/"]');
                    for (const a of allLinks) {
                        const name = a.innerText.trim();
                        if (name && name.length > 5 && name.length < 200) {
                            results.push({ name, priceText: '', imageUrl: '', link: a.href || '' });
                        }
                        if (results.length >= 20) break;
                    }
                }
                return results;
            }""")
            print(f"[HOMEDEPOT] Found {len(raw)} product items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="homedepot", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[HOMEDEPOT] Error: {e}")
        finally:
            await browser.close()
    print(f"[HOMEDEPOT] Returning {len(results)} results")
    return results

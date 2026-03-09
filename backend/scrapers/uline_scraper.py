"""
Uline scraper — searches uline.com for industrial/packaging products.
Note: Uline may have bot detection.
"""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_uline(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[ULINE] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://www.uline.com/BL/Search?keywords={quote_plus(query)}"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))
            await scroll_page(page)
            
            raw = await page.evaluate("""() => {
                // Uline product list items
                const cards = document.querySelectorAll('.product, .product-item, #ProductList .product, [class*="product"]');
                const results = [];
                // Fallback: Try finding divs/trs with $ and product links
                if (cards.length === 0) {
                    const allEls = document.querySelectorAll('div, tr, li');
                    for (const el of allEls) {
                        const text = el.innerText || '';
                        if (text.includes('$') && text.length > 20 && text.length < 500) {
                            const link = el.querySelector('a[href*="/Product"]') || el.querySelector('a[href*="/BL/"]');
                            const img = el.querySelector('img');
                            if (link) {
                                const name = link.innerText.trim();
                                if (name && name.length > 3) {
                                    const pm = text.match(/\\$([\\d,]+\\.?\\d*)/);
                                    results.push({
                                        name, priceText: pm ? pm[0] : '',
                                        imageUrl: img ? (img.src || '') : '',
                                        link: link.href || ''
                                    });
                                }
                            }
                        }
                        if (results.length >= 20) break;
                    }
                    return results;
                }
                for (const card of cards) {
                    const links = card.querySelectorAll('a');
                    let name = '', link = '';
                    for (const a of links) {
                        const t = a.innerText.trim();
                        if (t && t.length > 3) { name = t; link = a.href || ''; break; }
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
            print(f"[ULINE] Found {len(raw)} product items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="uline", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[ULINE] Error: {e}")
        finally:
            await browser.close()
    print(f"[ULINE] Returning {len(results)} results")
    return results

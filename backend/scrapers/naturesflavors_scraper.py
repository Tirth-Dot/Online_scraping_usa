"""
Nature's Flavors scraper — searches account.naturesflavors.com for products.
This site may require authentication. Uses Shopify-like search.
"""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_naturesflavors(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[NATURESFLAVORS] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://account.naturesflavors.com/search?q={quote_plus(query)}"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))
            try:
                await page.wait_for_selector(".product-card, .product, .grid__item, .card-wrapper", timeout=15000)
            except Exception:
                print("[NATURESFLAVORS] Timeout waiting for product cards")
            await scroll_page(page)
            raw = await page.evaluate("""() => {
                const cards = document.querySelectorAll('.product-card, product-card, .card-wrapper, .grid__item .card');
                const results = [];
                for (const card of cards) {
                    const links = card.querySelectorAll('a');
                    let name = '', link = '';
                    for (const a of links) {
                        const t = a.innerText.trim();
                        if (t && t.length > 3) { name = t; link = a.href || ''; break; }
                    }
                    if (!name) { const titleEl = card.querySelector('[title]'); if (titleEl) { name = titleEl.getAttribute('title'); link = titleEl.href || ''; } }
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
            print(f"[NATURESFLAVORS] Found {len(raw)} product cards")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="naturesflavors", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[NATURESFLAVORS] Error: {e}")
        finally:
            await browser.close()
    print(f"[NATURESFLAVORS] Returning {len(results)} results")
    return results

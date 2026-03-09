"""FH Packaging scraper — fhpkg.com — Shopify/WooCommerce packaging site."""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_fhpkg(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[FHPKG] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            # Try Shopify search first
            url = f"https://fhpkg.com/search?q={quote_plus(query)}"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))
            
            # Check if 404 and try alternate search
            title = await page.title()
            if "404" in title or "not found" in title.lower():
                url = f"https://fhpkg.com/?s={quote_plus(query)}&post_type=product"
                await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
                await page.wait_for_timeout(random.randint(3000, 5000))
            
            await scroll_page(page)
            raw = await page.evaluate("""() => {
                const cards = document.querySelectorAll(
                    '.product-card, product-card, .card-wrapper, .grid__item .card, ' +
                    'li.product, .product-item, .woocommerce-loop-product'
                );
                const results = [];
                for (const card of cards) {
                    const links = card.querySelectorAll('a');
                    let name = '', link = '';
                    for (const a of links) {
                        const t = a.innerText.trim();
                        const ti = a.getAttribute('title') || '';
                        if ((t && t.length > 3 && t.length < 200) || (ti && ti.length > 3)) {
                            name = t || ti; link = a.href || ''; break;
                        }
                    }
                    if (!name) { const h = card.querySelector('h2, h3, .woocommerce-loop-product__title'); if (h) name = h.innerText.trim(); }
                    if (!name) continue;
                    if (link && link.startsWith('//')) link = 'https:' + link;
                    const cardText = card.innerText || '';
                    const pm = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    let imageUrl = '';
                    const img = card.querySelector('img');
                    if (img) { imageUrl = img.src || ''; if (imageUrl.startsWith('//')) imageUrl = 'https:' + imageUrl; }
                    results.push({ name, priceText: pm ? pm[0] : '', imageUrl, link });
                }
                return results;
            }""")
            print(f"[FHPKG] Found {len(raw)} product items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="fhpkg", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[FHPKG] Error: {e}")
        finally:
            await browser.close()
    print(f"[FHPKG] Returning {len(results)} results")
    return results

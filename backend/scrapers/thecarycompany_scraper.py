"""
The Cary Company scraper — uses Algolia instant search.

DOM structure (confirmed via inspection):
  - Search URL: /catalogsearch/result/?q={query}
  - Product cards: li.ais-Hits-item > div.item.product.product-item
  - Product name: h2.product-name > a.result (text content)
  - Price: meta[itemprop="price"][content] or text "$0.282 ea."
  - Image: img inside the card  
  - Link: a.result[href]
"""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_thecarycompany(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[THECARYCOMPANY] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://www.thecarycompany.com/catalogsearch/result/?q={quote_plus(query)}"
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(4000, 7000))
            
            # Wait for Algolia results
            try:
                await page.wait_for_selector("li.ais-Hits-item, .ais-Hits-item", timeout=15000)
            except Exception:
                print("[THECARYCOMPANY] Timeout waiting for Algolia results")
            
            await scroll_page(page)
            
            raw = await page.evaluate("""() => {
                const cards = document.querySelectorAll('li.ais-Hits-item, .ais-Hits-item');
                const results = [];
                
                for (const card of cards) {
                    // Product name from h2.product-name > a.result
                    const nameEl = card.querySelector('h2.product-name a.result, h2 a.result, .product-name a');
                    const name = nameEl ? nameEl.innerText.trim() : '';
                    if (!name) continue;
                    
                    // Link
                    let link = nameEl ? nameEl.href : '';
                    
                    // Price from meta[itemprop="price"] or from text
                    let price = '';
                    const priceMeta = card.querySelector('meta[itemprop="price"]');
                    if (priceMeta) {
                        price = '$' + priceMeta.getAttribute('content');
                    } else {
                        const cardText = card.innerText || '';
                        const pm = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                        if (pm) price = pm[0];
                    }
                    
                    // Image
                    let imageUrl = '';
                    const img = card.querySelector('img');
                    if (img) imageUrl = img.src || img.getAttribute('data-src') || '';
                    
                    results.push({ name, priceText: price, imageUrl, link });
                }
                return results;
            }""")
            
            print(f"[THECARYCOMPANY] Found {len(raw)} product items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="thecarycompany", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[THECARYCOMPANY] Error: {e}")
        finally:
            await browser.close()
    print(f"[THECARYCOMPANY] Returning {len(results)} results")
    return results

"""
LorAnn Oils scraper — searches lorannoils.com for flavoring oils.

Site uses Dynamicweb CMS (NOT Magento/Shopify).
Search URL: /Default.aspx?ID=149&q={query}
"""

import asyncio, re, random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright
from backend.scrapers.scraper_base import (launch_browser, new_context, new_stealth_page, scroll_page, extract_price, make_product)

async def search_lorannoils(query: str, max_results: int = 20, headful: bool = False, timeout: int = 60000) -> List[Dict[str, Any]]:
    print(f"[LORANNOILS] Searching: {query}")
    results = []
    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)
        try:
            url = f"https://www.lorannoils.com/Default.aspx?ID=149&q={quote_plus(query)}"
            print(f"[LORANNOILS] Opening: {url}")
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(4000, 7000))
            await scroll_page(page)
            
            raw = await page.evaluate("""() => {
                // Dynamicweb usually uses product list items or grid items
                // Try multiple common selectors
                const selectors = [
                    '.product-list-item', '.product-grid-item', '.product-item',
                    '.product', '.product-card', 'li.product',
                    '[itemtype="http://schema.org/Product"]',
                    '.js-product', '.product-list__item',
                ];
                let cards = null;
                for (const sel of selectors) {
                    const items = document.querySelectorAll(sel);
                    if (items.length > 0) { cards = items; break; }
                }
                
                // Fallback: find elements with $ prices
                if (!cards || cards.length === 0) {
                    const all = document.querySelectorAll('div, li, article');
                    const found = [];
                    for (const el of all) {
                        const t = el.innerText || '';
                        if (t.includes('$') && t.length > 15 && t.length < 400) {
                            const img = el.querySelector('img');
                            const link = el.querySelector('a');
                            if (img && link) {
                                found.push(el);
                            }
                        }
                        if (found.length >= 20) break;
                    }
                    cards = found;
                }
                
                const results = [];
                if (!cards) return results;
                
                for (const card of cards) {
                    const links = card.querySelectorAll('a');
                    let name = '', link = '';
                    for (const a of links) {
                        const t = a.innerText.trim();
                        if (t && t.length > 3 && t.length < 200) { name = t; link = a.href || ''; break; }
                    }
                    if (!name) continue;
                    const cardText = card.innerText || '';
                    const pm = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    let imageUrl = '';
                    const img = card.querySelector('img');
                    if (img) imageUrl = img.src || img.getAttribute('data-src') || '';
                    results.push({ name, priceText: pm ? pm[0] : '', imageUrl, link });
                }
                return results;
            }""")
            
            print(f"[LORANNOILS] Found {len(raw)} product items")
            for card in raw:
                price = extract_price(card["priceText"])
                results.append(make_product(name=card["name"], price=price, source="lorannoils", link=card["link"], image_url=card["imageUrl"]))
                if len(results) >= max_results: break
        except Exception as e:
            print(f"[LORANNOILS] Error: {e}")
        finally:
            await browser.close()
    print(f"[LORANNOILS] Returning {len(results)} results")
    return results

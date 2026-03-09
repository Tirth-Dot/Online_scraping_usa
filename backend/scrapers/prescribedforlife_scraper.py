"""
Prescribed For Life scraper — searches prescribedforlife.com for products.

DOM Structure (Shopify Dawn theme):
  - Product cards: .card-wrapper.product-card-wrapper (inside li.grid__item)
  - Product name: a.full-unstyled-link text (second link in card)
  - Price: innerText contains "From $X.XX" or "From Rs. X,XXX.XX INR"
  - Image: img.motion-reduce with srcset from cdn/shop/
  - Link: a.full-unstyled-link href (links to /products/...)
"""

import asyncio
import re
import random
from typing import List, Dict, Any
from urllib.parse import quote_plus
from playwright.async_api import async_playwright

from backend.scrapers.scraper_base import (
    launch_browser, new_context, new_stealth_page,
    scroll_page, extract_price, make_product,
)


async def search_prescribedforlife(
    query: str,
    max_results: int = 20,
    headful: bool = False,
    timeout: int = 60000,
) -> List[Dict[str, Any]]:
    """Search Prescribed For Life for products matching *query*."""
    print(f"[PRESCRIBEDFORLIFE] Searching: {query}, headful={headful}")
    results: List[Dict[str, Any]] = []

    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)

        try:
            search_url = f"https://prescribedforlife.com/search?q={quote_plus(query)}"
            print(f"[PRESCRIBEDFORLIFE] Opening: {search_url}")
            await page.goto(search_url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))

            try:
                await page.wait_for_selector(".product-card-wrapper, .card-wrapper", timeout=15000)
            except Exception:
                print("[PRESCRIBEDFORLIFE] Timeout waiting for product cards")

            await scroll_page(page)

            raw_products = await page.evaluate("""() => {
                const cards = document.querySelectorAll('.product-card-wrapper, .card-wrapper.product-card-wrapper');
                const results = [];

                for (const card of cards) {
                    // Product name: from the second <a class="full-unstyled-link"> (first is image link)
                    const nameLinks = card.querySelectorAll('a.full-unstyled-link');
                    let name = '';
                    let link = '';
                    for (const a of nameLinks) {
                        const text = a.innerText.trim();
                        if (text && text.length > 3) {
                            name = text;
                            link = a.href || '';
                            break;
                        }
                    }
                    if (!name && nameLinks.length > 0) {
                        // Fallback: first link with text
                        link = nameLinks[0].href || '';
                    }
                    if (!name) continue;

                    if (link && !link.startsWith('http')) {
                        link = 'https://prescribedforlife.com' + link;
                    }
                    if (link) {
                        try { link = link.split('?')[0]; } catch(e) {}
                    }

                    // Price: extract from card text
                    const cardText = card.innerText || '';
                    let priceText = '';
                    // Try USD format first: $X.XX
                    let priceMatch = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    if (priceMatch) {
                        priceText = priceMatch[0];
                    } else {
                        // Fallback: Rs. or INR format (convert or skip)
                        priceMatch = cardText.match(/Rs\\.\\s*([\\d,]+\\.?\\d*)/);
                        if (priceMatch) {
                            // Store the INR value — will be handled as-is
                            priceText = priceMatch[0];
                        }
                    }

                    // Image
                    let imageUrl = '';
                    const img = card.querySelector('img');
                    if (img) {
                        let src = img.src || '';
                        if (src.startsWith('//')) src = 'https:' + src;
                        // Get a good resolution
                        if (src.includes('width=')) {
                            src = src.replace(/width=\\d+/, 'width=400');
                        }
                        imageUrl = src;
                    }

                    results.push({ name, priceText, imageUrl, link });
                }
                return results;
            }""")

            print(f"[PRESCRIBEDFORLIFE] Found {len(raw_products)} product cards")

            for card in raw_products:
                price = extract_price(card["priceText"])
                product = make_product(
                    name=card["name"],
                    price=price,
                    source="prescribedforlife",
                    link=card["link"],
                    image_url=card["imageUrl"],
                )
                results.append(product)
                if len(results) >= max_results:
                    break

        except Exception as exc:
            print(f"[PRESCRIBEDFORLIFE] Error: {exc}")
            import traceback
            traceback.print_exc()
        finally:
            await browser.close()

    print(f"[PRESCRIBEDFORLIFE] Returning {len(results)} results")
    return results

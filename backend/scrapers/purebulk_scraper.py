"""
PureBulk scraper — searches purebulk.com for bulk supplements.

DOM Structure (Shopify theme):
  - Product cards: <product-card> or .product-card
  - Product name: a.product-featured-image-link[title]
  - Price: innerText of product-card contains "From $X.XX" or "$X.XX"
  - Product image: img inside product-card, src from purebulk.com/cdn/shop/
  - Product link: a.product-featured-image-link[href]
  - Stock: "{N} items left" in innerText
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


async def search_purebulk(
    query: str,
    max_results: int = 20,
    headful: bool = False,
    timeout: int = 60000,
) -> List[Dict[str, Any]]:
    """Search PureBulk for products matching *query*."""
    print(f"[PUREBULK] Searching: {query}, headful={headful}")
    results: List[Dict[str, Any]] = []

    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)

        try:
            search_url = f"https://purebulk.com/search?q={quote_plus(query)}"
            print(f"[PUREBULK] Opening: {search_url}")
            await page.goto(search_url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))

            # Wait for product cards to load
            try:
                await page.wait_for_selector("product-card, .product-card", timeout=15000)
            except Exception:
                print("[PUREBULK] Timeout waiting for product cards")

            await scroll_page(page)

            # Extract products using the actual PureBulk Shopify DOM
            raw_products = await page.evaluate("""() => {
                const cards = document.querySelectorAll('product-card, .product-card');
                const results = [];

                for (const card of cards) {
                    // Product name: from the title attribute of the main link
                    const mainLink = card.querySelector('a.product-featured-image-link');
                    const name = mainLink ? (mainLink.getAttribute('title') || '').trim() : '';
                    if (!name) continue;

                    // Product link
                    let link = mainLink ? mainLink.getAttribute('href') : '';
                    if (link && !link.startsWith('http')) {
                        link = 'https://purebulk.com' + link;
                    }
                    // Clean up URL params
                    if (link) {
                        try { link = link.split('?')[0]; } catch(e) {}
                    }

                    // Price: extract from innerText (e.g., "From $6.50" or "$11.50")
                    const cardText = card.innerText || '';
                    let priceText = '';
                    const priceMatch = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    if (priceMatch) {
                        priceText = priceMatch[0];
                    }

                    // Image: find img inside the card
                    let imageUrl = '';
                    const imgs = card.querySelectorAll('img');
                    for (const img of imgs) {
                        let src = img.src || img.getAttribute('data-src') || '';
                        if (src && src.includes('cdn/shop/')) {
                            // Get a decent resolution version
                            if (src.startsWith('//')) src = 'https:' + src;
                            // Try to get a reasonable width
                            if (src.includes('width=')) {
                                src = src.replace(/width=\\d+/, 'width=400');
                            }
                            imageUrl = src;
                            break;
                        }
                    }

                    // Stock info
                    const stockMatch = cardText.match(/(\\d+)\\s+items?\\s+left/i);
                    const inStock = stockMatch ? parseInt(stockMatch[1]) > 0 : true;

                    results.push({ name, priceText, imageUrl, link, inStock });
                }
                return results;
            }""")

            print(f"[PUREBULK] Found {len(raw_products)} product cards")

            for card in raw_products:
                price = extract_price(card["priceText"])
                product = make_product(
                    name=card["name"],
                    price=price,
                    source="purebulk",
                    link=card["link"],
                    image_url=card["imageUrl"],
                    in_stock=card.get("inStock", True),
                )
                results.append(product)
                if len(results) >= max_results:
                    break

        except Exception as exc:
            print(f"[PUREBULK] Error: {exc}")
            import traceback
            traceback.print_exc()
        finally:
            await browser.close()

    print(f"[PUREBULK] Returning {len(results)} results")
    return results

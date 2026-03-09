"""
BulkSupplements scraper — searches bulksupplements.com for products.

DOM Structure (Shopify theme with custom product-card web component):
  - Product cards: <product-card> with handle attribute
  - Product name: a.bold text inside card
  - Price: innerText contains "From $14.97 USD" or "$14.97 USD"
  - Image: img.product-card__image with src from cdn/shop/
  - Link: first <a> inside .product-card__figure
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


async def search_bulksupplements(
    query: str,
    max_results: int = 20,
    headful: bool = False,
    timeout: int = 60000,
) -> List[Dict[str, Any]]:
    """Search BulkSupplements for products matching *query*."""
    print(f"[BULKSUPPLEMENTS] Searching: {query}, headful={headful}")
    results: List[Dict[str, Any]] = []

    async with async_playwright() as p:
        browser = await launch_browser(p, headful)
        context = await new_context(browser)
        page = await new_stealth_page(context)

        try:
            search_url = f"https://www.bulksupplements.com/search?q={quote_plus(query)}"
            print(f"[BULKSUPPLEMENTS] Opening: {search_url}")
            await page.goto(search_url, wait_until="domcontentloaded", timeout=timeout)
            await page.wait_for_timeout(random.randint(3000, 5000))

            try:
                await page.wait_for_selector("product-card, .product-card", timeout=15000)
            except Exception:
                print("[BULKSUPPLEMENTS] Timeout waiting for product cards")

            await scroll_page(page)

            raw_products = await page.evaluate("""() => {
                const cards = document.querySelectorAll('product-card, .product-card');
                const results = [];

                for (const card of cards) {
                    // Product name: from the <a class="bold"> text
                    const nameLink = card.querySelector('a.bold');
                    const name = nameLink ? nameLink.innerText.trim() : '';
                    if (!name) continue;

                    // Product link: from the first <a> in .product-card__figure or from nameLink
                    let link = '';
                    const figLink = card.querySelector('.product-card__figure a');
                    if (figLink) {
                        link = figLink.href || '';
                    } else if (nameLink) {
                        link = nameLink.href || '';
                    }
                    if (link && !link.startsWith('http')) {
                        link = 'https://www.bulksupplements.com' + link;
                    }
                    // Clean up tracking params
                    if (link) {
                        try { link = link.split('?')[0]; } catch(e) {}
                    }

                    // Price: extract from card innerText
                    const cardText = card.innerText || '';
                    let priceText = '';
                    // Match "$14.97" pattern (may include "From" prefix and "USD" suffix)
                    const priceMatch = cardText.match(/\\$([\\d,]+\\.?\\d*)/);
                    if (priceMatch) {
                        priceText = priceMatch[0];
                    }

                    // Image: from img.product-card__image
                    let imageUrl = '';
                    const img = card.querySelector('img.product-card__image, img');
                    if (img) {
                        let src = img.src || img.getAttribute('data-src') || '';
                        if (src.startsWith('//')) src = 'https:' + src;
                        if (src.includes('width=')) {
                            src = src.replace(/width=\\d+/, 'width=400');
                        }
                        imageUrl = src;
                    }

                    // Reviews count (bonus info)
                    const ratingLink = card.querySelector('a.rating');
                    const reviewCount = ratingLink ? ratingLink.getAttribute('title') || '' : '';

                    results.push({ name, priceText, imageUrl, link, reviewCount });
                }
                return results;
            }""")

            print(f"[BULKSUPPLEMENTS] Found {len(raw_products)} product cards")

            for card in raw_products:
                price = extract_price(card["priceText"])
                product = make_product(
                    name=card["name"],
                    price=price,
                    source="bulksupplements",
                    link=card["link"],
                    image_url=card["imageUrl"],
                )
                results.append(product)
                if len(results) >= max_results:
                    break

        except Exception as exc:
            print(f"[BULKSUPPLEMENTS] Error: {exc}")
            import traceback
            traceback.print_exc()
        finally:
            await browser.close()

    print(f"[BULKSUPPLEMENTS] Returning {len(results)} results")
    return results

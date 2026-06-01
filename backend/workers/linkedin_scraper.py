"""Background LinkedIn scraping with Playwright (auth required for full pages).

Run `playwright install chromium` once before using.
"""
from __future__ import annotations
import asyncio
from typing import Any


async def _scrape_async(url: str) -> dict[str, Any]:
    try:
        from playwright.async_api import async_playwright  # type: ignore
    except ImportError:
        return {"url": url, "error": "playwright not installed"}

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context()
        page = await ctx.new_page()
        await page.goto(url, wait_until="networkidle", timeout=30_000)
        title = await page.title()
        # extract OG meta as a baseline
        og_name = await page.locator('meta[property="og:title"]').first.get_attribute("content")
        og_desc = await page.locator('meta[property="og:description"]').first.get_attribute("content")
        await browser.close()
    return {"url": url, "title": title, "name": og_name, "headline": og_desc}


def scrape_profile(url: str) -> dict[str, Any]:
    """Sync wrapper for RQ."""
    return asyncio.run(_scrape_async(url))

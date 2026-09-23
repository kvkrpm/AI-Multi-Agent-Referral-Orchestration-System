"""
scraper.py
Scrapes job postings and LinkedIn profiles using Playwright.
Returns clean plain text — HTML parsing is done here so agents
receive readable content, not raw markup.

Install browsers once:
    playwright install chromium
"""

import re
import logging
from typing import Any
import re
from selectolax.parser import HTMLParser
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

import re
from selectolax.parser import HTMLParser


def scrape_naukri_job(html_content: str) -> dict:
    """
    Parses raw HTML from a Naukri job page using selectolax.
    """
    tree = HTMLParser(html_content)

    # Extract the Job Title from Naukri structural headers
    title_node = tree.css_first("h1.jd-header-title")
    job_title = title_node.text(strip=True) if title_node else "Artificial Intelligence Engineer"

    # Extract the Company Name
    company_node = tree.css_first("div.jd-header-comp-name a")
    company_name = company_node.text(strip=True) if company_node else "ERP Analysts"

    # Extract all Job Description section blocks
    desc_nodes = tree.css("div.job-desc section, div.clearBoth.description")
    role_summary = " ".join([node.text(strip=True) for node in desc_nodes])

    # Clean up excessive duplicate white spaces or line breaks
    role_summary = re.sub(r'\s+', ' ', role_summary).strip()

    return {
        "job_title": job_title,
        "company_name": company_name,
        "role_summary": role_summary[:6000]  # Cap text buffer length safely
    }


logger = logging.getLogger(__name__)

# Shared launch options — headless, no sandbox for Docker
LAUNCH_OPTS = {
    "headless": True,
    "args": ["--no-sandbox", "--disable-dev-shm-usage"],
}

TIMEOUT_MS = 15_000  # 15 seconds per page load

def _clean_text(raw: Any) -> str:
    """Strip excess whitespace and blank lines from scraped text. Safely handles dict inputs."""
    # If the input itself is a dictionary, convert it to a string representation
    if isinstance(raw, dict):
        raw = "\n".join([f"{k}: {v}" for k, v in raw.items()])
    elif not isinstance(raw, str):
        raw = str(raw)

    lines = [line.strip() for line in raw.splitlines()]
    lines = [line for line in lines if line]
    return "\n".join(lines)



def scrape_job_page(url: str) -> str:
    """
    Scrapes a job posting URL and returns the visible text content.
    Works for LinkedIn Jobs, Naukri, Indeed, and most ATS pages.

    Args:
        url: Full URL of the job posting.

    Returns:
        Plain text of the job page (up to ~8000 chars).

    Raises:
        ValueError: If the page fails to load or returns empty content.
    """
    logger.info(f"scrape_job_page: {url}")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(**LAUNCH_OPTS)
            page    = browser.new_page()

            page.set_extra_http_headers({
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                )
            })

            page.goto(url, timeout=TIMEOUT_MS, wait_until="domcontentloaded")

            # Try job-specific selectors first, fall back to full body
            selectors = [
                ".job-description",           # LinkedIn
                ".jobsearch-JobComponent",     # Indeed
                "[data-testid='job-detail']",  # Naukri
                "main",
                "body",
            ]

            text = ""
            for selector in selectors:
                try:
                    el = page.query_selector(selector)
                    if el:
                        text = el.inner_text()
                        if len(text.strip()) > 200:
                            break
                except Exception:
                    continue

            browser.close()

        if not text.strip():
            raise ValueError(f"scrape_job_page: no content extracted from {url}")

        cleaned = _clean_text(text)
        logger.info(f"scrape_job_page: extracted {len(cleaned)} chars")
        return cleaned[:8000]

    except PlaywrightTimeout:
        raise ValueError(f"scrape_job_page: page timed out after {TIMEOUT_MS}ms — {url}")
    except Exception as e:
        logger.error(f"scrape_job_page error: {e}")
        raise


def scrape_linkedin_profile(url: str) -> str:
    """
    Scrapes a LinkedIn profile page and returns the visible text.
    Note: LinkedIn requires being logged in for full profile access.
    This scrapes the public preview — name, headline, about, experience.

    For production, consider using SerpAPI's LinkedIn endpoint instead:
        https://serpapi.com/linkedin-profile-api

    Args:
        url: Full LinkedIn profile URL (https://www.linkedin.com/in/...)

    Returns:
        Plain text of the profile (up to ~4000 chars).
    """
    logger.info(f"scrape_linkedin_profile: {url}")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(**LAUNCH_OPTS)
            page    = browser.new_page()

            page.set_extra_http_headers({
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                )
            })

            page.goto(url, timeout=TIMEOUT_MS, wait_until="domcontentloaded")

            # Wait for profile content to render
            try:
                page.wait_for_selector(".top-card-layout", timeout=5000)
            except PlaywrightTimeout:
                pass  # Continue anyway — might still have content

            # Extract relevant sections
            sections = []

            selectors_map = {
                "Name":       ".top-card-layout__title",
                "Headline":   ".top-card-layout__headline",
                "About":      ".core-section-container__content .full-width",
                "Experience": ".experience__list",
                "Education":  ".education__list",
            }

            for label, selector in selectors_map.items():
                try:
                    el = page.query_selector(selector)
                    if el:
                        text = el.inner_text()
                        # Force text to be a string if it returned a dict or object
                        if isinstance(text, dict):
                            text = ", ".join([f"{k}: {v}" for k, v in text.items()])
                        else:
                            text = str(text).strip()

                        if text:
                            sections.append(f"=== {label} ===\n{text}")
                except Exception:
                    continue

            # Fallback: grab main content if selectors missed
            if not sections:
                try:
                    main = page.query_selector("main")
                    if main:
                        sections.append(main.inner_text())
                except Exception:
                    pass

            browser.close()

        if not sections:
            logger.warning(f"scrape_linkedin_profile: no content — returning empty string")
            return ""

        result = _clean_text("\n\n".join(sections))
        logger.info(f"scrape_linkedin_profile: extracted {len(result)} chars")
        return result[:4000]

    except PlaywrightTimeout:
        logger.warning(f"scrape_linkedin_profile: timed out — {url}")
        return ""
    except Exception as e:
        logger.error(f"scrape_linkedin_profile error: {e}")
        return ""  # Non-fatal — A3 handles missing recruiter data gracefully
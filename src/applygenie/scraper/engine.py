"""High-performance, deep job scraping and extraction engine.

Features:
- Intelligent per-domain rate limiting and exponential backoff retry.
- Concurrent batch scraping with asyncio Semaphore.
- Seamless fallback across ATS and generic web scrapers.
- Pagination handling for career portals.
- Clean synchronous and asynchronous public APIs.
"""

from __future__ import annotations

import asyncio
import html
import ipaddress
import logging
import os
import random
import re
import socket
import time
from urllib.parse import urlparse

import httpx

from applygenie import config
from applygenie.scraper.models import (
    CareerListingsResult,
    JobPosting,
    ScrapeBatchResult,
)
from applygenie.scraper.parsers import (
    parse_career_listings,
    parse_job_html,
)

logger = logging.getLogger("applygenie.scraper.engine")

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36"
)

DEFAULT_HEADERS = {
    "User-Agent": DEFAULT_USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Sec-Ch-Ua": '"Chromium";v="129", "Not=A?Brand";v="24", "Google Chrome";v="129"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
}


class ScraperException(Exception):
    """Base exception for scraping operations."""
    pass


class NetworkScrapeError(ScraperException):
    """Network connection or HTTP error during scraping."""
    pass


class RateLimitExceededError(ScraperException):
    """Remote server returned 429 Too Many Requests."""
    pass


def is_http_url(text: str) -> bool:
    """Return True when text is a single HTTP/HTTPS URL string."""
    if not text or not isinstance(text, str):
        return False
    stripped = text.strip()
    if "\n" in stripped or " " in stripped:
        return False
    parsed = urlparse(stripped)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


_METADATA_HOSTS = {"169.254.169.254", "metadata.google.internal", "100.100.100.200"}


def validate_scrape_url(url: str, allow_private: bool = False) -> None:
    """Validate URL scheme and guard against SSRF to internal/metadata endpoints."""
    if not url or not isinstance(url, str):
        raise ValueError(f"Invalid job URL: {url}")
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise ValueError(f"Invalid job URL scheme (only http/https supported): {url}")

    hostname = parsed.hostname.lower().strip("[]")
    if hostname in _METADATA_HOSTS:
        raise ValueError(f"Blocked metadata endpoint URL: {url}")

    env_allow = os.getenv("APPLYGENIE_ALLOW_PRIVATE_URLS", "").lower() in ("true", "1", "yes")
    allow_priv = allow_private or env_allow or config.SCRAPER_ALLOW_PRIVATE_URLS

    # Check literal IP first
    try:
        ip_obj = ipaddress.ip_address(hostname)
        if ip_obj.is_link_local:
            raise ValueError(f"Blocked link-local address: {url}")
        if not allow_priv and (ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved or ip_obj.is_multicast):
            raise ValueError(f"Blocked private/loopback URL (SSRF protection): {url}")
        return
    except ValueError as exc:
        if "Blocked" in str(exc):
            raise

    if not allow_priv:
        if hostname in ("localhost",) or hostname.endswith((".local", ".internal")):
            raise ValueError(f"Blocked local/internal hostname (SSRF protection): {url}")
        try:
            infos = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
            for info in infos:
                resolved_ip = info[4][0].split("%")[0]
                ip_obj = ipaddress.ip_address(resolved_ip)
                if ip_obj.is_link_local or ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved:
                    raise ValueError(f"Blocked URL resolving to private/loopback IP ({resolved_ip}): {url}")
        except socket.gaierror:
            pass  # Let httpx handle DNS resolution failure during fetch


class JobScraperEngine:
    """Production-grade asynchronous job scraping engine with HTTP/2 pooling, rate limiting, and batch support."""

    def __init__(
        self,
        timeout: float | None = None,
        max_retries: int | None = None,
        rate_limit_delay: float | None = None,
        headers: dict[str, str] | None = None,
        allow_private_urls: bool | None = None,
    ):
        self.timeout = timeout if timeout is not None else config.SCRAPER_TIMEOUT
        self.max_retries = max_retries if max_retries is not None else config.SCRAPER_MAX_RETRIES
        self.rate_limit_delay = rate_limit_delay if rate_limit_delay is not None else config.SCRAPER_RATE_LIMIT_DELAY
        self.allow_private_urls = allow_private_urls if allow_private_urls is not None else config.SCRAPER_ALLOW_PRIVATE_URLS
        self.headers = headers or DEFAULT_HEADERS.copy()
        self._domain_last_request: dict[str, float] = {}
        self._lock = asyncio.Lock()
        self._clients: dict[int, httpx.AsyncClient] = {}

    def _get_client(self) -> httpx.AsyncClient:
        """Return a pooled HTTP/2 AsyncClient bound to the current event loop."""
        loop_id = id(asyncio.get_running_loop())
        client = self._clients.get(loop_id)
        if client is None or client.is_closed:
            client = httpx.AsyncClient(
                headers=self.headers,
                follow_redirects=True,
                timeout=self.timeout,
                verify=True,
                http2=True,
            )
            self._clients[loop_id] = client
        return client

    async def aclose(self) -> None:
        """Close any pooled HTTP clients."""
        for client in list(self._clients.values()):
            if not client.is_closed:
                await client.aclose()
        self._clients.clear()

    async def _throttle_domain(self, domain: str) -> None:
        """Enforce domain-specific minimum delay between requests."""
        async with self._lock:
            now = time.time()
            last_time = self._domain_last_request.get(domain, 0.0)
            elapsed = now - last_time
            if elapsed < self.rate_limit_delay:
                sleep_time = self.rate_limit_delay - elapsed + random.uniform(0.05, 0.15)
                await asyncio.sleep(sleep_time)
            self._domain_last_request[domain] = time.time()

    async def fetch_html(self, url: str) -> str:
        """Fetch webpage HTML using pooled HTTP/2 client with retries and exponential backoff."""
        validate_scrape_url(url, allow_private=self.allow_private_urls)
        domain = urlparse(url).netloc.lower()
        await self._throttle_domain(domain)

        attempt = 0
        last_exception: Exception | None = None
        client = self._get_client()

        while attempt < self.max_retries:
            attempt += 1
            try:
                response = await client.get(url)

                if response.status_code == 429:
                    wait_sec = (2 ** attempt) + random.uniform(0.5, 1.5)
                    logger.warning(f"Rate limited (429) for {url}. Backing off {wait_sec:.1f}s...")
                    await asyncio.sleep(wait_sec)
                    continue

                response.raise_for_status()
                return response.text

            except httpx.HTTPStatusError as e:
                last_exception = e
                if e.response.status_code in (500, 502, 503, 504):
                    wait_sec = (1.5 ** attempt) + random.uniform(0.2, 0.8)
                    logger.debug(f"HTTP {e.response.status_code} on {url}, retrying in {wait_sec:.1f}s...")
                    await asyncio.sleep(wait_sec)
                    continue
                else:
                    raise NetworkScrapeError(f"HTTP error {e.response.status_code} fetching {url}") from e

            except (httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout) as e:
                last_exception = e
                wait_sec = (1.5 ** attempt) + random.uniform(0.2, 0.8)
                logger.debug(f"Network error on {url}: {e}, retrying in {wait_sec:.1f}s...")
                await asyncio.sleep(wait_sec)
                continue

            except Exception as e:
                raise NetworkScrapeError(f"Unexpected error fetching {url}: {e}") from e

        raise NetworkScrapeError(f"Failed to fetch {url} after {self.max_retries} attempts. Last error: {last_exception}")

    async def scrape_job(self, url: str) -> JobPosting:
        """Deeply scrape a single job posting by URL."""
        validate_scrape_url(url, allow_private=self.allow_private_urls)
        html_content = await self.fetch_html(url)
        return parse_job_html(html_content, url)

    def scrape_job_sync(self, url: str) -> JobPosting:
        """Synchronous wrapper to scrape a single job posting."""
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop and loop.is_running():
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=1) as executor:
                return executor.submit(lambda: asyncio.run(self.scrape_job(url))).result()
        else:
            return asyncio.run(self.scrape_job(url))

    async def scrape_batch(
        self,
        urls: list[str],
        max_concurrency: int = 5,
        delay_between_requests: float = 0.3,
    ) -> ScrapeBatchResult:
        """Scrape multiple job postings concurrently with resilience and rate limiting."""
        start_time = time.time()
        semaphore = asyncio.Semaphore(max_concurrency)

        result = ScrapeBatchResult(total=len(urls))

        async def _scrape_single(url: str):
            async with semaphore:
                try:
                    if delay_between_requests > 0:
                        await asyncio.sleep(delay_between_requests)
                    job = await self.scrape_job(url)
                    result.jobs.append(job)
                    result.successful += 1
                except Exception as exc:
                    logger.warning(f"Batch scrape failed for {url}: {exc}")
                    result.errors.append({"url": url, "error": str(exc)})
                    result.failed += 1

        tasks = [_scrape_single(url) for url in urls]
        await asyncio.gather(*tasks)

        result.duration_seconds = round(time.time() - start_time, 2)
        return result

    def extract_from_html(self, html_content: str, url: str = "https://example.com/job") -> JobPosting:
        """Extract structured JobPosting from raw HTML without making network calls."""
        return parse_job_html(html_content, url)

    def extract_job_details(self, html_or_text: str, url: str = "https://example.com/job") -> JobPosting:
        """Extract job details from either HTML or plain text job description."""
        title_match = re.search(r"^(?:title|role|position):\s*(.+)$", html_or_text, re.IGNORECASE | re.MULTILINE)
        company_match = re.search(r"^(?:company|organization|employer):\s*(.+)$", html_or_text, re.IGNORECASE | re.MULTILINE)
        location_match = re.search(r"^(?:location):\s*(.+)$", html_or_text, re.IGNORECASE | re.MULTILINE)

        if "<html" in html_or_text.lower() or "<div" in html_or_text.lower() or "<p" in html_or_text.lower():
            job = self.extract_from_html(html_or_text, url)
            if title_match and job.title in ("Job Posting", "Job Description", "Unknown Position"):
                job.title = title_match.group(1).strip()
            if company_match and job.company in ("Company", "Unknown Company", "Example"):
                job.company = company_match.group(1).strip()
            if location_match and not job.location.raw_location:
                job.location.raw_location = location_match.group(1).strip()
            return job

        extracted_title = title_match.group(1).strip() if title_match else ""
        extracted_company = company_match.group(1).strip() if company_match else ""
        extracted_location = location_match.group(1).strip() if location_match else ""

        if not extracted_title:
            for line in html_or_text.strip().split("\n"):
                s = line.strip()
                if s and len(s) < 80 and not s.endswith((".", ":", ";")):
                    extracted_title = s
                    break

        title = extracted_title or "Job Position"
        company = extracted_company or "Company"
        esc_title = html.escape(title)
        esc_company = html.escape(company)
        esc_loc = html.escape(extracted_location)
        esc_body = html.escape(html_or_text).replace("\n", "<br/>")
        location_tag = f'<div class="location">{esc_loc}</div>' if extracted_location else ""

        wrapped_html = f"""
        <html>
            <head>
                <title>{esc_title} at {esc_company}</title>
                <meta property="og:title" content="{esc_title}"/>
                <meta property="og:site_name" content="{esc_company}"/>
            </head>
            <body>
                <h1>{esc_title}</h1>
                <div class="company">{esc_company}</div>
                {location_tag}
                <main>
                    <div class="job-description">
                        {esc_body}
                    </div>
                </main>
            </body>
        </html>
        """
        job = self.extract_from_html(wrapped_html, url)
        if extracted_location and not job.location.raw_location:
            job.location.raw_location = extracted_location
        return job

    async def scrape_career_page(self, url: str, max_pages: int = 3) -> CareerListingsResult:
        """Find job posting links from a career directory or search results page."""
        all_job_urls: set[str] = set()
        current_url: str | None = url
        pages_visited = 0

        while current_url and pages_visited < max_pages:
            pages_visited += 1
            html_content = await self.fetch_html(current_url)
            page_result = parse_career_listings(html_content, current_url)
            all_job_urls.update(page_result.job_urls)

            if page_result.has_next_page and page_result.next_page_url:
                current_url = page_result.next_page_url
            else:
                break

        return CareerListingsResult(
            source_url=url,
            total_found=len(all_job_urls),
            job_urls=sorted(list(all_job_urls)),
            has_next_page=(current_url is not None and pages_visited < max_pages),
            next_page_url=current_url if pages_visited < max_pages else None,
        )

    async def deep_scrape_career_page(
        self,
        url: str,
        max_jobs: int = 20,
        max_concurrency: int = 5,
    ) -> ScrapeBatchResult:
        """Discover jobs from a career page and immediately deep-scrape all of them."""
        listings = await self.scrape_career_page(url, max_pages=2)
        urls_to_scrape = listings.job_urls[:max_jobs]
        return await self.scrape_batch(urls_to_scrape, max_concurrency=max_concurrency)


# ============================================================================
# Standalone Convenience Functions
# ============================================================================

_default_engine: JobScraperEngine | None = None


def get_default_engine() -> JobScraperEngine:
    """Get or create singleton scraper engine instance."""
    global _default_engine
    if _default_engine is None:
        _default_engine = JobScraperEngine()
    return _default_engine


async def scrape_job_posting(url: str) -> JobPosting:
    """Scrape a single job posting by URL."""
    engine = get_default_engine()
    return await engine.scrape_job(url)


async def batch_scrape_jobs(urls: list[str], max_concurrency: int = 5) -> ScrapeBatchResult:
    """Batch scrape a list of job URLs concurrently."""
    engine = get_default_engine()
    return await engine.scrape_batch(urls, max_concurrency=max_concurrency)


def extract_job_details(html_or_text: str, url: str = "https://example.com/job") -> JobPosting:
    """Extract structured JobPosting from HTML or plain text."""
    engine = get_default_engine()
    return engine.extract_job_details(html_or_text, url)

import argparse
import hashlib
import os
import re
import sys
from collections import deque
from urllib.parse import urljoin, urldefrag, urlparse

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def sanitize_filename(name: str) -> str:
    name = re.sub(r"[^a-zA-Z0-9._-]+", "_", name).strip("_")
    return name or "index"


def make_output_path(output_dir: str, url: str) -> str:
    parsed = urlparse(url)
    host = sanitize_filename(parsed.netloc)
    path = sanitize_filename(parsed.path.strip("/"))
    if not path:
        path = "index"
    fname = f"{host}__{path}.txt"
    if parsed.query:
        qhash = hashlib.sha1(parsed.query.encode("utf-8")).hexdigest()[:10]
        fname = f"{host}__{path}__{qhash}.txt"
    return os.path.join(output_dir, fname)


def extract_links(driver, base_url: str) -> set[str]:
    links = set()
    anchors = driver.find_elements(By.TAG_NAME, "a")
    for a in anchors:
        href = a.get_attribute("href")
        if not href:
            continue
        href, _ = urldefrag(href)
        abs_url = urljoin(base_url, href)
        links.add(abs_url)
    return links


def same_domain(url: str, base_domain: str) -> bool:
    return urlparse(url).netloc == base_domain


def get_visible_text(driver) -> str:
    try:
        body = driver.find_element(By.TAG_NAME, "body")
        return body.text
    except Exception:
        return ""


def crawl(start_url: str, output_dir: str, max_pages: int, wait_seconds: int, headless: bool):
    os.makedirs(output_dir, exist_ok=True)
    base_domain = urlparse(start_url).netloc

    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1280,800")

    driver = webdriver.Chrome(options=options)
    seen = set()
    queue = deque([start_url])

    try:
        while queue and len(seen) < max_pages:
            url = queue.popleft()
            if url in seen:
                continue

            seen.add(url)
            print(f"Crawling: {url}")
            driver.get(url)

            try:
                WebDriverWait(driver, wait_seconds).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
            except Exception:
                pass

            text = get_visible_text(driver)
            out_path = make_output_path(output_dir, url)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(f"URL: {url}\n\n")
                f.write(text)

            for link in extract_links(driver, url):
                if same_domain(link, base_domain) and link not in seen:
                    queue.append(link)
    finally:
        driver.quit()


def parse_args():
    parser = argparse.ArgumentParser(description="Simple Selenium-based website crawler.")
    parser.add_argument("start_url", help="Starting URL to crawl")
    parser.add_argument("--output-dir", default="crawl_output", help="Directory to save text")
    parser.add_argument("--max-pages", type=int, default=20, help="Maximum number of pages to crawl")
    parser.add_argument("--wait", type=int, default=10, help="Seconds to wait for page load")
    parser.add_argument("--headless", action="store_true", help="Run Chrome in headless mode")
    return parser.parse_args()


def main():
    args = parse_args()
    crawl(
        start_url=args.start_url,
        output_dir=args.output_dir,
        max_pages=args.max_pages,
        wait_seconds=args.wait,
        headless=args.headless,
    )


if __name__ == "__main__":
    sys.exit(main())

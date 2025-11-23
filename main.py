"""
Copyright (c) 2025 parsa0199

"""


import logging
import re
from typing import List, Optional, Dict
from playwright.sync_api import sync_playwright, Page
from dataclasses import dataclass, asdict
import pandas as pd
import argparse
import platform
import time
import os
import urllib.request
from urllib.parse import urlparse
from pathlib import Path

# Constants
class XPATHS:
    """Centralized XPATH selectors for Google Maps elements."""
    # Search and navigation
    SEARCH_INPUT = '//input[@id="searchboxinput"]'
    PLACE_LINKS = '//a[contains(@href, "https://www.google.com/maps/place")]'
    
    # Place details
    NAME = '//div[@class="TIHn2 "]//h1[@class="DUwDvf lfPIob"]'
    ADDRESS = '//button[@data-item-id="address"]//div[contains(@class, "fontBodyMedium")]'
    WEBSITE = '//a[@data-item-id="authority"]//div[contains(@class, "fontBodyMedium")]'
    PHONE_NUMBER = '//button[contains(@data-item-id, "phone:tel:")]//div[contains(@class, "fontBodyMedium")]'
    PLACE_TYPE = '//div[@class="LBgpqf"]//button[@class="DkEaL "]'
    INTRODUCTION = '//div[@class="WeS02d fontBodyMedium"]//div[@class="PYvSYb "]'
    
    # Reviews
    REVIEWS_COUNT = '//div[@class="TIHn2 "]//div[@class="fontBodyMedium dmRWX"]//div//span//span//span[@aria-label]'
    REVIEWS_AVERAGE = '//div[@class="TIHn2 "]//div[@class="fontBodyMedium dmRWX"]//div//span[@aria-hidden]'
    
    # Store information
    STORE_INFO = '//div[@class="LTs0Rc"]'
    
    # Opening hours
    OPENS_AT_PRIMARY = '//button[contains(@data-item-id, "oh")]//div[contains(@class, "fontBodyMedium")]'
    OPENS_AT_SECONDARY = '//div[@class="MkV9"]//span[@class="ZDu9vd"]//span[2]'
    
    # Images
    PLACE_IMAGE = '//div[@class="n7hgke"]//img[@class="Ylu0Re"] | //button[contains(@data-value, "Photos")]//img | //img[contains(@src, "googleusercontent.com")] | //img[contains(@src, "streetview")] | //div[@class="DaSXdd"]//img'

# Configuration constants
class Config:
    """Configuration constants for the scraper."""
    LANGUAGE = "fa"  # Language code for Google Maps (fa = Farsi/Persian)
    GOOGLE_MAPS_BASE_URL = "https://www.google.com/maps/@32.9817464,70.1930781,3.67z?"
    WINDOWS_CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    PAGE_LOAD_TIMEOUT = 60000
    ELEMENT_WAIT_TIMEOUT = 10000
    DETAILS_LOAD_DELAY = 1.5
    SCROLL_DELAY = 500
    INITIAL_PAGE_LOAD_DELAY = 1000
    SCROLL_AMOUNT = 10000
    RETRY_ATTEMPTS = 3
    RETRY_DELAY = 0.5
    IMAGES_DIR = "media/images"  # Directory to save images
    OUTPUTS_DIR = "media/outputs"  # Directory to save CSV outputs
    
    @staticmethod
    def get_google_maps_url() -> str:
        """
        Get Google Maps URL with language parameter.
        
        Returns:
            Google Maps URL with language parameter (hl)
        """
        base_url = Config.GOOGLE_MAPS_BASE_URL
        
        # If URL ends with '?', it means it's ready for parameters but has none yet
        if base_url.endswith('?'):
            # Remove trailing '?' and add it back with the language parameter
            return f"{base_url.rstrip('?')}?hl={Config.LANGUAGE}"
        elif '?' in base_url:
            # URL already has query parameters, append with &
            return f"{base_url}&hl={Config.LANGUAGE}"
        else:
            # URL has no query parameters, add them
            return f"{base_url}?hl={Config.LANGUAGE}"

@dataclass
class Place:
    name: str = ""
    address: str = ""
    website: str = ""
    phone_number: str = ""
    reviews_count: Optional[int] = None
    reviews_average: Optional[float] = None
    store_shopping: str = "No"
    in_store_pickup: str = "No"
    store_delivery: str = "No"
    place_type: str = ""
    opens_at: str = ""
    introduction: str = ""
    image_url: Optional[str] = None
    image_path: str = ""

def setup_logging():
    """Configure logging for the application."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
    )

def extract_text(page: Page, xpath: str, timeout: int = 5000) -> str:
    """
    Extract text content from an element using XPATH.
    
    Args:
        page: Playwright page object
        xpath: XPATH selector for the element
        timeout: Maximum wait time in milliseconds
        
    Returns:
        Extracted text or empty string if not found
    """
    try:
        locator = page.locator(xpath)
        if locator.count() > 0:
            return locator.first.inner_text(timeout=timeout)
    except Exception as e:
        logging.debug(f"Failed to extract text for xpath {xpath}: {e}")
    return ""

def extract_text_with_fallback(page: Page, xpaths: List[str], timeout: int = 5000) -> str:
    """
    Try multiple XPATHs in order until one succeeds.
    
    Args:
        page: Playwright page object
        xpaths: List of XPATH selectors to try
        timeout: Maximum wait time in milliseconds
        
    Returns:
        First successfully extracted text or empty string
    """
    for xpath in xpaths:
        text = extract_text(page, xpath, timeout)
        if text:
            return text
    return ""

def clean_string(text: str, replacements: Dict[str, str] = None) -> str:
    """
    Clean string by removing/replacing unwanted characters.
    
    Args:
        text: String to clean
        replacements: Dictionary of replacements to apply
        
    Returns:
        Cleaned string
    """
    if not text:
        return ""
    
    default_replacements = {
        '\xa0': '',
        '\u202f': '',
        '\n': ' ',
    }
    
    if replacements:
        default_replacements.update(replacements)
    
    cleaned = text
    for old, new in default_replacements.items():
        cleaned = cleaned.replace(old, new)
    
    return cleaned.strip()

def clean_phone_number(phone: str) -> str:
    """
    Clean phone number by removing all spaces.
    
    Args:
        phone: Phone number string
        
    Returns:
        Phone number without spaces
    """
    if not phone:
        return ""
    
    return phone.replace(" ", "").strip()

def sanitize_filename(name: str, max_length: int = 100) -> str:
    """
    Sanitize a string to be used as a filename by removing invalid characters.
    
    Args:
        name: String to sanitize
        max_length: Maximum length of the filename
        
    Returns:
        Sanitized filename string
    """
    if not name:
        return "unnamed"
    
    # Remove invalid filename characters
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        name = name.replace(char, '_')
    
    # Replace multiple spaces/underscores with single underscore
    name = re.sub(r'[\s_]+', '_', name)
    
    # Remove leading/trailing dots and spaces
    name = name.strip('. ')
    
    # Truncate to max length
    if len(name) > max_length:
        name = name[:max_length]
    
    # Ensure it's not empty
    if not name:
        name = "unnamed"
    
    return name

def download_place_image(place: Place, images_dir: str = None, counter: int = None) -> None:
    """
    Download image for a place if it has an image URL.
    
    Args:
        place: Place object with name and image_url
        images_dir: Directory to save images (default: Config.IMAGES_DIR)
        counter: Optional counter to append to filename to handle duplicates
    """
    if not place.image_url:
        return
    
    if not place.name:
        logging.warning("Cannot download image: place has no name")
        return
    
    if images_dir is None:
        images_dir = Config.IMAGES_DIR
    
    # Create images directory if it doesn't exist
    os.makedirs(images_dir, exist_ok=True)
    
    # Sanitize place name for filename
    sanitized_name = sanitize_filename(place.name)
    
    # Add counter if provided (for duplicate names)
    if counter is not None:
        sanitized_name = f"{sanitized_name}_{counter}"
    
    image_path = os.path.join(images_dir, sanitized_name)
    
    # Handle duplicate filenames
    base_path = image_path
    file_counter = 1
    while True:
        # Check if file with any extension already exists
        exists = False
        for ext in ['.jpg', '.jpeg', '.png', '.webp', '.gif']:
            if os.path.exists(f"{image_path}{ext}"):
                exists = True
                break
        
        if not exists:
            break
        
        # File exists, add counter
        image_path = f"{base_path}_{file_counter}"
        file_counter += 1
    
    # Download the image
    success = download_image(place.image_url, image_path)
    if success:
        # Find the actual saved file path (with extension)
        saved_path = None
        for ext in ['.jpg', '.jpeg', '.png', '.webp', '.gif']:
            candidate = f"{image_path}{ext}"
            if os.path.exists(candidate):
                saved_path = candidate
                break
        
        if saved_path:
            place.image_path = saved_path
            logging.info(f"Downloaded image for {place.name}: {saved_path}")
        else:
            logging.warning(f"Image downloaded but file not found: {image_path}")
    else:
        logging.warning(f"Failed to download image for {place.name}")

def extract_image_url(page: Page) -> Optional[str]:
    """
    Extract the main image URL from a Google Maps place page.
    
    Args:
        page: Playwright page object
        
    Returns:
        Image URL or None if not found
    """
    try:
        # Wait a bit for images to load
        time.sleep(0.5)
        
        # Try multiple selectors for images (in order of preference)
        selectors = [
            # Hero/header images
            '//div[@class="n7hgke"]//img[@class="Ylu0Re"]',
            '//button[contains(@data-value, "Photos")]//img',
            '//div[@class="DaSXdd"]//img',
            '//div[contains(@class, "section-hero-header-image")]//img',
            '//button[contains(@jsaction, "photos")]//img',
            # Images in photo buttons
            '//button[contains(@aria-label, "Photo")]//img',
            '//button[contains(@jsaction, "photo")]//img',
        ]
        
        for selector in selectors:
            try:
                locator = page.locator(selector)
                if locator.count() > 0:
                    # Try to get src attribute
                    img_element = locator.first
                    src = img_element.get_attribute('src')
                    if src:
                        # Skip data URLs and ensure it's a valid HTTP URL
                        if src.startswith('http') and not src.startswith('data:'):
                            # Prefer googleusercontent.com images
                            if 'googleusercontent.com' in src:
                                return src
                    
                    # Try to get from style attribute (background-image)
                    style = img_element.get_attribute('style')
                    if style:
                        # Extract URL from background-image: url(...)
                        match = re.search(r'url\(["\']?([^"\']+)["\']?\)', style)
                        if match:
                            url = match.group(1)
                            if url.startswith('http') and 'googleusercontent.com' in url:
                                return url
            except Exception:
                continue
        
        # Fallback: Try to find any image with googleusercontent.com in src
        try:
            all_images = page.locator('//img[contains(@src, "googleusercontent.com")]')
            if all_images.count() > 0:
                # Try first few images to find a good one
                for i in range(min(3, all_images.count())):
                    try:
                        img = all_images.nth(i)
                        src = img.get_attribute('src')
                        if src and src.startswith('http') and not src.startswith('data:'):
                            # Skip very small images (likely icons)
                            # Check if it's likely a main image (has dimensions in URL or larger size indicator)
                            if 'w' in src.lower() or 'h' in src.lower() or 's' not in src.lower()[-10:]:
                                return src
                    except Exception:
                        continue
        except Exception:
            pass
            
        # Last resort: any non-data URL image
        try:
            all_imgs = page.locator('//img[@src]')
            for i in range(min(5, all_imgs.count())):
                try:
                    img = all_imgs.nth(i)
                    src = img.get_attribute('src')
                    if src and src.startswith('http') and not src.startswith('data:'):
                        # Skip common icon/logo URLs
                        if 'logo' not in src.lower() and 'icon' not in src.lower():
                            return src
                except Exception:
                    continue
        except Exception:
            pass
                
    except Exception as e:
        logging.debug(f"Failed to extract image URL: {e}")
    
    return None

def download_image(image_url: str, save_path: str) -> bool:
    """
    Download an image from a URL and save it to a file.
    
    Args:
        image_url: URL of the image to download
        save_path: Full path where to save the image
        
    Returns:
        True if download successful, False otherwise
    """
    try:
        # Create request with headers to mimic a browser
        request = urllib.request.Request(
            image_url,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
        )
        
        # Download the image
        with urllib.request.urlopen(request, timeout=10) as response:
            # Determine file extension from URL or Content-Type
            content_type = response.headers.get('Content-Type', '')
            ext = '.jpg'  # default
            
            if 'jpeg' in content_type or 'jpg' in content_type:
                ext = '.jpg'
            elif 'png' in content_type:
                ext = '.png'
            elif 'webp' in content_type:
                ext = '.webp'
            elif 'gif' in content_type:
                ext = '.gif'
            else:
                # Try to get extension from URL
                parsed = urlparse(image_url)
                path_ext = Path(parsed.path).suffix
                if path_ext:
                    ext = path_ext
                    # Clean up extension
                    ext = ext.split('?')[0].split('&')[0]
                    if not ext or len(ext) > 5:
                        ext = '.jpg'
            
            # Ensure save_path has correct extension
            save_path_with_ext = save_path
            if not save_path.endswith(ext):
                save_path_with_ext = f"{save_path}{ext}"
            
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(save_path_with_ext) if os.path.dirname(save_path_with_ext) else '.', exist_ok=True)
            
            # Save the image
            with open(save_path_with_ext, 'wb') as f:
                f.write(response.read())
            
            logging.debug(f"Downloaded image to {save_path_with_ext}")
            return True
            
    except Exception as e:
        logging.warning(f"Failed to download image from {image_url}: {e}")
        return False

def parse_integer(text: str, default: Optional[int] = None) -> Optional[int]:
    """
    Parse integer from text, removing common formatting characters.
    
    Args:
        text: String to parse
        default: Default value if parsing fails
        
    Returns:
        Parsed integer or default value
    """
    if not text:
        return default
    
    try:
        # Remove common formatting characters
        cleaned = re.sub(r'[()\s,\xa0]', '', text)
        return int(cleaned)
    except (ValueError, TypeError) as e:
        logging.debug(f"Failed to parse integer from '{text}': {e}")
        return default

def parse_float(text: str, default: Optional[float] = None) -> Optional[float]:
    """
    Parse float from text, handling different decimal separators.
    
    Args:
        text: String to parse
        default: Default value if parsing fails
        
    Returns:
        Parsed float or default value
    """
    if not text:
        return default
    
    try:
        # Replace comma with dot for decimal separator
        cleaned = clean_string(text, {' ': '', ',': '.'})
        return float(cleaned)
    except (ValueError, TypeError) as e:
        logging.debug(f"Failed to parse float from '{text}': {e}")
        return default

def extract_store_info(page: Page) -> Dict[str, str]:
    """
    Extract store service information (shopping, pickup, delivery).
    
    Args:
        page: Playwright page object
        
    Returns:
        Dictionary with store info flags
    """
    store_info = {
        'store_shopping': "No",
        'in_store_pickup': "No",
        'store_delivery': "No"
    }
    
    # Get all store info elements
    store_elements = page.locator(XPATHS.STORE_INFO).all()
    
    for element in store_elements:
        try:
            info_text = element.inner_text()
            if not info_text:
                continue
            
            # Split by bullet separator
            parts = info_text.split('·')
            if len(parts) < 2:
                continue
            
            check_text = clean_string(parts[1], {'\n': ''}).lower()
            
            # Check for keywords
            if 'shop' in check_text:
                store_info['store_shopping'] = "Yes"
            if 'pickup' in check_text:
                store_info['in_store_pickup'] = "Yes"
            if 'delivery' in check_text:
                store_info['store_delivery'] = "Yes"
        except Exception as e:
            logging.debug(f"Failed to extract store info from element: {e}")
            continue
    
    return store_info

def extract_opens_at(page: Page) -> str:
    """
    Extract opening hours information with fallback to multiple selectors.
    
    Args:
        page: Playwright page object
        
    Returns:
        Opening hours string
    """
    xpaths = [XPATHS.OPENS_AT_PRIMARY, XPATHS.OPENS_AT_SECONDARY]
    opens_at_raw = extract_text_with_fallback(page, xpaths)
    
    if not opens_at_raw:
        return ""
    
    # Split by separator and take the time part
    parts = opens_at_raw.split('⋅')
    time_text = parts[-1] if len(parts) > 1 else opens_at_raw
    
    return clean_string(time_text, {'\u202f': ''})

def extract_place(page: Page) -> Place:
    """
    Extract all place information from the current Google Maps page.
    
    Args:
        page: Playwright page object
        
    Returns:
        Place object with extracted data
    """
    place = Place()
    
    # Basic information
    place.name = extract_text(page, XPATHS.NAME)
    place.address = extract_text(page, XPATHS.ADDRESS)
    place.website = extract_text(page, XPATHS.WEBSITE)
    phone_raw = extract_text(page, XPATHS.PHONE_NUMBER)
    place.phone_number = clean_phone_number(phone_raw)
    place.place_type = extract_text(page, XPATHS.PLACE_TYPE)
    
    # Introduction with fallback
    intro_text = extract_text(page, XPATHS.INTRODUCTION)
    place.introduction = intro_text if intro_text else "None Found"
    
    # Reviews
    reviews_count_raw = extract_text(page, XPATHS.REVIEWS_COUNT)
    place.reviews_count = parse_integer(reviews_count_raw)
    
    reviews_avg_raw = extract_text(page, XPATHS.REVIEWS_AVERAGE)
    place.reviews_average = parse_float(reviews_avg_raw)
    
    # Store information
    store_info = extract_store_info(page)
    place.store_shopping = store_info['store_shopping']
    place.in_store_pickup = store_info['in_store_pickup']
    place.store_delivery = store_info['store_delivery']
    
    # Opening hours
    place.opens_at = extract_opens_at(page)
    
    # Extract image URL (will be downloaded later)
    place.image_url = extract_image_url(page)
    
    return place

def launch_browser(playwright_context):
    """
    Launch browser with platform-specific configuration and language settings.
    
    Args:
        playwright_context: Playwright context
        
    Returns:
        Browser instance
    """
    browser_options = {
        "headless": False,
    }
    
    if platform.system() == "Windows":
        try:
            browser_options["executable_path"] = Config.WINDOWS_CHROME_PATH
        except Exception as e:
            logging.warning(f"Failed to set Chrome path: {e}")
    
    browser = playwright_context.chromium.launch(**browser_options)
    return browser

def create_browser_context(browser, language: str = None):
    """
    Create a browser context with language/locale settings.
    
    Args:
        browser: Browser instance
        language: Language code (e.g., 'fa' for Farsi)
        
    Returns:
        Browser context
    """
    if language is None:
        language = Config.LANGUAGE
    
    # Map language codes to locales
    locale_map = {
        "fa": "fa-IR",  # Farsi -> Persian (Iran)
        "en": "en-US",
        "ar": "ar-SA",
    }
    
    locale = locale_map.get(language, language)
    
    # Create context with locale and Accept-Language header
    context = browser.new_context(
        locale=locale,
        extra_http_headers={
            "Accept-Language": f"{language},{locale};q=0.9,en;q=0.8"
        }
    )
    
    return context

def search_places(page: Page, search_query: str) -> None:
    """
    Navigate to Google Maps and perform a search.
    
    Args:
        page: Playwright page object
        search_query: Search query string
    """
    maps_url = Config.get_google_maps_url()
    logging.debug(f"Navigating to Google Maps with language={Config.LANGUAGE}: {maps_url}")
    page.goto(maps_url, timeout=Config.PAGE_LOAD_TIMEOUT)
    page.wait_for_timeout(Config.INITIAL_PAGE_LOAD_DELAY)
    
    search_input = page.locator(XPATHS.SEARCH_INPUT)
    search_input.fill(search_query)
    search_input.press("Enter")
    
    # Wait for results to load
    page.wait_for_selector(XPATHS.PLACE_LINKS, timeout=Config.ELEMENT_WAIT_TIMEOUT)

def scroll_for_results(page: Page, target_count: Optional[int] = None, max_iterations: int = 500) -> int:
    """
    Scroll the results page to load more place listings.
    
    Args:
        page: Playwright page object
        target_count: Target number of results (None or 0 for unlimited)
        max_iterations: Maximum scroll iterations (increased for unlimited mode)
        
    Returns:
        Final count of found listings
    """
    previously_counted = 0
    iterations = 0
    unlimited_mode = target_count is None or target_count <= 0
    
    if unlimited_mode:
        logging.info("Unlimited mode: Will scrape all available results")
        max_iterations = 1000  # Higher limit for unlimited mode
    
    while iterations < max_iterations:
        # Scroll down
        page.mouse.wheel(0, Config.SCROLL_AMOUNT)
        page.wait_for_timeout(Config.SCROLL_DELAY)
        
        # Wait for listings to load
        try:
            page.wait_for_selector(XPATHS.PLACE_LINKS, timeout=Config.ELEMENT_WAIT_TIMEOUT)
        except Exception as e:
            logging.debug(f"Timeout waiting for place links: {e}")
            break
        
        # Count current listings
        found = page.locator(XPATHS.PLACE_LINKS).count()
        logging.info(f"Currently Found: {found} listings")
        
        # Check if we've reached target (only if not unlimited mode)
        if not unlimited_mode and found >= target_count:
            logging.info(f"Reached target count: {found}")
            break
        
        # Check if no new results were found
        if found == previously_counted:
            # Wait a bit longer in case results are still loading
            page.wait_for_timeout(Config.SCROLL_DELAY * 2)
            found_after_wait = page.locator(XPATHS.PLACE_LINKS).count()
            
            if found_after_wait == previously_counted:
                logging.info("No new results found. Reached end of available listings.")
                break
        
        previously_counted = found
        iterations += 1
    
    final_count = page.locator(XPATHS.PLACE_LINKS).count()
    if unlimited_mode:
        logging.info(f"Unlimited mode complete. Found {final_count} total listings.")
    
    return final_count

def extract_place_with_retry(page: Page, listing_index: int, max_retries: int = Config.RETRY_ATTEMPTS) -> Optional[Place]:
    """
    Extract place information with retry logic.
    
    Args:
        page: Playwright page object
        listing_index: Index of the listing (for logging)
        max_retries: Maximum number of retry attempts
        
    Returns:
        Place object or None if extraction failed
    """
    for attempt in range(max_retries):
        try:
            # Wait for place details to load
            page.wait_for_selector(XPATHS.NAME, timeout=Config.ELEMENT_WAIT_TIMEOUT)
            time.sleep(Config.DETAILS_LOAD_DELAY)
            
            place = extract_place(page)
            
            if place.name:
                logging.info(f"Successfully extracted place {listing_index + 1}: {place.name}")
                return place
            else:
                logging.warning(f"No name found for listing {listing_index + 1}, attempt {attempt + 1}/{max_retries}")
                
        except Exception as e:
            logging.warning(f"Attempt {attempt + 1}/{max_retries} failed for listing {listing_index + 1}: {e}")
            if attempt < max_retries - 1:
                time.sleep(Config.RETRY_DELAY)
            else:
                logging.error(f"Failed to extract listing {listing_index + 1} after {max_retries} attempts")
    
    return None

def scrape_places(search_for: str, total: Optional[int] = None) -> List[Place]:
    """
    Main scraping function to extract places from Google Maps.
    
    Args:
        search_for: Search query string
        total: Total number of results to scrape (None or 0 for unlimited/all available)
        
    Returns:
        List of Place objects
    """
    setup_logging()
    places: List[Place] = []
    unlimited_mode = total is None or total <= 0
    
    logging.info(f"Using language: {Config.LANGUAGE}")
    if unlimited_mode:
        logging.info("Mode: Unlimited (will scrape all available results)")
    else:
        logging.info(f"Mode: Limited to {total} results")
    
    with sync_playwright() as p:
        browser = launch_browser(p)
        context = create_browser_context(browser, Config.LANGUAGE)
        page = context.new_page()
        
        try:
            # Perform search
            logging.info(f"Searching for: {search_for}")
            search_places(page, search_for)
            
            # Hover on first result to ensure page is ready
            try:
                page.locator(XPATHS.PLACE_LINKS).first.hover(timeout=5000)
            except Exception:
                pass  # Hover is not critical
            
            # Scroll to load more results
            found_count = scroll_for_results(page, total if not unlimited_mode else None)
            
            # Get listings (all if unlimited, limited if not)
            if unlimited_mode:
                listing_links = page.locator(XPATHS.PLACE_LINKS).all()
            else:
                listing_links = page.locator(XPATHS.PLACE_LINKS).all()[:total]
            
            listings = [link.locator("xpath=..") for link in listing_links]
            
            logging.info(f"Extracting data from {len(listings)} listings...")
            
            # Extract data from each listing
            for idx, listing in enumerate(listings):
                try:
                    listing.click()
                    place = extract_place_with_retry(page, idx)
                    
                    if place:
                        # Download image if available
                        if place.image_url:
                            try:
                                download_place_image(place)
                            except Exception as e:
                                logging.warning(f"Failed to download image for {place.name}: {e}")
                        
                        places.append(place)
                        if unlimited_mode:
                            logging.info(f"Progress: {len(places)} places extracted so far...")
                        else:
                            logging.info(f"Progress: {len(places)}/{len(listings)} places extracted")
                    else:
                        logging.warning(f"Skipped listing {idx + 1} due to extraction failure")
                        
                except Exception as e:
                    logging.error(f"Unexpected error processing listing {idx + 1}: {e}")
                    continue
        
        finally:
            context.close()
            browser.close()
            listings_count = len(listings) if 'listings' in locals() else 0
            logging.info(f"Scraping completed. Extracted {len(places)} places out of {listings_count} listings.")
    
    return places

def remove_constant_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove columns that are completely empty or null across all rows.
    When there's only 1 row, keep all columns (even if constant) to preserve data.
    When there are multiple rows, remove columns that are empty/null across all rows.
    
    Args:
        df: DataFrame to clean
        
    Returns:
        DataFrame with empty/null columns removed
    """
    if df.empty or len(df) == 0:
        return df
    
    # Only remove columns that are completely empty/null/None across all rows
    columns_to_drop = []
    for col in df.columns:
        # Check if column is all null
        if df[col].isna().all():
            columns_to_drop.append(col)
            continue
        
        # Check if column is all empty strings
        if df[col].dtype == 'object':
            non_null_values = df[col].dropna()
            if len(non_null_values) == 0 or (non_null_values.astype(str).str.strip() == '').all():
                columns_to_drop.append(col)
                continue
    
    if columns_to_drop:
        logging.debug(f"Removing empty/null columns: {columns_to_drop}")
        df = df.drop(columns=columns_to_drop)
    
    return df

def save_places_to_csv(places: List[Place], output_path: str = None, append: bool = False) -> None:
    """
    Save places to CSV file with optional append mode.
    
    Args:
        places: List of Place objects to save
        output_path: Path to output CSV file (default: media/outputs/result.csv)
        append: Whether to append to existing file
    """
    if not places:
        logging.warning("No places to save. List is empty.")
        return
    
    # Use default path if not provided
    if output_path is None:
        output_path = os.path.join(Config.OUTPUTS_DIR, "result.csv")
    
    # Create output directory if it doesn't exist
    output_dir = os.path.dirname(output_path) if os.path.dirname(output_path) else Config.OUTPUTS_DIR
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    
    # Convert to DataFrame
    df = pd.DataFrame([asdict(place) for place in places])
    logging.debug(f"Created DataFrame with shape: {df.shape}, columns: {list(df.columns)}")
    
    # Remove constant columns (only truly empty/null columns)
    original_shape = df.shape
    df = remove_constant_columns(df)
    
    if df.shape[1] < original_shape[1]:
        logging.info(f"Removed {original_shape[1] - df.shape[1]} empty columns")
    
    # Verify DataFrame is not empty before saving
    if df.empty:
        logging.error("DataFrame is empty after processing. No data to save.")
        return
    
    if df.shape[0] == 0:
        logging.error("DataFrame has no rows. No data to save.")
        return
    
    # Determine file mode and header
    file_exists = os.path.isfile(output_path)
    mode = "a" if append else "w"
    header = not (append and file_exists)
    
    # Save to CSV
    try:
        df.to_csv(output_path, index=False, mode=mode, header=header)
        action = "Appended" if append else "Saved"
        logging.info(f"{action} {len(df)} places with {len(df.columns)} columns to {output_path}")
        logging.debug(f"Columns saved: {list(df.columns)}")
    except Exception as e:
        logging.error(f"Failed to save CSV file: {e}", exc_info=True)
        raise

def main():
    """Main entry point for the scraper application."""
    parser = argparse.ArgumentParser(
        description="Scrape place information from Google Maps",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-s", "--search",
        type=str,
        default="car repair shops in tehran",
        help="Search query for Google Maps (default: 'car repair shops in tehran')"
    )
    parser.add_argument(
        "-t", "--total",
        type=int,
        default=1,
        help="Total number of results to scrape. Use 0 for unlimited/all available results (default: 1)"
    )
    parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help=f"Output CSV file path (default: '{os.path.join(Config.OUTPUTS_DIR, 'result.csv')}')"
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Append results to the output file instead of overwriting"
    )
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.total < 0:
        logging.error("Total number of results cannot be negative. Use 0 for unlimited.")
        return
    
    # Convert 0 to None for unlimited mode
    total = None if args.total == 0 else args.total
    
    try:
        places = scrape_places(args.search, total)
        save_places_to_csv(places, args.output, append=args.append)
        logging.info("Process completed successfully!")
    except KeyboardInterrupt:
        logging.info("Process interrupted by user")
    except Exception as e:
        logging.error(f"An error occurred: {e}", exc_info=True)

if __name__ == "__main__":
    main()

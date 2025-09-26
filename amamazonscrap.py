import asyncio
import json
import time
import sys
from typing import List, Dict, Optional
from datetime import datetime
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout
import re
from urllib.parse import urljoin, urlparse, parse_qs, quote
from colorama import init, Fore, Back, Style

# Initialize colorama for cross-platform colored output
init(autoreset=True)

class AmazonScraper:
    def __init__(self, headless: bool = False, verbose: bool = True):
        """
        Initialize the Amazon scraper with enhanced visual feedback.
        
        Args:
            headless: Whether to run browser in headless mode
            verbose: Whether to show detailed progress
        """
        self.headless = headless
        self.verbose = verbose
        self.base_url = "https://www.amazon.in"
        self.products = []
        self.failed_pages = []
        self.start_time = None
        
    def print_banner(self):
        """Print a stylish banner for the scraper."""
        banner = """
╔══════════════════════════════════════════════════════════════╗
║                  🛒 AMAZON PRODUCT SCRAPER 🛒                 ║
║                    Powered by Playwright                      ║
╚══════════════════════════════════════════════════════════════╝
        """
        print(Fore.CYAN + banner)
    
    def log(self, message: str, level: str = "INFO"):
        """
        Enhanced logging with colors and timestamps.
        
        Args:
            message: Message to log
            level: Log level (INFO, SUCCESS, WARNING, ERROR, DEBUG)
        """
        if not self.verbose and level == "DEBUG":
            return
            
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        colors = {
            "INFO": Fore.WHITE,
            "SUCCESS": Fore.GREEN,
            "WARNING": Fore.YELLOW,
            "ERROR": Fore.RED,
            "DEBUG": Fore.MAGENTA,
            "PROGRESS": Fore.CYAN
        }
        
        color = colors.get(level, Fore.WHITE)
        prefix = f"[{timestamp}] [{level}]"
        
        print(f"{color}{prefix} {message}{Style.RESET_ALL}")
    
    def show_progress_bar(self, current: int, total: int, prefix: str = ""):
        """
        Display a visual progress bar.
        
        Args:
            current: Current progress
            total: Total items
            prefix: Prefix text
        """
        bar_length = 40
        filled = int(bar_length * current / total)
        bar = '█' * filled + '░' * (bar_length - filled)
        percent = (current / total) * 100
        
        sys.stdout.write(f'\r{Fore.CYAN}{prefix} |{bar}| {percent:.1f}% ({current}/{total})')
        sys.stdout.flush()
        
        if current == total:
            print()  # New line when complete
    
    async def setup_browser(self, p):
        """
        Set up browser with anti-detection measures.
        
        Args:
            p: Playwright instance
            
        Returns:
            Browser and context objects
        """
        self.log("🚀 Launching browser...", "INFO")
        
        # Browser launch options with anti-detection
        browser_args = [
            '--disable-blink-features=AutomationControlled',
            '--disable-dev-shm-usage',
            '--no-sandbox',
            '--disable-setuid-sandbox',
            '--disable-web-security',
            '--disable-features=IsolateOrigins,site-per-process',
            '--start-maximized'
        ]
        
        browser = await p.chromium.launch(
            headless=self.headless,
            args=browser_args
        )
        
        # Create context with realistic settings
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            viewport={'width': 1920, 'height': 1080},
            locale='en-US',
            timezone_id='Asia/Kolkata',
            permissions=['geolocation'],
            extra_http_headers={
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1'
            }
        )
        
        self.log("✅ Browser launched successfully", "SUCCESS")
        return browser, context
    
    async def extract_product_info(self, product_element, page_num: int, position: int) -> Optional[Dict]:
        """
        Extract information from a single product with visual feedback.
        
        Args:
            product_element: Playwright element containing product info
            page_num: Current page number
            position: Product position on page
            
        Returns:
            Dictionary with product information
        """
        try:
            product_data = {
                'page_number': page_num,
                'position': position,
                'scraped_at': datetime.now().isoformat()
            }
            
            # Extract ASIN (Amazon Standard Identification Number)
            asin = await product_element.get_attribute('data-asin')
            if asin:
                product_data['asin'] = asin
            
            # Extract product image with multiple attempts
            for selector in ['img.s-image', 'img[data-image-latency="s-product-image"]', '.s-image img']:
                image_element = await product_element.query_selector(selector)
                if image_element:
                    product_data['image_url'] = await image_element.get_attribute('src')
                    product_data['image_alt'] = await image_element.get_attribute('alt')
                    break
            
            # Extract product title with fallback selectors
            title_selectors = [
                'h2.a-size-mini span',
                'h2.a-size-medium span',
                'h2.a-size-base span',
                'h2 span',
                '[data-cy="title-recipe"] h2 span'
            ]
            
            for selector in title_selectors:
                title_element = await product_element.query_selector(selector)
                if title_element:
                    product_data['title'] = await title_element.inner_text()
                    break
            
            # Extract product link
            link_selectors = [
                'h2 a',
                'a.a-link-normal.s-link-style',
                'a.a-link-normal.s-underline-text'
            ]
            
            for selector in link_selectors:
                link_element = await product_element.query_selector(selector)
                if link_element:
                    href = await link_element.get_attribute('href')
                    if href:
                        product_data['product_url'] = urljoin(self.base_url, href)
                        break
            
            # Extract price information with comprehensive selectors
            # Current/Sale price
            price_selectors = [
                'span.a-price:not(.a-text-price) span.a-offscreen',
                'span.a-price-whole',
                '.a-price-range span.a-offscreen'
            ]
            
            for selector in price_selectors:
                price_element = await product_element.query_selector(selector)
                if price_element:
                    price_text = await price_element.inner_text()
                    product_data['current_price'] = price_text.strip()
                    break
            
            # Original/MRP price
            original_selectors = [
                'span.a-price.a-text-price span.a-offscreen',
                'span.a-text-price span.a-offscreen',
                '.a-text-strike'
            ]
            
            for selector in original_selectors:
                original_element = await product_element.query_selector(selector)
                if original_element:
                    product_data['original_price'] = await original_element.inner_text()
                    break
            
            # Extract discount
            discount_element = await product_element.query_selector('span:has-text("off")')
            if discount_element:
                discount_text = await discount_element.inner_text()
                match = re.search(r'(\d+)%', discount_text)
                if match:
                    product_data['discount_percentage'] = f"{match.group(1)}%"
            
            # Extract ratings
            rating_selectors = [
                'i.a-icon-star-mini span.a-icon-alt',
                'i.a-icon-star span.a-icon-alt',
                'span.a-icon-alt'
            ]
            
            for selector in rating_selectors:
                rating_element = await product_element.query_selector(selector)
                if rating_element:
                    rating_text = await rating_element.inner_text()
                    match = re.search(r'([\d.]+)', rating_text)
                    if match:
                        product_data['rating'] = float(match.group(1))
                        break
            
            # Extract review count
            review_selectors = [
                'span.a-size-base.s-underline-text',
                'a[href*="#customerReviews"] span',
                'span.a-size-small .a-size-base'
            ]
            
            for selector in review_selectors:
                review_element = await product_element.query_selector(selector)
                if review_element:
                    review_text = await review_element.inner_text()
                    # Clean and extract number
                    review_text = re.sub(r'[^\d,]', '', review_text)
                    if review_text:
                        product_data['num_reviews'] = review_text
                        break
            
            # Check for badges
            product_data['is_sponsored'] = await product_element.query_selector('span:has-text("Sponsored")') is not None
            product_data['has_prime'] = await product_element.query_selector('i.a-icon-prime') is not None
            product_data['is_best_seller'] = await product_element.query_selector('span:has-text("Best Seller")') is not None
            product_data['is_choice'] = await product_element.query_selector('span:has-text("Amazon\'s Choice")') is not None
            
            # Extract delivery info
            delivery_element = await product_element.query_selector('[data-cy="delivery-recipe"]')
            if delivery_element:
                delivery_text = await delivery_element.inner_text()
                product_data['delivery_info'] = delivery_text.replace('\n', ' ').strip()
            
            # Only return if we have essential data
            if 'title' in product_data or 'asin' in product_data:
                if self.verbose:
                    title_preview = product_data.get('title', 'Unknown')[:50]
                    self.log(f"  ✓ Extracted: {title_preview}...", "DEBUG")
                return product_data
            
        except Exception as e:
            self.log(f"  ✗ Error extracting product {position}: {str(e)}", "ERROR")
        
        return None
    
    async def scrape_page(self, page, url: str, page_num: int) -> List[Dict]:
        """
        Scrape products from a single page with retry logic.
        
        Args:
            page: Playwright page object
            url: URL to scrape
            page_num: Current page number
            
        Returns:
            List of product dictionaries
        """
        products_on_page = []
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                self.log(f"📄 Loading page {page_num}: {url[:80]}...", "INFO")
                
                # Navigate with shorter timeout and different wait strategies
                await page.goto(url, wait_until='domcontentloaded', timeout=20000)
                
                # Wait for either product grid or search results
                try:
                    await page.wait_for_selector(
                        '[data-component-type="s-search-result"], .s-result-item, .s-card-container',
                        timeout=10000
                    )
                except PlaywrightTimeout:
                    self.log("⏱️ Timeout waiting for products, checking if page loaded...", "WARNING")
                
                # Additional wait for dynamic content
                await page.wait_for_timeout(2000)
                
                # Scroll to load lazy-loaded images
                await page.evaluate('window.scrollTo(0, document.body.scrollHeight/2)')
                await page.wait_for_timeout(1000)
                await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                await page.wait_for_timeout(1000)
                
                # Get all product containers with multiple selectors
                selectors = [
                    '[data-component-type="s-search-result"]',
                    '[data-asin]:not([data-asin=""])',
                    '.s-result-item[data-asin]',
                    '.sg-col-inner .s-result-item'
                ]
                
                product_elements = []
                for selector in selectors:
                    elements = await page.query_selector_all(selector)
                    if elements:
                        product_elements = elements
                        self.log(f"🔍 Found {len(product_elements)} products using selector: {selector}", "SUCCESS")
                        break
                
                if not product_elements:
                    self.log(f"⚠️ No products found on page {page_num}", "WARNING")
                    break
                
                # Extract information from each product
                total_products = len(product_elements)
                self.log(f"📊 Extracting data from {total_products} products...", "PROGRESS")
                
                for idx, element in enumerate(product_elements, 1):
                    if self.verbose:
                        self.show_progress_bar(idx, total_products, f"Page {page_num}")
                    
                    product_info = await self.extract_product_info(element, page_num, idx)
                    if product_info:
                        product_info['page_url'] = url
                        products_on_page.append(product_info)
                
                self.log(f"✅ Successfully extracted {len(products_on_page)} products from page {page_num}", "SUCCESS")
                break  # Success, exit retry loop
                
            except PlaywrightTimeout as e:
                retry_count += 1
                self.log(f"⏱️ Timeout on page {page_num} (Attempt {retry_count}/{max_retries})", "WARNING")
                
                if retry_count < max_retries:
                    wait_time = retry_count * 2
                    self.log(f"⏳ Waiting {wait_time} seconds before retry...", "INFO")
                    await asyncio.sleep(wait_time)
                else:
                    self.log(f"❌ Failed to load page {page_num} after {max_retries} attempts", "ERROR")
                    self.failed_pages.append({'page': page_num, 'url': url, 'error': str(e)})
                    break
                    
            except Exception as e:
                self.log(f"❌ Unexpected error on page {page_num}: {str(e)}", "ERROR")
                self.failed_pages.append({'page': page_num, 'url': url, 'error': str(e)})
                break
        
        return products_on_page
    
    async def get_next_page_url(self, page) -> Optional[str]:
        """
        Get the URL of the next page with multiple selector strategies.
        
        Args:
            page: Playwright page object
            
        Returns:
            Next page URL or None
        """
        try:
            # Multiple selectors for next button
            next_selectors = [
                'a.s-pagination-next:not(.s-pagination-disabled)',
                'a[aria-label*="next page"]',
                'a[aria-label*="Next"]',
                '.a-pagination .a-last:not(.a-disabled) a'
            ]
            
            for selector in next_selectors:
                next_button = await page.query_selector(selector)
                if next_button:
                    # Check if button is actually clickable
                    is_disabled = await next_button.get_attribute('aria-disabled')
                    if is_disabled == 'true':
                        continue
                        
                    href = await next_button.get_attribute('href')
                    if href:
                        next_url = urljoin(self.base_url, href)
                        self.log(f"📍 Found next page URL: {next_url[:80]}...", "DEBUG")
                        return next_url
                        
        except Exception as e:
            self.log(f"⚠️ Error getting next page URL: {e}", "WARNING")
        
        return None
    
    async def scrape(self, search_query: str = None, search_url: str = None, max_pages: int = 5) -> List[Dict]:
        """
        Main scraping method with enhanced error handling and progress tracking.
        
        Args:
            search_query: Search query string (e.g., "laptop", "iPhone 15")
            search_url: Direct Amazon search URL (if provided, overrides search_query)
            max_pages: Maximum number of pages to scrape
            
        Returns:
            List of all scraped products
        """
        self.start_time = time.time()
        self.print_banner()
        
        # Build search URL if query provided
        if search_query and not search_url:
            encoded_query = quote(search_query)
            search_url = f"{self.base_url}/s?k={encoded_query}"
            self.log(f"🔍 Search Query: '{search_query}'", "INFO")
        elif not search_url:
            self.log("❌ Please provide either search_query or search_url", "ERROR")
            return []
        
        self.log(f"🌐 Target URL: {search_url}", "INFO")
        self.log(f"📚 Max Pages: {max_pages}", "INFO")
        self.log("=" * 60, "INFO")
        
        async with async_playwright() as p:
            browser, context = await self.setup_browser(p)
            
            try:
                page = await context.new_page()
                
                # Add stealth scripts
                await page.add_init_script("""
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    });
                    Object.defineProperty(navigator, 'plugins', {
                        get: () => [1, 2, 3, 4, 5]
                    });
                    Object.defineProperty(navigator, 'languages', {
                        get: () => ['en-US', 'en']
                    });
                    window.chrome = {
                        runtime: {}
                    };
                    Object.defineProperty(navigator, 'permissions', {
                        get: () => ({
                            query: () => Promise.resolve({ state: 'granted' })
                        })
                    });
                """)
                
                current_url = search_url
                page_num = 1
                
                while current_url and page_num <= max_pages:
                    self.log(f"\n{'='*60}", "INFO")
                    self.log(f"📖 SCRAPING PAGE {page_num} OF {max_pages}", "PROGRESS")
                    self.log(f"{'='*60}", "INFO")
                    
                    # Scrape current page
                    page_products = await self.scrape_page(page, current_url, page_num)
                    self.products.extend(page_products)
                    
                    # Show running total
                    self.log(f"📈 Running Total: {len(self.products)} products collected", "INFO")
                    
                    # Get next page URL
                    if page_num < max_pages:
                        current_url = await self.get_next_page_url(page)
                        if not current_url:
                            self.log("🏁 No more pages available", "INFO")
                            break
                        
                        # Random delay between pages (3-7 seconds)
                        delay = 3 + (asyncio.get_event_loop().time() % 4)
                        self.log(f"⏳ Waiting {delay:.1f} seconds before next page...", "INFO")
                        await asyncio.sleep(delay)
                    
                    page_num += 1
                
            except Exception as e:
                self.log(f"❌ Critical error during scraping: {e}", "ERROR")
                
            finally:
                await browser.close()
                self.log("🔒 Browser closed", "INFO")
        
        # Calculate and show statistics
        elapsed_time = time.time() - self.start_time
        self.show_summary(elapsed_time)
        
        return self.products
    
    def show_summary(self, elapsed_time: float):
        """
        Display comprehensive scraping summary.
        
        Args:
            elapsed_time: Total time taken for scraping
        """
        print(f"\n{Fore.CYAN}{'='*60}")
        print(f"{Fore.CYAN}📊 SCRAPING SUMMARY")
        print(f"{Fore.CYAN}{'='*60}")
        
        summary_data = [
            ("⏱️ Time Elapsed", f"{elapsed_time:.2f} seconds"),
            ("📦 Total Products", len(self.products)),
            ("📄 Pages Successfully Scraped", len(set(p['page_number'] for p in self.products)) if self.products else 0),
            ("❌ Failed Pages", len(self.failed_pages)),
            ("⭐ Products with Ratings", sum(1 for p in self.products if p.get('rating'))),
            ("💰 Products with Prices", sum(1 for p in self.products if p.get('current_price'))),
            ("🎯 Sponsored Products", sum(1 for p in self.products if p.get('is_sponsored'))),
            ("🚀 Prime Products", sum(1 for p in self.products if p.get('has_prime'))),
            ("🏆 Best Sellers", sum(1 for p in self.products if p.get('is_best_seller'))),
            ("✨ Amazon's Choice", sum(1 for p in self.products if p.get('is_choice')))
        ]
        
        for label, value in summary_data:
            print(f"{Fore.WHITE}{label}: {Fore.GREEN}{value}")
        
        if self.products:
            # Calculate average rating
            ratings = [p['rating'] for p in self.products if p.get('rating')]
            if ratings:
                avg_rating = sum(ratings) / len(ratings)
                print(f"{Fore.WHITE}⭐ Average Rating: {Fore.GREEN}{avg_rating:.2f}")
            
            # Show products per page
            products_per_page = len(self.products) / len(set(p['page_number'] for p in self.products))
            print(f"{Fore.WHITE}📊 Avg Products/Page: {Fore.GREEN}{products_per_page:.1f}")
        
        if self.failed_pages:
            print(f"\n{Fore.RED}Failed Pages:")
            for failed in self.failed_pages:
                print(f"  - Page {failed['page']}: {failed['error'][:50]}...")
        
        print(f"{Fore.CYAN}{'='*60}\n")
    
    def save_to_json(self, filename: str = None):
        """
        Save scraped products to JSON file with timestamp.
        
        Args:
            filename: Output filename (auto-generated if not provided)
        """
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f'amazon_products_{timestamp}.json'
        
        output_data = {
            'metadata': {
                'total_products': len(self.products),
                'scrape_date': datetime.now().isoformat(),
                'failed_pages': self.failed_pages,
                'pages_scraped': len(set(p['page_number'] for p in self.products)) if self.products else 0
            },
            'products': self.products
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2)
        
        self.log(f"💾 Data saved to '{filename}'", "SUCCESS")
        return filename
    
    def save_to_csv(self, filename: str = None):
        """
        Save scraped products to CSV file.
        
        Args:
            filename: Output filename
        """
        if not self.products:
            self.log("No products to save", "WARNING")
            return
        
        try:
            import csv
            
            if not filename:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f'amazon_products_{timestamp}.csv'
            
            # Get all unique keys
            all_keys = set()
            for product in self.products:
                all_keys.update(product.keys())
            
            # Write CSV
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=sorted(all_keys))
                writer.writeheader()
                writer.writerows(self.products)
            
            self.log(f"📊 CSV saved to '{filename}'", "SUCCESS")
            return filename
            
        except ImportError:
            self.log("CSV module not available", "ERROR")
        except Exception as e:
            self.log(f"Error saving CSV: {e}", "ERROR")


async def interactive_mode():
    """Run the scraper in interactive mode with user input."""
    scraper = AmazonScraper(headless=False, verbose=True)
    
    print(f"\n{Fore.CYAN}Welcome to Amazon Scraper Interactive Mode!")
    print(f"{Fore.WHITE}Choose an option:")
    print("1. Search by product name")
    print("2. Use a specific Amazon URL")
    print("3. Quick demo (ASUS laptops)")
    
    choice = input(f"\n{Fore.YELLOW}Enter your choice (1-3): {Fore.WHITE}")
    
    if choice == '1':
        query = input(f"{Fore.YELLOW}Enter product search term (e.g., 'iPhone 15', 'laptop'): {Fore.WHITE}")
        max_pages = input(f"{Fore.YELLOW}How many pages to scrape? (1-10, default=3): {Fore.WHITE}")
        max_pages = int(max_pages) if max_pages.isdigit() else 3
        max_pages = min(max_pages, 10)  # Limit to 10 pages
        
        products = await scraper.scrape(search_query=query, max_pages=max_pages)
        
    elif choice == '2':
        url = input(f"{Fore.YELLOW}Enter Amazon search URL: {Fore.WHITE}")
        max_pages = input(f"{Fore.YELLOW}How many pages to scrape? (1-10, default=3): {Fore.WHITE}")
        max_pages = int(max_pages) if max_pages.isdigit() else 3
        max_pages = min(max_pages, 10)
        
        products = await scraper.scrape(search_url=url, max_pages=max_pages)
        
    else:
        print(f"\n{Fore.GREEN}Running demo: Scraping ASUS laptops...")
        products = await scraper.scrape(search_query="ASUS laptop", max_pages=2)
    
    if products:
        # Save results
        print(f"\n{Fore.CYAN}Save options:")
        print("1. JSON format")
        print("2. CSV format")
        print("3. Both formats")
        print("4. Don't save")
        
        save_choice = input(f"\n{Fore.YELLOW}Enter your choice (1-4): {Fore.WHITE}")
        
        if save_choice in ['1', '3']:
            scraper.save_to_json()
        if save_choice in ['2', '3']:
            scraper.save_to_csv()
        
        # Show sample products
        print(f"\n{Fore.CYAN}Sample of scraped products:")
        for i, product in enumerate(products[:3], 1):
            print(f"\n{Fore.GREEN}Product {i}:")
            print(f"  Title: {product.get('title', 'N/A')[:80]}...")
            print(f"  Price: {product.get('current_price', 'N/A')}")
            if product.get('original_price'):
                print(f"  Original: {product['original_price']}")
            if product.get('discount_percentage'):
                print(f"  Discount: {product['discount_percentage']}")
            if product.get('rating'):
                print(f"  Rating: ⭐ {product['rating']}")
            if product.get('num_reviews'):
                print(f"  Reviews: {product['num_reviews']}")


async def main():
    """Main entry point with command line arguments."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Amazon Product Scraper with Playwright')
    parser.add_argument('-q', '--query', type=str, help='Product search query')
    parser.add_argument('-u', '--url', type=str, help='Direct Amazon search URL')
    parser.add_argument('-p', '--pages', type=int, default=3, help='Number of pages to scrape (default: 3)')
    parser.add_argument('--headless', action='store_true', help='Run in headless mode')
    parser.add_argument('--quiet', action='store_true', help='Minimal output')
    parser.add_argument('-o', '--output', type=str, help='Output filename (without extension)')
    parser.add_argument('--format', choices=['json', 'csv', 'both'], default='json', help='Output format')
    
    args = parser.parse_args()
    
    # If no arguments, run interactive mode
    if not args.query and not args.url:
        await interactive_mode()
        return
    
    # Run with command line arguments
    scraper = AmazonScraper(headless=args.headless, verbose=not args.quiet)
    
    products = await scraper.scrape(
        search_query=args.query,
        search_url=args.url,
        max_pages=args.pages
    )
    
    if products and args.output:
        if args.format in ['json', 'both']:
            scraper.save_to_json(f"{args.output}.json")
        if args.format in ['csv', 'both']:
            scraper.save_to_csv(f"{args.output}.csv")
    elif products:
        if args.format in ['json', 'both']:
            scraper.save_to_json()
        if args.format in ['csv', 'both']:
            scraper.save_to_csv()


if __name__ == "__main__":
    # Check for required packages
    try:
        import colorama
    except ImportError:
        print("Installing required package: colorama")
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "colorama"])
        import colorama
    
    # Run the scraper
    asyncio.run(main())
    
    
'''
pip install playwright==1.41.0 colorama==0.4.6 asyncio
playwright install chromium


'''
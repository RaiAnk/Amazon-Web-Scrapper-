# Amazon Product Scraper - Complete Setup Guide

## 📋 Requirements

### requirements.txt
```
playwright==1.41.0
colorama==0.4.6
asyncio
```

## 🚀 Installation Steps

### 1. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 2. Install Playwright Browsers
```bash
playwright install chromium
# Or install all browsers:
# playwright install
```

### 3. (Optional) Install with system dependencies on Linux
```bash
playwright install --with-deps chromium
```

## 💻 Usage Examples

### Interactive Mode (Easiest for Beginners)
```bash
python amazon_scraper.py
```
This will launch an interactive menu where you can:
- Search by product name
- Enter a specific Amazon URL
- Run a demo scrape

### Command Line Mode

#### Search by Product Name
```bash
# Search for "laptop" and scrape 3 pages
python amazon_scraper.py -q "laptop" -p 3

# Search for "iPhone 15" in headless mode
python amazon_scraper.py -q "iPhone 15" --headless -p 5

# Search and save with custom filename
python amazon_scraper.py -q "gaming mouse" -o my_products --format both
```

#### Use Specific URL
```bash
# Scrape from a specific Amazon search URL
python amazon_scraper.py -u "https://www.amazon.in/s?k=headphones" -p 2

# Quiet mode with JSON output
python amazon_scraper.py -u "YOUR_URL" --quiet --format json
```

#### Advanced Options
```bash
# Headless mode with CSV output
python amazon_scraper.py -q "tablet" --headless --format csv -p 4

# Minimal output with custom filename
python amazon_scraper.py -q "books" --quiet -o books_data --format both
```

## 🎯 Key Features

### Visual Feedback
- **Color-coded logs**: Different colors for INFO, SUCCESS, WARNING, ERROR
- **Progress bars**: Visual indication of scraping progress
- **Real-time updates**: See what's being scraped as it happens
- **Summary statistics**: Comprehensive overview after scraping

### Error Handling
- **Automatic retries**: Up to 3 retries for failed pages
- **Timeout management**: Shorter, configurable timeouts
- **Anti-detection measures**: Browser fingerprint randomization
- **Graceful failures**: Continues scraping even if some pages fail

### Data Extraction
- **Comprehensive data points**:
  - Product title and ASIN
  - Current and original prices
  - Discount percentages
  - Ratings and review counts
  - Prime eligibility
  - Sponsored/Best Seller/Amazon's Choice badges
  - Delivery information
  - Product images

### Output Formats
- **JSON**: Structured data with metadata
- **CSV**: Spreadsheet-compatible format
- **Both**: Save in both formats simultaneously
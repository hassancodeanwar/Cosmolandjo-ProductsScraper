# Cosmolandjo Products Scraper

A Python web scraper that extracts product data from cosmolandjo.com and exports it to Excel.
<img width="2560" height="1440" alt="image" src="https://github.com/user-attachments/assets/200e3120-bbe7-4b8b-925a-06f068e43eac" />

## What It Does

This scraper collects complete product information from the Cosmolandjo e-commerce website including:
- Product names and descriptions
- Prices (original and sale prices)
- Product URLs and images
- Brand, availability, and specifications

The data is automatically saved in Excel, CSV, and JSON formats.

## Installation

```bash
pip install requests beautifulsoup4 pandas openpyxl
```

## Usage

1. Run the scraper:
```bash
python cosmolandjo_scraper.py
```

2. Type `yes` when prompted

3. Get your Excel file: `cosmolandjo_products_with_descriptions.xlsx`

## Configuration

Edit these settings in the script:

```python
START_PAGE = 1      # First page to scrape
END_PAGE = 128      # Last page to scrape (128 pages total)
DELAY_BETWEEN_PAGES = 1     # Delay between pages
DELAY_BETWEEN_PRODUCTS = 2  # Delay between products
```

**Tip:** Start with `END_PAGE = 3` to test before scraping all pages.

## How It Works

1. **Phase 1:** Scrapes all product listing pages (1-128) and collects product URLs
2. **Phase 2:** Visits each product page and extracts detailed information
3. **Output:** Saves everything to organized Excel/CSV/JSON files

## Time Required

- Testing (3 pages): ~5 minutes
- Full scraping (128 pages): 3-6 hours

## Output Example

Your Excel file will contain columns like:
- title
- description
- price / sale_price / original_price
- url
- image_url
- brand
- specifications

---

## Author

**Hassan Anwar**

---

**Simple, automated, and ready to use!**

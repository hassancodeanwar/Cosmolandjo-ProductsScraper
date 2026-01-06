import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import json
import re
from urllib.parse import urljoin
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class CosmolandjoScraper:
    def __init__(self):
        self.base_url = "https://cosmolandjo.com/"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Referer': 'https://cosmolandjo.com/'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    def scrape_product_details(self, product_url):
        """
        Scrape detailed information from individual product page
        """
        try:
            logger.info(f"Fetching product details: {product_url}")
            response = self.session.get(product_url, timeout=15)
            
            if response.status_code != 200:
                logger.warning(f"Failed to fetch product page: Status {response.status_code}")
                return None
            
            soup = BeautifulSoup(response.text, 'html.parser')
            details = {}
            
            # Extract product description
            # Try multiple common selectors for product descriptions
            description_selectors = [
                {'class': 'product-description'},
                {'class': 'description'},
                {'id': 'product-description'},
                {'class': 'product-details'},
                {'class': 'product-info'},
                {'itemprop': 'description'},
            ]
            
            description_text = None
            for selector in description_selectors:
                desc_element = soup.find(['div', 'p', 'section'], selector)
                if desc_element:
                    description_text = desc_element.get_text(separator=' ', strip=True)
                    if len(description_text) > 20:  # Valid description should be substantial
                        break
            
            # If not found by selector, look for common patterns
            if not description_text:
                # Look for any div/section that might contain description
                all_divs = soup.find_all(['div', 'section', 'article'])
                for div in all_divs:
                    text = div.get_text(separator=' ', strip=True)
                    # Check if this looks like a product description
                    if len(text) > 50 and len(text) < 2000:
                        # Avoid navigation, footer, header text
                        if not any(word in text.lower() for word in ['copyright', 'all rights reserved', 'menu', 'navigation']):
                            description_text = text
                            break
            
            details['description'] = description_text if description_text else "No description found"
            
            # Extract additional details if available
            # Product title
            title_tag = soup.find('h1')
            if title_tag:
                details['full_title'] = title_tag.get_text(strip=True)
            
            # Product specifications/features
            specs = []
            spec_lists = soup.find_all(['ul', 'ol'])
            for spec_list in spec_lists:
                items = spec_list.find_all('li')
                if items and len(items) < 20:  # Reasonable number of specs
                    specs.extend([item.get_text(strip=True) for item in items])
            
            if specs:
                details['specifications'] = ' | '.join(specs)
            
            # Brand
            brand = soup.find(['span', 'div', 'a'], {'class': re.compile(r'brand', re.I)})
            if brand:
                details['brand'] = brand.get_text(strip=True)
            
            # Category
            category = soup.find(['span', 'div', 'a'], {'class': re.compile(r'category', re.I)})
            if category:
                details['category'] = category.get_text(strip=True)
            
            # Additional images
            images = soup.find_all('img')
            product_images = []
            for img in images:
                img_url = img.get('src') or img.get('data-src')
                if img_url and 'product' in img_url.lower():
                    product_images.append(img_url)
            
            if product_images:
                details['additional_images'] = ' | '.join(product_images[:5])  # Limit to 5 images
            
            return details
            
        except Exception as e:
            logger.error(f"Error scraping product details from {product_url}: {e}")
            return None

    def extract_products_from_page(self, html_content):
        """
        Extract product information from a page
        """
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Find all product links
        product_links = soup.find_all('a', href=re.compile(r'/product-details-4411/product/'))
        
        products = []
        seen_urls = set()
        
        for link in product_links:
            product_url = urljoin(self.base_url, link['href'])
            
            # Skip duplicates
            if product_url in seen_urls:
                continue
            seen_urls.add(product_url)
            
            # Initialize product data
            product_data = {
                'url': product_url,
                'sku': product_url.split('/')[-1] if product_url else None
            }
            
            # Find the parent container for this product
            parent = link.find_parent(['div', 'article', 'li'])
            if parent:
                # Extract image
                img = parent.find('img')
                if img:
                    product_data['image_url'] = img.get('src') or img.get('data-src')
                    # Sometimes title is in alt text
                    if not product_data.get('title') and img.get('alt'):
                        product_data['title'] = img.get('alt')
                
                # Extract all text from parent
                parent_text = parent.get_text(separator='|', strip=True)
                
                # Extract title - look for the product name
                text_parts = [p.strip() for p in parent_text.split('|') if p.strip()]
                for part in text_parts:
                    # Skip if it contains price patterns
                    if re.search(r'JD[\d.]+', part):
                        continue
                    # Skip if it contains discount patterns
                    if re.search(r'\d+%\s*off', part, re.IGNORECASE):
                        continue
                    # Skip very short text
                    if len(part) < 5:
                        continue
                    # This is likely the title
                    if not product_data.get('title') or len(part) > len(product_data.get('title', '')):
                        product_data['title'] = part
                
                # Extract prices
                prices = re.findall(r'JD\s*([\d.,]+)', parent_text)
                if prices:
                    # Clean prices
                    prices = [p.replace(',', '') for p in prices]
                    if len(prices) >= 2:
                        # First price is usually sale price, second is original
                        product_data['sale_price'] = float(prices[0])
                        product_data['original_price'] = float(prices[1])
                        product_data['discount_percent'] = round(
                            (1 - product_data['sale_price'] / product_data['original_price']) * 100, 0
                        )
                    elif len(prices) == 1:
                        product_data['price'] = float(prices[0])
                
                # Extract discount percentage if available
                discount_match = re.search(r'(\d+)%\s*off', parent_text, re.IGNORECASE)
                if discount_match and 'discount_percent' not in product_data:
                    product_data['discount_percent'] = int(discount_match.group(1))
            
            products.append(product_data)
        
        return products

    def scrape_page(self, page_number):
        """
        Scrape a single page
        """
        url = f"{self.base_url}?ep_no={page_number}"
        
        try:
            logger.info(f"Scraping page {page_number}: {url}")
            response = self.session.get(url, timeout=15)
            
            if response.status_code != 200:
                logger.warning(f"Failed to fetch page {page_number}: Status {response.status_code}")
                return []
            
            products = self.extract_products_from_page(response.text)
            
            # Add page number to each product
            for product in products:
                product['page_number'] = page_number
            
            logger.info(f"✓ Page {page_number}: Found {len(products)} products")
            return products
            
        except Exception as e:
            logger.error(f"Error scraping page {page_number}: {e}")
            return []

    def scrape_all_pages_with_details(self, start_page=1, end_page=128, delay=1, detail_delay=2):
        """
        Scrape all pages and collect detailed information for each product
        
        Args:
            start_page (int): First page to scrape
            end_page (int): Last page to scrape
            delay (float): Delay in seconds between page requests
            detail_delay (float): Delay in seconds between product detail requests
        """
        all_products = []
        failed_pages = []
        failed_products = []
        
        logger.info(f"Starting scrape from page {start_page} to {end_page}")
        logger.info(f"Total pages to scrape: {end_page - start_page + 1}")
        
        # Step 1: Collect all product URLs
        for page_num in range(start_page, end_page + 1):
            try:
                products = self.scrape_page(page_num)
                if products:
                    all_products.extend(products)
                else:
                    logger.warning(f"No products found on page {page_num}")
                    failed_pages.append(page_num)
                
                # Progress update every 10 pages
                if page_num % 10 == 0:
                    logger.info(f"Progress: {page_num}/{end_page} pages completed. Total products: {len(all_products)}")
                
                # Rate limiting
                time.sleep(delay)
                
            except KeyboardInterrupt:
                logger.info(f"\n⚠ Scraping interrupted by user at page {page_num}")
                break
            except Exception as e:
                logger.error(f"Unexpected error on page {page_num}: {e}")
                failed_pages.append(page_num)
                continue
        
        # Step 2: Scrape detailed information for each product
        logger.info(f"\n{'='*60}")
        logger.info(f"COLLECTING PRODUCT DETAILS")
        logger.info(f"{'='*60}")
        logger.info(f"Total products to process: {len(all_products)}")
        
        for idx, product in enumerate(all_products, 1):
            try:
                product_url = product.get('url')
                if not product_url:
                    continue
                
                # Scrape product details
                details = self.scrape_product_details(product_url)
                
                if details:
                    # Merge details into product data
                    product.update(details)
                    logger.info(f"✓ ({idx}/{len(all_products)}) Scraped details for: {product.get('title', 'Unknown')[:50]}")
                else:
                    failed_products.append(product_url)
                    logger.warning(f"✗ ({idx}/{len(all_products)}) Failed to get details for: {product_url}")
                
                # Progress update every 10 products
                if idx % 10 == 0:
                    logger.info(f"Details progress: {idx}/{len(all_products)} products processed")
                
                # Rate limiting
                time.sleep(detail_delay)
                
            except KeyboardInterrupt:
                logger.info(f"\n⚠ Detail scraping interrupted by user at product {idx}")
                break
            except Exception as e:
                logger.error(f"Error processing product {idx}: {e}")
                failed_products.append(product.get('url', 'Unknown'))
                continue
        
        # Final summary
        logger.info(f"\n{'='*60}")
        logger.info(f"SCRAPING COMPLETED")
        logger.info(f"{'='*60}")
        logger.info(f"Total products scraped: {len(all_products)}")
        logger.info(f"Products with details: {len([p for p in all_products if 'description' in p])}")
        logger.info(f"Pages scraped: {end_page - start_page + 1 - len(failed_pages)}/{end_page - start_page + 1}")
        
        if failed_pages:
            logger.warning(f"Failed pages: {failed_pages}")
        if failed_products:
            logger.warning(f"Failed product details: {len(failed_products)}")
        
        return pd.DataFrame(all_products)

    def save_to_formats(self, dataframe, base_filename='cosmolandjo_products'):
        """
        Save scraped data to multiple formats
        """
        if dataframe.empty:
            logger.warning("No data to save")
            return
        
        # Remove duplicates based on URL
        original_count = len(dataframe)
        dataframe = dataframe.drop_duplicates(subset=['url'], keep='first')
        if len(dataframe) < original_count:
            logger.info(f"Removed {original_count - len(dataframe)} duplicate products")
        
        # Save to CSV
        csv_file = f'{base_filename}.csv'
        dataframe.to_csv(csv_file, index=False, encoding='utf-8-sig')
        logger.info(f"✓ Saved to {csv_file}")
        
        # Save to JSON
        json_file = f'{base_filename}.json'
        dataframe.to_json(json_file, orient='records', indent=2, force_ascii=False)
        logger.info(f"✓ Saved to {json_file}")
        
        # Save to Excel
        try:
            excel_file = f'{base_filename}.xlsx'
            dataframe.to_excel(excel_file, index=False, engine='openpyxl')
            logger.info(f"✓ Saved to {excel_file}")
        except Exception as e:
            logger.warning(f"Could not save to Excel: {e}")
        
        # Print summary statistics
        logger.info(f"\n{'='*60}")
        logger.info(f"DATA SUMMARY")
        logger.info(f"{'='*60}")
        logger.info(f"Total unique products: {len(dataframe)}")
        logger.info(f"Columns: {dataframe.columns.tolist()}")
        
        if 'description' in dataframe.columns:
            products_with_desc = dataframe[dataframe['description'].notna() & (dataframe['description'] != 'No description found')]
            logger.info(f"Products with descriptions: {len(products_with_desc)} ({len(products_with_desc)/len(dataframe)*100:.1f}%)")
        
        if 'price' in dataframe.columns or 'sale_price' in dataframe.columns:
            price_col = 'sale_price' if 'sale_price' in dataframe.columns else 'price'
            price_data = pd.to_numeric(dataframe[price_col], errors='coerce')
            logger.info(f"Price range: JD{price_data.min():.2f} - JD{price_data.max():.2f}")
            logger.info(f"Average price: JD{price_data.mean():.2f}")
        
        if 'discount_percent' in dataframe.columns:
            discounted = dataframe[dataframe['discount_percent'].notna()]
            logger.info(f"Products with discounts: {len(discounted)} ({len(discounted)/len(dataframe)*100:.1f}%)")


def main():
    scraper = CosmolandjoScraper()
    
    # Configuration
    START_PAGE = 1
    END_PAGE = 128
    DELAY_BETWEEN_PAGES = 1  # seconds
    DELAY_BETWEEN_PRODUCTS = 2  # seconds (be respectful to the server)
    
    print("\n" + "="*60)
    print("COSMOLANDJO PRODUCT SCRAPER (WITH DESCRIPTIONS)")
    print("="*60)
    print(f"Scraping pages {START_PAGE} to {END_PAGE}")
    print(f"Estimated time for pages: ~{(END_PAGE - START_PAGE + 1) * DELAY_BETWEEN_PAGES / 60:.1f} minutes")
    print(f"Additional time for product details will vary based on total products")
    print("="*60 + "\n")
    
    # Ask for confirmation
    response = input("Do you want to start scraping? (yes/no): ").lower().strip()
    if response not in ['yes', 'y']:
        print("Scraping cancelled.")
        return
    
    print("\n🚀 Starting scrape...\n")
    
    # Scrape all pages with details
    products_df = scraper.scrape_all_pages_with_details(
        start_page=START_PAGE,
        end_page=END_PAGE,
        delay=DELAY_BETWEEN_PAGES,
        detail_delay=DELAY_BETWEEN_PRODUCTS
    )
    
    if not products_df.empty:
        # Save results
        scraper.save_to_formats(products_df, 'cosmolandjo_products_with_descriptions')
        
        # Show sample data
        print("\n" + "="*60)
        print("SAMPLE DATA (First 3 products)")
        print("="*60)
        
        # Select relevant columns for display
        display_cols = ['title', 'description', 'price', 'sale_price', 'url']
        available_cols = [col for col in display_cols if col in products_df.columns]
        
        pd.set_option('display.max_colwidth', 100)
        print(products_df[available_cols].head(3).to_string())
    else:
        logger.error("No products were scraped!")


if __name__ == "__main__":
    main()

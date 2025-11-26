import scrape
import psycopg2
import re


website_links = [
    "https://www.theunitedeffort.org/resources/shelter/",
    "https://www.pge.com/en/account/billing-and-assistance/financial-assistance/california-alternate-rates-for-energy-program.html",
    "https://www.havensafe.org/news/i-need-a-job-today",
    "https://www.californialifeline.com/en/eligibility_requirements",
    "https://www.cdss.ca.gov/capi",
    "https://preventhomelessness.org/",
    "https://www.hud.gov/helping-americans/housing-choice-vouchers-homeless-veterans",
    "https://www.cdss.ca.gov/in-home-supportive-services",
    "https://www.csd.ca.gov/pages/liheapprogram.aspx",
    "https://www.dmv.ca.gov/portal/driver-licenses-identification-cards/identification-id-cards/",
    "https://www.ssa.gov/disability",
    "https://www.fns.usda.gov/wic",
    "https://www.ssa.gov/ssi",
    "https://www.va.gov/disability/",
    "https://www.va.gov/disability/eligibility/",
    "https://www.va.gov/pension/",
    "https://www.va.gov/pension/eligibility/",
    "https://www.vta.org/programs/access",
    ]


def final_text_cleanup(content):
    """Final aggressive cleanup of text content"""
    if not content or len(content.strip()) < 10:
        return "No content available"
    
    # Remove any remaining problematic characters
    content = re.sub(r'[^\w\s\.,\!\?\;\:\-\(\)\/\']', ' ', content)
    
    # Normalize all whitespace to single spaces
    content = re.sub(r'\s+', ' ', content)
    
    # Split into words and filter out very short artifacts
    words = content.split()
    cleaned_words = []
    
    for word in words:
        word = word.strip('.,!?;:-()/')
        # Keep words that are meaningful (length > 1 or common short words)
        if len(word) > 1 or word.lower() in ['a', 'an', 'the', 'is', 'in', 'at', 'on', 'to', 'of', 'or', 'and']:
            cleaned_words.append(word)
    
    # Rejoin and limit length to prevent overly long content
    cleaned_content = ' '.join(cleaned_words)
    
    # Truncate if too long (optional - adjust as needed)
    if len(cleaned_content) > 5000:
        cleaned_content = cleaned_content[:5000] + "..."
    
    return cleaned_content.strip()


def get_website_content(url):
    print(f"  -> Scraping HTML...")
    html_content = scrape.scraper(url)
    
    print(f"  -> Extracting body content...")
    body_content = scrape.extract_body_content(html_content)
    
    print(f"  -> Cleaning content...")
    cleaned_content = scrape.clean_body_content(body_content)
    
    print(f"  -> Final cleanup...")
    final_content = final_text_cleanup(cleaned_content)
    
    print(f"  -> Content length: {len(final_content)} characters")
    
    return final_content


def get_website_content_alternative(url):
    """Alternative method using the new readable content extractor"""
    print(f"  -> Using alternative extraction method...")
    content = scrape.get_readable_content(url)
    final_content = final_text_cleanup(content)
    print(f"  -> Content length: {len(final_content)} characters")
    return final_content


def create_db_connection():
    conn = psycopg2.connect(
        host="localhost",
        dbname="wayhome_data",
    )

    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS wayhome_data_table (
            website_url TEXT PRIMARY KEY,
            content TEXT,
            content_length INTEGER,
            scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    conn.commit()
    cur.close()
    conn.close()


def store_in_database(url, content):
    create_db_connection()
    conn = psycopg2.connect(
        host="localhost",
        dbname="wayhome_data",
    )

    cur = conn.cursor()
    
    # Store with content length for easy monitoring
    cur.execute("""
        INSERT INTO wayhome_data_table (website_url, content, content_length) VALUES 
            (%s, %s, %s)
        ON CONFLICT (website_url) 
        DO UPDATE SET 
            content = EXCLUDED.content,
            content_length = EXCLUDED.content_length,
            scraped_at = CURRENT_TIMESTAMP;
    """, (url, content, len(content)))

    conn.commit()
    cur.close()
    conn.close()


def main():
    for url in website_links:
        print(f"\nProcessing: {url}")
        
        try:
            # Try the standard method first
            content = get_website_content(url)
            
            # If content is too short or seems problematic, try alternative method
            if len(content) < 50 or "No content" in content or "extraction failed" in content.lower():
                print("  -> Standard method failed, trying alternative...")
                content = get_website_content_alternative(url)
            
            print(f"  -> Preview: {content[:150]}...")
            
            store_in_database(url, content)
            print(f"  -> ✓ Successfully stored content")
            
        except Exception as e:
            print(f"  -> ✗ Error processing {url}: {str(e)}")
            # Store error info instead of failing completely
            store_in_database(url, f"Error: Failed to scrape content - {str(e)}")


if __name__ == "__main__":
    main()
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
import time
import re



def scraper(url):
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")  # Run in headless mode
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
   
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )
    
    try:
        driver.set_page_load_timeout(45)  # Increase timeout to 45 seconds
        driver.get(url)
        
        # Wait for page to fully render
        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # Scroll to trigger lazy-loaded content
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)  # Allow time for content to load
        
        return driver.page_source
    except Exception as e:
        print(f"Error loading {url}: {str(e)}")
        return "<html><body>Error loading page</body></html>"
    finally:
        driver.quit()



def clean_body_content(body_content):
    try:
        soup = BeautifulSoup(body_content, "html.parser")
        
        # Remove ALL unnecessary elements
        for element in soup(["script", "style", "noscript", "header", "footer", 
                            "nav", "aside", "form", "iframe", "svg", "meta", "link",
                            "button", "input", "select", "textarea", "img"]):
            element.decompose()
        
        # Get text from specific content areas first
        content_areas = soup.find_all(['main', 'article', 'section', 'div'], 
                                    class_=re.compile(r'content|main|article|post', re.I))
        
        if content_areas:
            # Focus on main content areas
            text_parts = []
            for area in content_areas:
                text_parts.append(area.get_text(separator=' ', strip=True))
            text = ' '.join(text_parts)
        else:
            # Fallback to all text
            text = soup.get_text(separator=' ', strip=True)
        
        # Aggressive cleaning
        if not text or text.strip() == "":
            return "No content found"
            
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)  # All whitespace becomes single space
        text = re.sub(r'\n+', ' ', text)  # Remove all newlines
        text = re.sub(r'\t+', ' ', text)  # Remove all tabs
        
        # Remove special characters and artifacts
        text = re.sub(r'[^\w\s\.,\!\?\;\:\-\(\)\/]', '', text)  # Keep only basic punctuation
        text = re.sub(r'\s{2,}', ' ', text)  # Multiple spaces to single space
        
        # Split into sentences and clean
        sentences = re.split(r'[.!?]+', text)
        cleaned_sentences = []
        
        for sentence in sentences:
            sentence = sentence.strip()
            # Only keep sentences that are substantial (more than 10 characters)
            if len(sentence) > 10 and not sentence.isdigit():
                cleaned_sentences.append(sentence)
        
        # Join sentences back together
        cleaned_text = '. '.join(cleaned_sentences)
        
        # Final cleanup
        cleaned_text = cleaned_text.strip()
        if cleaned_text and not cleaned_text.endswith('.'):
            cleaned_text += '.'
            
        return cleaned_text if cleaned_text else "No meaningful content found"
        
    except Exception as e:
        print(f"Error cleaning content: {str(e)}")
        return "Content extraction failed"


def extract_body_content(html_content):
    soup = BeautifulSoup(html_content, "html.parser")
    body_content = soup.body
    if body_content:
        return str(body_content)
    return ""


def get_readable_content(url):
    """Alternative method focusing on readable content only"""
    try:
        html_content = scraper(url)
        soup = BeautifulSoup(html_content, "html.parser")
        
        # Try to find main content containers
        main_content = None
        for selector in ['main', 'article', '[role="main"]', '.content', '.main-content', '#content']:
            main_content = soup.select_one(selector)
            if main_content:
                break
        
        if not main_content:
            main_content = soup.body
            
        if main_content:
            # Remove unwanted elements
            for element in main_content(["script", "style", "nav", "header", "footer", 
                                       "aside", "form", "button", "input", "img", "svg"]):
                element.decompose()
            
            # Get clean text
            text = main_content.get_text(separator=' ', strip=True)
            
            # Clean the text
            text = re.sub(r'\s+', ' ', text)
            text = re.sub(r'[^\w\s\.,\!\?\;\:\-\(\)\/]', ' ', text)
            text = re.sub(r'\s{2,}', ' ', text)
            
            # Remove very short words and clean up
            words = text.split()
            meaningful_words = [word for word in words if len(word) > 2 or word.lower() in ['a', 'an', 'the', 'is', 'in', 'at', 'on', 'to']]
            
            return ' '.join(meaningful_words).strip()
            
        return "No content found"
        
    except Exception as e:
        print(f"Error in get_readable_content: {str(e)}")
        return "Content extraction failed"
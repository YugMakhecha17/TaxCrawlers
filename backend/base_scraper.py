
import asyncio
import aiohttp
from bs4 import BeautifulSoup
from datetime import datetime
import hashlib
from urllib.parse import urljoin, urlparse
from typing import List, Dict, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BaseScraper:
    """Base class for all scrapers"""
    
    def __init__(self, source_name: str, base_url: str, credibility: float):
        self.source_name = source_name
        self.base_url = base_url
        self.credibility = credibility
        self.session = None
    
    async def init_session(self):
        """Initialize aiohttp session"""
        if not self.session:
            self.session = aiohttp.ClientSession(
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }
            )
    
    async def close_session(self):
        """Close aiohttp session"""
        if self.session:
            await self.session.close()
    
    async def fetch_page(self, url: str) -> Optional[str]:
        """Fetch HTML content from URL"""
        try:
            await self.init_session()
            async with self.session.get(url, timeout=30) as response:
                if response.status == 200:
                    return await response.text()
                logger.warning(f"Failed to fetch {url}: Status {response.status}")
        except Exception as e:
            logger.error(f"Error fetching {url}: {str(e)}")
        return None
    
    def generate_doc_id(self, url: str, title: str) -> str:
        """Generate unique document ID"""
        content = f"{url}_{title}"
        return hashlib.md5(content.encode()).hexdigest()
    
    async def scrape(self) -> List[Dict]:
        """Override this method in child classes"""
        raise NotImplementedError


class KPMGScraper(BaseScraper):
    """Scraper for KPMG Tax Insights"""
    
    def __init__(self):
        super().__init__(
            source_name="KPMG Tax Insights",
            base_url="https://kpmg.com/in/en/insights/tax.html",
            credibility=0.9
        )
    
    async def scrape(self) -> List[Dict]:
        """Scrape KPMG tax insights articles"""
        documents = []
        html = await self.fetch_page(self.base_url)
        
        if not html:
            return documents
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Find article links (adjust selectors based on actual site structure)
        articles = soup.find_all('article') or soup.find_all('div', class_='article')
        
        for article in articles[:20]:  # Limit to 20 most recent
            try:
                title_elem = article.find(['h2', 'h3', 'a'])
                link_elem = article.find('a', href=True)
                
                if not title_elem or not link_elem:
                    continue
                
                title = title_elem.get_text(strip=True)
                url = urljoin(self.base_url, link_elem['href'])
                
                # Fetch full article
                article_html = await self.fetch_page(url)
                if article_html:
                    article_soup = BeautifulSoup(article_html, 'html.parser')
                    
                    # Extract main content
                    content_elem = (
                        article_soup.find('article') or 
                        article_soup.find('div', class_='content') or
                        article_soup.find('main')
                    )
                    
                    content = content_elem.get_text(strip=True) if content_elem else ""
                    
                    # Extract date if available
                    date_elem = article_soup.find('time') or article_soup.find(class_='date')
                    pub_date = date_elem.get_text(strip=True) if date_elem else datetime.now().strftime("%Y-%m-%d")
                    
                    documents.append({
                        'doc_id': self.generate_doc_id(url, title),
                        'title': title,
                        'content': content,
                        'url': url,
                        'source': self.source_name,
                        'credibility': self.credibility,
                        'publication_date': pub_date,
                        'scraped_at': datetime.now().isoformat(),
                        'doc_type': 'article',
                        'tags': ['GST', 'Tax', 'India', 'KPMG']
                    })
                    
                    logger.info(f"Scraped: {title}")
                    
            except Exception as e:
                logger.error(f"Error processing article: {str(e)}")
                continue
        
        return documents


class DrishtiIASScraper(BaseScraper):
    """Scraper for Drishti IAS GST updates"""
    
    def __init__(self):
        super().__init__(
            source_name="Drishti IAS",
            base_url="https://www.drishtiias.com",
            credibility=0.85
        )
    
    async def scrape(self) -> List[Dict]:
        """Scrape Drishti IAS articles"""
        documents = []
        
        # Search for GST-related articles
        search_urls = [
            f"{self.base_url}/daily-updates/daily-news-analysis",
            f"{self.base_url}/to-the-points/paper3/goods-and-services-tax-gst-1"
        ]
        
        for search_url in search_urls:
            html = await self.fetch_page(search_url)
            if not html:
                continue
            
            soup = BeautifulSoup(html, 'html.parser')
            article_links = soup.find_all('a', href=True)
            
            # Filter GST-related links
            gst_links = [
                urljoin(self.base_url, link['href']) 
                for link in article_links 
                if 'gst' in link['href'].lower() or 'tax' in link.get_text().lower()
            ][:15]
            
            for url in gst_links:
                try:
                    article_html = await self.fetch_page(url)
                    if not article_html:
                        continue
                    
                    article_soup = BeautifulSoup(article_html, 'html.parser')
                    
                    title_elem = article_soup.find('h1')
                    title = title_elem.get_text(strip=True) if title_elem else "Untitled"
                    
                    content_elem = article_soup.find('article') or article_soup.find(class_='content')
                    content = content_elem.get_text(strip=True) if content_elem else ""
                    
                    documents.append({
                        'doc_id': self.generate_doc_id(url, title),
                        'title': title,
                        'content': content,
                        'url': url,
                        'source': self.source_name,
                        'credibility': self.credibility,
                        'publication_date': datetime.now().strftime("%Y-%m-%d"),
                        'scraped_at': datetime.now().isoformat(),
                        'doc_type': 'article',
                        'tags': ['GST', 'Tax', 'India', 'Current Affairs']
                    })
                    
                    logger.info(f"Scraped: {title}")
                    
                except Exception as e:
                    logger.error(f"Error processing {url}: {str(e)}")
                    continue
        
        return documents


class GovIndiaScaper(BaseScraper):
    """Scraper for India.gov.in"""
    
    def __init__(self):
        super().__init__(
            source_name="India.gov.in",
            base_url="https://india.gov.in",
            credibility=0.95
        )
    
    async def scrape(self) -> List[Dict]:
        """Scrape government portal for GST information"""
        documents = []
        
        # Target specific GST-related pages
        gst_pages = [
            "/topics/taxation/goods-service-tax",
            "/topics/finance/indirect-taxes"
        ]
        
        for page in gst_pages:
            url = urljoin(self.base_url, page)
            html = await self.fetch_page(url)
            
            if not html:
                continue
            
            soup = BeautifulSoup(html, 'html.parser')
            
            title = soup.find('h1')
            title_text = title.get_text(strip=True) if title else "Government GST Information"
            
            # Extract all content
            content = soup.get_text(separator='\n', strip=True)
            
            documents.append({
                'doc_id': self.generate_doc_id(url, title_text),
                'title': title_text,
                'content': content,
                'url': url,
                'source': self.source_name,
                'credibility': self.credibility,
                'publication_date': datetime.now().strftime("%Y-%m-%d"),
                'scraped_at': datetime.now().isoformat(),
                'doc_type': 'government_page',
                'tags': ['GST', 'Official', 'Government', 'India']
            })
            
            logger.info(f"Scraped government page: {title_text}")
        
        return documents


class ScraperOrchestrator:
    """Orchestrates all scrapers"""
    
    def __init__(self):
        self.scrapers = [
            KPMGScraper(),
            DrishtiIASScraper(),
            GovIndiaScaper()
        ]
    
    async def run_all_scrapers(self) -> List[Dict]:
        """Run all scrapers concurrently"""
        all_documents = []
        
        tasks = [scraper.scrape() for scraper in self.scrapers]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for scraper, result in zip(self.scrapers, results):
            if isinstance(result, Exception):
                logger.error(f"Scraper {scraper.source_name} failed: {str(result)}")
            else:
                all_documents.extend(result)
                logger.info(f"{scraper.source_name}: Collected {len(result)} documents")
        
        for scraper in self.scrapers:
            await scraper.close_session()
        
        return all_documents
    
    async def run_single_scraper(self, scraper_name: str) -> List[Dict]:
        """Run a specific scraper"""
        for scraper in self.scrapers:
            if scraper.source_name == scraper_name:
                try:
                    documents = await scraper.scrape()
                    await scraper.close_session()
                    return documents
                except Exception as e:
                    logger.error(f"Error running {scraper_name}: {str(e)}")
                    await scraper.close_session()
                    return []
        return []

async def main():
    """Example of running the scraper system"""
    orchestrator = ScraperOrchestrator()
    
    print("Starting scraping process...")
    documents = await orchestrator.run_all_scrapers()
    
    print(f"\nTotal documents collected: {len(documents)}")
    print("\nSample document:")
    if documents:
        doc = documents[0]
        print(f"Title: {doc['title']}")
        print(f"Source: {doc['source']}")
        print(f"URL: {doc['url']}")
        print(f"Content preview: {doc['content'][:200]}...")


if __name__ == "__main__":
    asyncio.run(main())
import schedule
import time
import asyncio
from src.scrapers.orchestrator import ScraperOrchestrator
from src.pipeline.processor import DataPipeline
from src.database.vector_db import VectorDatabase

async def scraping_job():
    print("Starting scheduled scraping...")
    
    # Scrape
    orchestrator = ScraperOrchestrator()
    documents = await orchestrator.run_all_scrapers()
    
    # Process
    pipeline = DataPipeline()
    chunks = await pipeline.process_documents(documents)
    
    # Store
    vector_db = VectorDatabase()
    vector_db.initialize_index()
    vector_db.upsert_chunks(chunks)
    
    print(f"Completed: {len(chunks)} chunks stored")

def run_job():
    asyncio.run(scraping_job())

# Schedule daily at 2 AM
schedule.every().day.at("02:00").do(run_job)

print("Scheduler started...")
while True:
    schedule.run_pending()
    time.sleep(60)
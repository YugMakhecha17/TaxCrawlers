"""
GST Agent Platform - Data Processing & Embedding Pipeline
Handles document cleaning, chunking, embedding, and vector storage
"""

import re
import tiktoken
from typing import List, Dict, Tuple
import hashlib
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Processes and cleans scraped documents"""
    
    def __init__(self):
        self.encoding = tiktoken.get_encoding("cl100k_base")
    
    def clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove special characters but keep Indian currency symbols
        text = re.sub(r'[^\w\s.,!?;:()\-₹%/@]', '', text)
        
        # Remove common boilerplate
        boilerplate_patterns = [
            r'Cookie Policy.*',
            r'Privacy Policy.*',
            r'Terms and Conditions.*',
            r'Subscribe to.*newsletter',
            r'Share this article.*',
        ]
        
        for pattern in boilerplate_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
        
        return text.strip()
    
    def extract_metadata(self, document: Dict) -> Dict:
        """Extract and enhance metadata from document"""
        metadata = {
            'doc_id': document.get('doc_id'),
            'title': document.get('title'),
            'source': document.get('source'),
            'url': document.get('url'),
            'credibility': document.get('credibility', 0.5),
            'publication_date': document.get('publication_date'),
            'scraped_at': document.get('scraped_at'),
            'doc_type': document.get('doc_type', 'article'),
            'tags': document.get('tags', [])
        }
        
        # Extract GST-specific keywords
        content = document.get('content', '').lower()
        gst_keywords = []
        
        keyword_map = {
            'gst_rate': ['gst rate', 'tax rate', 'percentage'],
            'hsn_code': ['hsn code', 'hsn', 'sac code'],
            'compliance': ['compliance', 'filing', 'return'],
            'invoice': ['invoice', 'billing', 'e-invoice'],
            'input_credit': ['input tax credit', 'itc'],
            'refund': ['refund', 'reimbursement'],
            'penalty': ['penalty', 'fine', 'late fee'],
            'notification': ['notification', 'circular', 'amendment']
        }
        
        for category, keywords in keyword_map.items():
            if any(kw in content for kw in keywords):
                gst_keywords.append(category)
        
        metadata['gst_keywords'] = gst_keywords
        
        return metadata
    
    def process_document(self, document: Dict) -> Dict:
        """Process a single document"""
        processed = {
            'doc_id': document.get('doc_id'),
            'title': document.get('title'),
            'content': self.clean_text(document.get('content', '')),
            'metadata': self.extract_metadata(document)
        }
        
        return processed


class DocumentChunker:
    """Splits documents into overlapping chunks"""
    
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.encoding = tiktoken.get_encoding("cl100k_base")
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text"""
        return len(self.encoding.encode(text))
    
    def split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences"""
        # Simple sentence splitting
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    def create_chunks(self, document: Dict) -> List[Dict]:
        """Create overlapping chunks from document"""
        content = document['content']
        metadata = document['metadata']
        
        sentences = self.split_into_sentences(content)
        chunks = []
        current_chunk = []
        current_tokens = 0
        chunk_index = 0
        
        for sentence in sentences:
            sentence_tokens = self.count_tokens(sentence)
            
            # If single sentence exceeds chunk size, split it
            if sentence_tokens > self.chunk_size:
                if current_chunk:
                    chunks.append(self._create_chunk(
                        current_chunk, document, chunk_index, metadata
                    ))
                    chunk_index += 1
                    current_chunk = []
                    current_tokens = 0
                
                # Split long sentence by words
                words = sentence.split()
                temp_chunk = []
                temp_tokens = 0
                
                for word in words:
                    word_tokens = self.count_tokens(word)
                    if temp_tokens + word_tokens > self.chunk_size:
                        chunks.append(self._create_chunk(
                            [' '.join(temp_chunk)], document, chunk_index, metadata
                        ))
                        chunk_index += 1
                        temp_chunk = [word]
                        temp_tokens = word_tokens
                    else:
                        temp_chunk.append(word)
                        temp_tokens += word_tokens
                
                if temp_chunk:
                    current_chunk = [' '.join(temp_chunk)]
                    current_tokens = temp_tokens
                
                continue
            
            # Check if adding sentence exceeds chunk size
            if current_tokens + sentence_tokens > self.chunk_size:
                chunks.append(self._create_chunk(
                    current_chunk, document, chunk_index, metadata
                ))
                chunk_index += 1
                
                # Start new chunk with overlap
                overlap_sentences = []
                overlap_tokens = 0
                
                for sent in reversed(current_chunk):
                    sent_tokens = self.count_tokens(sent)
                    if overlap_tokens + sent_tokens <= self.chunk_overlap:
                        overlap_sentences.insert(0, sent)
                        overlap_tokens += sent_tokens
                    else:
                        break
                
                current_chunk = overlap_sentences + [sentence]
                current_tokens = overlap_tokens + sentence_tokens
            else:
                current_chunk.append(sentence)
                current_tokens += sentence_tokens
        
        # Add remaining chunk
        if current_chunk:
            chunks.append(self._create_chunk(
                current_chunk, document, chunk_index, metadata
            ))
        
        return chunks
    
    def _create_chunk(self, sentences: List[str], document: Dict, 
                     chunk_index: int, metadata: Dict) -> Dict:
        """Create a chunk dictionary"""
        content = ' '.join(sentences)
        chunk_id = f"{document['doc_id']}_chunk_{chunk_index}"
        
        return {
            'chunk_id': chunk_id,
            'doc_id': document['doc_id'],
            'chunk_index': chunk_index,
            'content': content,
            'token_count': self.count_tokens(content),
            'metadata': {
                **metadata,
                'chunk_index': chunk_index,
                'total_chunks': None  # Will be set after all chunks created
            }
        }


class EmbeddingGenerator:
    """Generates embeddings for text chunks"""
    
    def __init__(self, api_key: str = None, model: str = "text-embedding-3-large"):
        """
        Initialize with OpenAI API key
        For production, use environment variables or secure key management
        """
        self.api_key = api_key
        self.model = model
        self.embedding_dim = 3072 if "large" in model else 1536
    
    async def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for text
        In production, replace with actual OpenAI API call
        """
        # Placeholder - replace with actual API call
        # from openai import AsyncOpenAI
        # client = AsyncOpenAI(api_key=self.api_key)
        # response = await client.embeddings.create(input=text, model=self.model)
        # return response.data[0].embedding
        
        # For demonstration, return mock embedding
        import random
        return [random.random() for _ in range(self.embedding_dim)]
    
    async def generate_embeddings_batch(self, chunks: List[Dict]) -> List[Dict]:
        """Generate embeddings for multiple chunks"""
        embedded_chunks = []
        
        for chunk in chunks:
            try:
                embedding = await self.generate_embedding(chunk['content'])
                embedded_chunk = {
                    **chunk,
                    'embedding': embedding,
                    'embedding_model': self.model,
                    'embedded_at': datetime.now().isoformat()
                }
                embedded_chunks.append(embedded_chunk)
                logger.info(f"Generated embedding for chunk: {chunk['chunk_id']}")
            except Exception as e:
                logger.error(f"Error generating embedding for {chunk['chunk_id']}: {str(e)}")
        
        return embedded_chunks


class DataPipeline:
    """Orchestrates the entire data processing pipeline"""
    
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 200):
        self.processor = DocumentProcessor()
        self.chunker = DocumentChunker(chunk_size, chunk_overlap)
        self.embedding_generator = EmbeddingGenerator()
    
    async def process_documents(self, raw_documents: List[Dict]) -> List[Dict]:
        """Process raw documents through the entire pipeline"""
        all_chunks = []
        
        for doc in raw_documents:
            try:
                # Step 1: Process and clean document
                processed_doc = self.processor.process_document(doc)
                logger.info(f"Processed document: {processed_doc['title']}")
                
                # Step 2: Create chunks
                chunks = self.chunker.create_chunks(processed_doc)
                
                # Update total_chunks in metadata
                for chunk in chunks:
                    chunk['metadata']['total_chunks'] = len(chunks)
                
                logger.info(f"Created {len(chunks)} chunks for: {processed_doc['title']}")
                
                all_chunks.extend(chunks)
                
            except Exception as e:
                logger.error(f"Error processing document {doc.get('title', 'Unknown')}: {str(e)}")
        
        # Step 3: Generate embeddings
        embedded_chunks = await self.embedding_generator.generate_embeddings_batch(all_chunks)
        
        logger.info(f"Pipeline complete: {len(embedded_chunks)} chunks embedded")
        
        return embedded_chunks
    
    def get_pipeline_stats(self, chunks: List[Dict]) -> Dict:
        """Get statistics about processed data"""
        if not chunks:
            return {}
        
        total_tokens = sum(chunk['token_count'] for chunk in chunks)
        avg_tokens = total_tokens / len(chunks)
        
        sources = {}
        for chunk in chunks:
            source = chunk['metadata']['source']
            sources[source] = sources.get(source, 0) + 1
        
        return {
            'total_chunks': len(chunks),
            'total_tokens': total_tokens,
            'avg_tokens_per_chunk': round(avg_tokens, 2),
            'chunks_by_source': sources,
            'unique_documents': len(set(chunk['doc_id'] for chunk in chunks))
        }


# Example usage
async def main():
    """Example pipeline execution"""
    # Sample document (from scraper)
    sample_doc = {
        'doc_id': 'doc123',
        'title': 'Understanding GST Rates in India 2024',
        'content': 'The Goods and Services Tax (GST) is an indirect tax in India. ' * 50,
        'url': 'https://example.com/gst-rates',
        'source': 'KPMG Tax Insights',
        'credibility': 0.9,
        'publication_date': '2024-11-20',
        'scraped_at': datetime.now().isoformat(),
        'doc_type': 'article',
        'tags': ['GST', 'Tax']
    }
    
    pipeline = DataPipeline(chunk_size=500, chunk_overlap=100)
    
    print("Processing documents through pipeline...")
    chunks = await pipeline.process_documents([sample_doc])
    
    print(f"\nProcessed {len(chunks)} chunks")
    
    stats = pipeline.get_pipeline_stats(chunks)
    print("\nPipeline Statistics:")
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
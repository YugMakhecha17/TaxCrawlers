import asyncio
from src.rag.generator import RAGSystem
from src.database.vector_db import VectorDatabase

async def test_query():
    vector_db = VectorDatabase()
    vector_db.initialize_index()
    
    rag = RAGSystem(vector_db)
    
    queries = [
        "What is the GST rate for cloud computing services?",
        "How do I file GST returns?",
        "What are the penalties for late GST filing?",
        "Explain input tax credit"
    ]
    
    for query in queries:
        print(f"\n{'='*50}")
        print(f"Query: {query}")
        print('='*50)
        
        result = await rag.answer_query(query)
        
        print(f"\nAnswer:\n{result['answer']}")
        print(f"\nConfidence: {result['confidence']:.2%}")
        print(f"Sources: {len(result['sources'])}")

if __name__ == "__main__":
    asyncio.run(test_query())
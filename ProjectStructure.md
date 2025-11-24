┌─────────────────┐
│  Web Scrapers   │ → Collect data from sources
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Data Pipeline   │ → Clean, chunk, embed
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Vector DB      │ → Store embeddings (Pinecone)
│  (Pinecone)     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  RAG System     │ → Retrieve + Generate answers
│  ( Uses LLMs)   │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  FastAPI Server │ → REST API endpoints
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Frontend UI    │ → Control center dashboard
└─────────────────┘
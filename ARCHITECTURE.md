# Architecture

## Diagram

```mermaid
flowchart LR
    U[User in browser] --> F[React frontend]
    F -->|upload file| B[FastAPI backend]
    B --> L[Loader: extract text]
    L --> C[Chunker: split text]
    C --> E[Embedder: TF-IDF vectors]
    E --> S[Vector store: in-memory]
    F -->|question| B
    B --> R[Retriever: cosine similarity, top-k]
    R --> P[Prompt builder: chunks + question]
    P --> LLM[AgentRouter LLM: deepseek-v4-flash]
    LLM --> A[Answer + sources + trace]
    A --> F
```

## Each stage, in plain English

1. **Upload.** The user drops a file in the browser. The frontend sends it to `POST /api/documents/upload`.
2. **Extract text.** The loader reads the file. For a PDF it reads each page. For a DOCX it reads each paragraph. For TXT or MD it reads the text as it is. Output: plain text plus a page count.
3. **Chunk.** The chunker cuts the text into pieces of about 1000 characters, with 200 characters of overlap. It splits on paragraphs first, then sentences, then words, so cuts fall on natural breaks. Each chunk keeps its doc name, chunk number, and character range.
4. **Embed.** The embedder turns each chunk into a TF-IDF vector. TF-IDF counts which words appear in the chunk and how rare those words are across all chunks. This is the learning version. In production, only this function changes: it is swapped for a real embedding model, and no other code changes.
5. **Store.** The vector store keeps all chunks and their vectors in memory. On every upload or delete, the TF-IDF index is re-fit on all chunks. Document metadata is also saved to `backend/data/documents.json`, so the list survives a restart, and uploaded files stay in `backend/data/uploads`.
6. **Ask question.** The user types a question in the chat panel. The frontend sends it to `POST /api/chat` with `top_k`.
7. **Retrieve top-k.** The question is turned into a vector the same way as the chunks. Cosine similarity scores every chunk. The top-k chunks with the highest scores are returned, with their scores.
8. **Generate answer.** The prompt builder pastes the top chunks into the prompt, numbered [1], [2], [3], with the question. The LLM is told to answer only from that context and to cite chunk numbers. The response returns the answer, the sources, the exact prompt, and per-stage timings. The frontend shows all of it.

## Data flow

- LLM calls go through the backend only. The API key lives in `backend/.env` and never reaches the browser.
- The frontend talks to the backend over `/api`. In dev, Vite proxies `/api` to `localhost:8000`. In production, `VITE_API_URL` points at the Render backend.
- There is no database. The store is in memory, which is fine for learning and for a small number of documents. A real product would use a vector database such as pgvector or Pinecone.

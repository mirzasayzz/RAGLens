# Architecture

## Diagram

```mermaid
flowchart LR
    U[User in browser] --> F[React frontend]
    F -->|upload file| B[FastAPI backend]
    B --> L[Loader: extract text]
    L --> C[Chunker: split text]
    C --> E[Embedder: fastembed bge-small-en-v1.5, 384-dim]
    E --> S[Vector store: FAISS IndexFlatIP, saved to disk]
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
4. **Embed.** The embedder turns each chunk into a real 384-dim vector with fastembed and BAAI/bge-small-en-v1.5, a small ONNX model that runs locally (no torch, no API key). The model files live in `backend/models/` (downloaded by `backend/download_model.py`, never committed). If the model cannot load, the embedder falls back to TF-IDF and logs which one is active. Both implement the same `fit`/`embed` interface, so the store does not care which one runs.
5. **Store.** The vector store keeps all chunks and their vectors in a FAISS IndexFlatIP index (exact nearest neighbours on L2-normalised vectors, so inner product is cosine similarity). On every upload or delete, the index is rebuilt on all chunks and saved to `backend/data/faiss/` (index plus chunk metadata), so a restart reloads it without re-embedding. Document metadata is also saved to `backend/data/documents.json`, and uploaded files stay in `backend/data/uploads`. On Render free, restarts wipe those files, so startup auto-indexes the bundled sample document (`backend/sample-docs/rag-intro.txt`) whenever the store is empty, and `POST /api/documents/sample` reloads it on demand.
6. **Ask question.** The user types a question in the chat panel. The frontend sends it to `POST /api/chat` with `top_k`.
7. **Retrieve top-k.** The question is turned into a vector the same way as the chunks. Cosine similarity scores every chunk. The top-k chunks with the highest scores are returned, with their scores.
8. **Generate answer.** The prompt builder pastes the top chunks into the prompt, numbered [1], [2], [3], with the question. The LLM is told to answer only from that context and to cite chunk numbers. The response returns the answer, the sources, the exact prompt, and per-stage timings. The frontend shows all of it.

## Data flow

- LLM calls go through the backend only. The API key lives in `backend/.env` and never reaches the browser.
- The frontend talks to the backend over `/api`. In dev, Vite proxies `/api` to `localhost:8000`. In production, `VITE_API_URL` points at the Render backend.
- There is no database. The store is FAISS on disk plus a JSON metadata file, which is fine for learning and for a small number of documents. A real product would use a vector database such as pgvector or Pinecone.

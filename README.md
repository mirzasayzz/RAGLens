# RAGLens - Learn RAG by Using It

Upload your documents. Ask questions. Get answers that come from your files, with the exact chunks shown so you can check them. Every step of the process is visible on screen, so you learn how RAG works while you use it.

## How RAG works in 6 steps

1. **Upload.** You upload a PDF, TXT, MD, or DOCX file.
2. **Extract text.** The app pulls the plain text out of the file. For a PDF it tries PyMuPDF first, then PyPDF2, keeping whichever finds more text. If both find almost nothing (under 50 non-space chars) the pages are scanned images, so each page is rendered to JPEG and read by the OCR.space free API instead. The job event says which extractor ran, for example "PyMuPDF, 3285 chars" or "OCR, 2140 chars". A document that extracted almost no text can be fixed without re-uploading: `POST /api/documents/{doc_id}/reindex` re-reads the stored file and runs it through the same stages again.
3. **Chunk.** The text is cut into small pieces, about 1000 characters each, with a 200 character overlap so no sentence is lost at a cut.
4. **Embed.** Each chunk is turned into a real 384-dim vector by fastembed with BAAI/bge-small-en-v1.5, a small ONNX model that runs locally with no API key. It understands meaning, not just shared words, so a generic question like "whats in this doc" scores above zero. If the model cannot load, the app falls back to TF-IDF and says so in `/api/health`.
5. **Retrieve.** Your question is turned into a vector the same way. FAISS (IndexFlatIP, exact nearest neighbours) scores every chunk by cosine similarity and picks the top 3 closest chunks. The index is saved to disk under `backend/data/faiss/`, so a restart reloads it without re-embedding.
6. **Generate.** The top chunks are pasted into the prompt, and the LLM answers using only that text. If the answer is not in your documents, it says so.

That is all RAG is: search first, then let the LLM answer from what search found.

## Learn section (Hinglish, short)

RAG ka matlab hai: pehle apne documents me search karo, phir LLM ko wahi text dekar jawab likhne ko bolo. Isse LLM guess nahi karta, woh tumhare files se padhkar jawab deta hai. Chunking, embedding aur retrieval, bas yahi teen cheezein samajh lo to RAG samajh aa gaya.

## Run locally

Backend (port 8000):

```bash
cd backend
pip install -r requirements.txt
python download_model.py
uvicorn app.main:app --reload --port 8000
```

`download_model.py` fetches the embedding model (66 MB) into `backend/models/`, which is gitignored. If you skip it, the backend downloads the model from Hugging Face on first start instead.

Frontend (port 5173):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 in your browser. The sample document loads itself on first start, so you can ask a question right away. `POST /api/documents/sample` reloads it any time.

## Environment variables

Backend reads `backend/.env`. Copy `backend/.env.example` to `backend/.env` and fill in your key.

- `AGENTROUTER_API_KEY` - your AgentRouter key. Keep it in `.env` only. Never put it in frontend code.
- `AGENTROUTER_BASE_URL` - `https://agentrouter-5c61ba90b667.herokuapp.com/v1`
- `MODEL` - `deepseek/deepseek-v4-flash` (default). You can also use `deepseek/deepseek-v4-pro`.
- `OCR_SPACE_API_KEY` - optional. The OCR fallback uses the public OCR.space demo key by default; set your own free key from ocr.space if the demo key is ever rate limited.

## Deploy

- Backend: Render, free plan. The repo root has a `render.yaml` Blueprint for it: root `backend`, build `pip install -r requirements.txt` plus the model download, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Python 3.12. In the Render dashboard, create a new Blueprint from this repo and set `AGENTROUTER_API_KEY` as a secret env var (the other two env vars are already in `render.yaml`). The free server wipes uploads on restart, so the bundled sample document auto-loads at startup and the app is never empty.
- Frontend: Vercel. Set `VITE_API_URL` to your Render URL, for example `https://your-app.onrender.com`. If it is not set, the frontend uses `/api` with the Vite dev proxy on localhost.

## Test

```bash
cd backend
python test_rag.py
```

This tests the chunker (no text lost, overlap correct), the store (real embeddings retrieve the right chunk with a score above 0.5, a generic question scores above 0, and the FAISS index reloads from disk), and the loader (PyMuPDF reads the resume with at least 3285 chars, and an image-only PDF comes back through the OCR fallback with real text).

## Live feed and jobs

Uploads and questions run as background jobs, so the UI can show each real stage as it happens. The frontend polls the job every 400 ms.

- `POST /api/documents/upload` returns `{"job_id": "..."}` at once. With `?sync=true` it runs inline and returns the document directly.
- `POST /api/documents/{doc_id}/reindex` re-extracts the stored file for an existing document and returns `{"job_id": "..."}`. Use it when a document extracted almost no text, for example a scanned PDF uploaded before the OCR fallback existed.
- `POST /api/chat` returns `{"job_id": "..."}` at once. With `?sync=true` it answers inline and returns the result directly.
- `GET /api/jobs/{job_id}` returns the job: status, current stage, timestamped events with real numbers, the streaming partial answer, the ranked chunks with real scores, and the final answer with sources when done.

```bash
curl -F "file=@sample-docs/rag-intro.txt" "http://localhost:8000/api/documents/upload?chunk_size=1000&overlap=200"
curl -X POST http://localhost:8000/api/chat -H "Content-Type: application/json" -d '{"question":"Why do we split text into chunks?","top_k":3}'
curl "http://localhost:8000/api/jobs/<job_id>"
```

The single flow timeline on the page reads from these job events. No step shows running or done unless the backend reported it, and every number on screen comes from the job.

## Try it

The sample document is already loaded. Ask: "Why do we split text into chunks?" Then upload `sample-docs/tech-mahindra-interview-notes.txt` and ask: "What is the joining date?" Watch the one flow light up stage by stage, and the answer type in live with citation chips and real scores.

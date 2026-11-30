# RAGLens - Learn RAG by Using It

Upload your documents. Ask questions. Get answers that come from your files, with the exact chunks shown so you can check them. Every step of the process is visible on screen, so you learn how RAG works while you use it.

## How RAG works in 6 steps

1. **Upload.** You upload a PDF, TXT, MD, or DOCX file.
2. **Extract text.** The app pulls the plain text out of the file.
3. **Chunk.** The text is cut into small pieces, about 1000 characters each, with a 200 character overlap so no sentence is lost at a cut.
4. **Embed.** Each chunk is turned into a vector, a list of numbers that captures which words it contains. This project uses TF-IDF, a simple counting method, so you can learn the idea for free. In a real product this one step is swapped for a real embedding model.
5. **Retrieve.** Your question is turned into a vector the same way. The app scores every chunk by cosine similarity and picks the top 3 closest chunks.
6. **Generate.** The top chunks are pasted into the prompt, and the LLM answers using only that text. If the answer is not in your documents, it says so.

That is all RAG is: search first, then let the LLM answer from what search found.

## Learn section (Hinglish, short)

RAG ka matlab hai: pehle apne documents me search karo, phir LLM ko wahi text dekar jawab likhne ko bolo. Isse LLM guess nahi karta, woh tumhare files se padhkar jawab deta hai. Chunking, embedding aur retrieval, bas yahi teen cheezein samajh lo to RAG samajh aa gaya.

## Run locally

Backend (port 8000):

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (port 5173):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 in your browser.

## Environment variables

Backend reads `backend/.env`. Copy `backend/.env.example` to `backend/.env` and fill in your key.

- `AGENTROUTER_API_KEY` - your AgentRouter key. Keep it in `.env` only. Never put it in frontend code.
- `AGENTROUTER_BASE_URL` - `https://agentrouter-5c61ba90b667.herokuapp.com/v1`
- `MODEL` - `deepseek/deepseek-v4-flash` (default). You can also use `deepseek/deepseek-v4-pro`.

## Deploy

- Backend: Render, free plan. The repo root has a `render.yaml` Blueprint for it: root `backend`, build `pip install -r requirements.txt`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Python 3.12. In the Render dashboard, create a new Blueprint from this repo and set `AGENTROUTER_API_KEY` as a secret env var (the other two env vars are already in `render.yaml`).
- Frontend: Vercel. Set `VITE_API_URL` to your Render URL, for example `https://your-app.onrender.com`. If it is not set, the frontend uses `/api` with the Vite dev proxy on localhost.

## Test

```bash
cd backend
python test_rag.py
```

This tests the chunker (no text lost, overlap correct) and the store (retrieval finds the right chunk).

## Live feed and jobs

Uploads and questions run as background jobs, so the UI can show each real stage as it happens. The frontend polls the job every 400 ms.

- `POST /api/documents/upload` returns `{"job_id": "..."}` at once. With `?sync=true` it runs inline and returns the document directly.
- `POST /api/chat` returns `{"job_id": "..."}` at once. With `?sync=true` it answers inline and returns the result directly.
- `GET /api/jobs/{job_id}` returns the job: status, current stage, timestamped events with real numbers, the streaming partial answer, the ranked chunks with real scores, and the final answer with sources when done.

```bash
curl -F "file=@sample-docs/rag-intro.txt" "http://localhost:8000/api/documents/upload?chunk_size=1000&overlap=200"
curl -X POST http://localhost:8000/api/chat -H "Content-Type: application/json" -d '{"question":"Why do we split text into chunks?","top_k":3}'
curl "http://localhost:8000/api/jobs/<job_id>"
```

The pipeline diagram, the flow lane, and the live feed all read from these job events. No stage shows running or done unless the backend reported it, and every number on screen comes from the job.

## Try it

Upload `sample-docs/rag-intro.txt`, then ask: "Why do we split text into chunks?" Then upload `sample-docs/tech-mahindra-interview-notes.txt` and ask: "What is the joining date?" Watch the pipeline light up stage by stage, the chunks and vectors appear in the flow view, and the answer type in live.

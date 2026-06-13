# Local RAG App

A fully **local** Retrieval-Augmented Generation app — no cloud, no API keys, everything runs on your machine.

- **LM Studio** serves any local LLM you choose
- **ChromaDB** persists your vector index on disk
- **Sentence Transformers** (`all-MiniLM-L6-v2`) handles embeddings locally
- Supports **PDF, DOCX, DOC, TXT, MD, CSV** uploads
- Dark chat UI — runs in the browser at `http://localhost:8000`

![Local RAG App UI](docs/demo.png)

---

## Prerequisites

| Requirement | Version | Notes |
|-------------|---------|-------|
| Python | 3.9+ | [python.org](https://www.python.org/downloads/) |
| LM Studio | Latest | [lmstudio.ai](https://lmstudio.ai) — free desktop app |

---

## Step 1 — Set up LM Studio

1. Download and open **LM Studio**
2. Go to the **Discover** tab and download a model — recommended starting points:
   - `llama3.2` (3B or 8B) — general purpose, fast
   - `phi-4` — great for reasoning and documents
   - `gemma3` — strong multilingual support
3. Go to the **Local Server** tab (left sidebar icon looks like `<->`)
4. Select your downloaded model from the dropdown
5. Click **Start Server** — you should see `Server running on port 1234`

> The green indicator in LM Studio's server tab confirms it's ready.

---

## Step 2 — Clone and run the app

First, make sure **Git** is installed: [git-scm.com](https://git-scm.com/downloads)

### Mac / Linux

Open Terminal and run:

```bash
git clone https://github.com/mitianraushan-oss/local-rag-app.git
cd local-rag-app
chmod +x start.sh
./start.sh
```

`start.sh` creates a virtual environment, installs dependencies, and starts the server automatically.

### Windows

`start.sh` is a bash script and won't run on Windows. Use these steps in **Command Prompt** or **PowerShell** instead:

```cmd
git clone https://github.com/mitianraushan-oss/local-rag-app.git
cd local-rag-app
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

> If `python` is not recognized, try `python3`. If neither works, reinstall Python from [python.org](https://www.python.org/downloads/) and check **"Add Python to PATH"** during installation.

Open **http://localhost:8000** in your browser.

---

## Step 3 — Use it

1. The sidebar shows **LM Studio Status** — it should show "Connected" with your model name
2. Click **Upload Documents** (or drag and drop) — supports PDF, DOCX, TXT, MD, CSV
3. Wait for indexing to complete (toast notification confirms)
4. Type a question in the chat box and press **Enter**
5. The app retrieves relevant chunks from your documents and sends them to your local LLM

---

## Stopping and restarting the server

Press `Ctrl+C` in the terminal to stop. To restart:

- **Mac/Linux:** `./start.sh` (or `source venv/bin/activate && uvicorn main:app --host 0.0.0.0 --port 8000 --reload`)
- **Windows:** `venv\Scripts\activate` then `uvicorn main:app --host 0.0.0.0 --port 8000 --reload`

Your uploaded documents and vector index are saved in `chroma_db/` — they persist across restarts.

---

## Project structure

```
local-rag-app/
├── main.py           # FastAPI backend
├── requirements.txt  # Python dependencies
├── start.sh          # One-command launch script
├── static/
│   └── index.html    # Chat UI (served by FastAPI)
├── uploads/          # Your uploaded files (auto-created, gitignored)
└── chroma_db/        # Vector index (auto-created, persists between restarts)
```

---

## Configuration

Edit the top of `main.py` to tune behaviour:

```python
LM_STUDIO_BASE_URL = "http://localhost:1234/v1"  # LM Studio port
CHUNK_SIZE = 1000      # Characters per chunk (larger = more context, slower)
CHUNK_OVERLAP = 200    # Overlap between chunks
TOP_K = 5              # Chunks retrieved per query
```

---

## API endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/status` | LM Studio connection status + stats |
| POST | `/api/upload` | Upload and index a document |
| POST | `/api/chat` | Ask a question (RAG query) |
| GET | `/api/documents` | List indexed documents |
| DELETE | `/api/documents/{name}` | Remove a document |

---

## Troubleshooting

**Status shows "Not connected" / LM Studio offline**
- Make sure LM Studio is open and a model is loaded
- Click **Start Server** in the Local Server tab — the port must be 1234
- Hit the `↺ refresh` button in the sidebar

**`uvicorn` or `pip` not found**
- Run `source venv/bin/activate` (or `venv\Scripts\activate` on Windows) before running commands manually

**File upload fails with "Unsupported file type"**
- Only PDF, DOCX, DOC, TXT, MD, CSV are supported
- Check the file extension — `.doc` (old Word format) is supported

**Answers are wrong or hallucinated**
- Upload more relevant documents first
- Increase `TOP_K` in `main.py` to retrieve more context chunks
- Try a larger or more capable model in LM Studio

**Port 8000 already in use**
```bash
uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```
Then open `http://localhost:8001`.

**ChromaDB error on startup**
- Delete the `chroma_db/` folder and restart — it will rebuild when you re-upload documents

**Windows — `python` not recognized**
- Reinstall Python from [python.org](https://www.python.org/downloads/) and tick **"Add Python to PATH"** during setup
- Open a new terminal after installing and try again

**Windows — `venv\Scripts\activate` blocked by execution policy**
- Run this once in PowerShell as Administrator, then retry:
  ```powershell
  Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
  ```

**Windows — encoding errors when reading documents**
- This is a known issue with some `.doc` files on Windows; convert them to `.docx` or `.pdf` first

---

## Tips

- Your indexed documents **survive restarts** — ChromaDB is persisted on disk
- Delete a document from the sidebar to remove it from the index
- Larger models give better answers but are slower — start with 3B or 7B models
- `phi-4` and `llama3.2` work well for technical and document-heavy queries

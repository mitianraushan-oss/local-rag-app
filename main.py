"""
Local RAG Application Backend
- Uses LM Studio as LLM (OpenAI-compatible API)
- ChromaDB for vector storage
- Sentence Transformers for embeddings
- Supports PDF, DOCX, TXT files
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openai import OpenAI
import pypdf
import docx
import os
import uuid
import json
import aiofiles
import shutil
from pathlib import Path
from typing import Optional

# ─── Config ───────────────────────────────────────────────────────────────────
LM_STUDIO_BASE_URL = "http://localhost:1234/v1"  # LM Studio default
UPLOAD_DIR = Path("uploads")
CHROMA_DIR = Path("chroma_db")
COLLECTION_NAME = "rag_documents"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
TOP_K = 5

UPLOAD_DIR.mkdir(exist_ok=True)
CHROMA_DIR.mkdir(exist_ok=True)

# ─── Init ──────────────────────────────────────────────────────────────────────
app = FastAPI(title="Local RAG App")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Embedding model (runs locally, no API needed)
print("⏳ Loading embedding model...")
embedder = SentenceTransformer("all-MiniLM-L6-v2")
print("✅ Embedding model loaded")

# ChromaDB
chroma_client = chromadb.PersistentClient(
    path=str(CHROMA_DIR),
    settings=Settings(anonymized_telemetry=False)
)
collection = chroma_client.get_or_create_collection(
    name=COLLECTION_NAME,
    metadata={"hnsw:space": "cosine"}
)

# LM Studio client (OpenAI-compatible)
lm_client = OpenAI(base_url=LM_STUDIO_BASE_URL, api_key="lm-studio")

# Text splitter
splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ".", " ", ""]
)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def extract_text(file_path: Path, filename: str) -> str:
    ext = filename.lower().split(".")[-1]
    if ext == "pdf":
        reader = pypdf.PdfReader(str(file_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    elif ext in ("docx", "doc"):          # ← add "doc" here
        doc = docx.Document(str(file_path))
        return "\n".join(p.text for p in doc.paragraphs)
    elif ext in ("txt", "md", "csv"):
        return file_path.read_text(encoding="utf-8", errors="ignore")
    else:
        raise ValueError(f"Unsupported file type: {ext}")


def get_available_models():
    try:
        models = lm_client.models.list()
        return [m.id for m in models.data]
    except Exception:
        return []


# ─── Models ───────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    query: str
    model: Optional[str] = None
    top_k: Optional[int] = TOP_K
    system_prompt: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    sources: list
    model_used: str


class StatusResponse(BaseModel):
    lm_studio_connected: bool
    models: list
    document_count: int
    chunk_count: int


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.get("/api/status", response_model=StatusResponse)
def get_status():
    models = get_available_models()
    docs = collection.get()
    unique_docs = len(set(m.get("source", "") for m in (docs["metadatas"] or [])))
    return StatusResponse(
        lm_studio_connected=len(models) > 0,
        models=models,
        document_count=unique_docs,
        chunk_count=len(docs["ids"]),
    )


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    allowed = {"pdf", "txt", "docx", "doc", "md", "csv"}
    ext = file.filename.lower().split(".")[-1]
    if ext not in allowed:
        raise HTTPException(400, f"Unsupported file: .{ext}. Use: {allowed}")

    # Save file
    save_path = UPLOAD_DIR / file.filename
    async with aiofiles.open(save_path, "wb") as f:
        content = await file.read()
        await f.write(content)

    # Extract text
    try:
        text = extract_text(save_path, file.filename)
    except Exception as e:
        raise HTTPException(500, f"Text extraction failed: {e}")

    if not text.strip():
        raise HTTPException(400, "No text found in file.")

    # Chunk
    chunks = splitter.split_text(text)

    # Embed & store in ChromaDB
    embeddings = embedder.encode(chunks, show_progress_bar=False).tolist()
    ids = [str(uuid.uuid4()) for _ in chunks]
    metadatas = [{"source": file.filename, "chunk_index": i} for i, _ in enumerate(chunks)]

    collection.add(documents=chunks, embeddings=embeddings, ids=ids, metadatas=metadatas)

    return {
        "filename": file.filename,
        "chunks": len(chunks),
        "characters": len(text),
        "message": f"✅ Indexed {len(chunks)} chunks from '{file.filename}'"
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    # Embed the query
    query_embedding = embedder.encode([req.query]).tolist()[0]

    # Retrieve from ChromaDB
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(req.top_k, collection.count() or 1),
        include=["documents", "metadatas", "distances"]
    )

    docs = results["documents"][0] if results["documents"] else []
    metas = results["metadatas"][0] if results["metadatas"] else []
    distances = results["distances"][0] if results["distances"] else []

    if not docs:
        return ChatResponse(
            answer="No documents found in the knowledge base. Please upload files first.",
            sources=[],
            model_used="none"
        )

    # Build context
    context_parts = []
    sources = []
    for doc, meta, dist in zip(docs, metas, distances):
        context_parts.append(f"[Source: {meta.get('source', 'unknown')}]\n{doc}")
        sources.append({
            "file": meta.get("source", "unknown"),
            "chunk": meta.get("chunk_index", 0),
            "relevance": round(1 - dist, 3)
        })

    context = "\n\n---\n\n".join(context_parts)

    system = req.system_prompt or (
        "You are a helpful assistant. Answer questions using ONLY the provided context. "
        "If the answer is not in the context, say so clearly. "
        "Be concise and accurate. Cite the source file when relevant."
    )

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {req.query}"}
    ]

    # Get available model
    models = get_available_models()
    if not models:
        raise HTTPException(503, "LM Studio is not running or no models loaded. Start LM Studio and load a model.")

    model_id = req.model if req.model in models else models[0]

    response = lm_client.chat.completions.create(
        model=model_id,
        messages=messages,
        temperature=0.2,
        max_tokens=1024,
    )

    answer = response.choices[0].message.content

    return ChatResponse(answer=answer, sources=sources, model_used=model_id)


@app.get("/api/documents")
def list_documents():
    results = collection.get(include=["metadatas"])
    metadatas = results.get("metadatas") or []
    files: dict = {}
    for m in metadatas:
        src = m.get("source", "unknown")
        files[src] = files.get(src, 0) + 1
    return [{"filename": k, "chunks": v} for k, v in sorted(files.items())]


@app.delete("/api/documents/{filename}")
def delete_document(filename: str):
    results = collection.get(include=["metadatas"])
    ids_to_delete = [
        id_ for id_, meta in zip(results["ids"], results["metadatas"] or [])
        if meta.get("source") == filename
    ]
    if not ids_to_delete:
        raise HTTPException(404, f"Document '{filename}' not found.")
    collection.delete(ids=ids_to_delete)
    file_path = UPLOAD_DIR / filename
    if file_path.exists():
        file_path.unlink()
    return {"message": f"Deleted '{filename}' ({len(ids_to_delete)} chunks)"}


@app.get("/")
def serve_index():
    return FileResponse("static/index.html")


app.mount("/", StaticFiles(directory="static", html=True), name="static")

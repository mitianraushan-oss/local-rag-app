#!/bin/bash
# ── Local RAG App — Startup Script ─────────────────────────────────────────

set -e

echo ""
echo "  🧠 Local RAG App — Setup & Launch"
echo "  ─────────────────────────────────"
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
  echo "❌ Python 3 not found. Install from https://python.org"
  exit 1
fi

# Check if venv exists
if [ ! -d "venv" ]; then
  echo "📦 Creating virtual environment..."
  python3 -m venv venv
fi

echo "🔧 Activating venv and installing dependencies..."
source venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt

echo ""
echo "✅ Dependencies installed!"
echo ""
echo "⚠️  BEFORE starting — make sure:"
echo "   1. LM Studio is open"
echo "   2. A model is loaded in LM Studio"
echo "   3. LM Studio local server is started (port 1234)"
echo ""
echo "🚀 Starting RAG server at http://localhost:8000 ..."
echo "   Open http://localhost:8000 in your browser"
echo ""

uvicorn main:app --host 0.0.0.0 --port 8000 --reload

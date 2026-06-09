#!/bin/bash

# AI Interview Assistant - Local Bootstrap and Runner Script
# Designed for macOS environments

# 1. Add uv to PATH (in case it was just installed in home directory)
export PATH="$HOME/.local/bin:$PATH"

echo "============================================="
echo "   Starting AI Interview Assistant Setup     "
echo "============================================="

# Verify uv is installed
if ! command -v uv &> /dev/null; then
    echo "ERROR: uv is not installed or not in PATH."
    echo "Please run the installation step from implementation plan first."
    exit 1
fi

# 2. Setup isolated Python Virtual Environment
if [ ! -d ".venv" ]; then
    echo "--> Creating local virtual environment using uv..."
    uv venv
fi

# Activate virtual environment
source .venv/bin/activate

# 3. Install dependencies
echo "--> Installing dependencies from backend/requirements.txt..."
uv pip install -r backend/requirements.txt

if [ $? -ne 0 ]; then
    echo "ERROR: Failed to install Python dependencies."
    exit 1
fi

echo "--> Backend setup complete!"

# 4. Start FastAPI server in background
echo "--> Starting FastAPI server on http://127.0.0.1:8000..."
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

# Register cleanup handler to kill FastAPI when script exits
cleanup() {
    echo ""
    echo "--> Stopping backend server (PID: $BACKEND_PID)..."
    kill $BACKEND_PID
    exit
}
trap cleanup SIGINT SIGTERM EXIT

# Give the backend server a moment to start up
sleep 2

# 5. Open Frontend in Web Browser
echo "--> Launching frontend in web browser..."
open http://127.0.0.1:8000/

echo "============================================="
echo "   AI Interview Assistant is now running!    "
echo "   Keep this terminal open to run backend.   "
echo "   Press Ctrl+C to stop the servers.        "
echo "============================================="

# Keep script running to maintain backend process
wait

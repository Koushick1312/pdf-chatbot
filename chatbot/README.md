# Local PDF AI RAG Chatbot

An advanced, production-quality RAG (Retrieval-Augmented Generation) chatbot. It enables users to upload PDF documents, automatically parses and indexes their content using a local FAISS vector store, and provides answers to user questions using high-fidelity local LLMs (`Qwen` or `Llama`) running completely locally.

The application has been refactored to prioritize clean architecture, logging, robust exception handling, and a modern glassmorphic dark-theme user interface inspired by ChatGPT.

---

## Folder Structure

```text
chatbot/
├── app.py                  # Flask web server and endpoints
├── chatbot.py              # Core LLM model loading and streaming generation engine
├── config.py               # Global parameters and path configurations
├── database.py             # SQLite wrapper for chat histories and uploads metadata
├── index.py                # Command-line tool to initialize/rebuild vector database
├── logger.py               # Rotating logging system writing to app.log and stdout
├── requirements.txt        # Backend dependencies
├── Atezhare_Project_Report.docx.pdf  # Default PDF file
├── chat.db                 # SQLite database (auto-generated)
├── app.log                 # Rotation log outputs (auto-generated)
├── uploads/                # Directory for uploaded documents (auto-generated)
├── faiss_index/            # Local FAISS vector index (auto-generated)
├── templates/
│   └── index.html          # Main HTML structure and frontend layout
└── static/
    ├── css/
    │   └── style.css       # Premium glassmorphic styles
    └── js/
        └── script.js       # Vanilla JS chat loop and upload progress indicators
```

---

## Core Features

- **Local LLM Engine**: Loads models (`Qwen/Qwen2.5-1.5B-Instruct` with fallback `meta-llama/Llama-3.2-1B-Instruct`) locally. Uses direct `model.generate()` operations rather than HuggingFace pipeline wrappers for better memory management.
- **Background Loading**: Starts LLM initialization asynchronously on server boot, keeping startup times minimal (< 1 second) and providing real-time loading feedback on the UI.
- **Word-by-word Token Streaming**: Streams responses in real-time to the UI using Python generator iterators and SSE (Server-Sent Events).
- **SQLite History**: Saves conversations in `chat.db` grouped by `session_id`, using the first query in each chat as its session title in the sidebar.
- **Interactive UI**:
  - Dark glassmorphic styling, responsive flex layout, and modern fonts (Outfit & Space Grotesk).
  - Drag-and-drop PDF file uploads with real-time XHR upload progress indicators.
  - Automatic markdown formatting and syntax highlighting via CDN scripts (`marked.js` and `prism.js`).
  - Copy buttons for code blocks, query response timers, and semantic document citations.

---

## Installation Guide

### 1. Prerequisites
- **Python**: Version 3.8 to 3.11 is recommended.
- **Hardware**: Compatible with CPU-only machines. If an NVIDIA GPU is present, PyTorch will automatically use CUDA acceleration.

### 2. Setup Virtual Environment
Run the following commands inside the project directory:

```bash
# Create a virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate
```

### 3. Install Dependencies
Install all package requirements listed in `requirements.txt`:

```bash
pip install -r requirements.txt
```

### 4. Build Vector Database (Initial Run)
Build the initial FAISS index from the default project report:

```bash
python index.py
```
This initializes the SQLite database and indexes `Atezhare_Project_Report.docx.pdf` into `faiss_index/`.

---

## Running the Application

To start the Flask development server:

```bash
python app.py
```

Once running, navigate your web browser to:
`http://127.0.0.1:5000`

---

## Troubleshooting Guide

### 1. High Startup Latency / Hangs
* **Problem**: The website loads, but sending a message stays on "Initializing LLM..." or times out.
* **Reason**: Downloading a 1.5B parameters model (~3GB) for the first time can take several minutes depending on network bandwidth.
* **Solution**: Check `app.log` or the console output to view the download progress. Once cached, subsequent model boots will take less than 10 seconds.

### 2. CPU Execution Performance
* **Problem**: Generating text is slow on CPU.
* **Solution**: The chatbot uses `torch.inference_mode()` and `torch.float32` (on CPU) to minimize overhead. For enhanced speed, ensure you are running on a machine with at least 8GB of RAM, and close background applications. If you have an NVIDIA GPU, make sure `CUDA` is enabled in PyTorch (`torch.cuda.is_available() == True`).

### 3. Empty Answers or "I couldn't find that information..."
* **Problem**: The chatbot returns fallback answers even for terms present in the document.
* **Reason**: The document content might not match the query term exactly, or FAISS is empty.
* **Solution**: Make sure you have uploaded the correct PDF and that the FAISS database has registered it. You can inspect `/status` on your browser to verify the number of indexed documents and model state.

import os
import json
import uuid
from flask import Flask, render_template, request, jsonify, Response
from config import Config
from logger import logger
from database import Database
from chatbot import init_model_async, generate_response_stream

app = Flask(__name__)
app.config.from_object(Config)

# Initialize Database and lazy model loading
db = Database()
init_model_async()

@app.route("/")
def home():
    """Renders the main chatbot interface."""
    return render_template("index.html")

@app.route("/chat", methods=["POST"])
def chat():
    """Handles chatbot query requests.
    Supports SSE token streaming if requested (default), or standard JSON responses.
    """
    try:
        data = request.get_json() or {}
        message = data.get("message", "").strip()
        session_id = data.get("session_id", "").strip()
        stream = data.get("stream", True)
        
        if not message:
            return jsonify({"error": "Message parameter is required."}), 400
            
        # Create a new session ID if not provided
        if not session_id:
            session_id = str(uuid.uuid4())
            logger.info("Created new session ID: %s", session_id)
            
        # Get message log history for the session
        history = db.get_chats_by_session(session_id)
        
        if stream:
            def event_stream():
                accumulated_text = []
                sources = []
                elapsed_time = 0.0
                
                # Emit the session ID first
                yield f"data: {json.dumps({'type': 'session_id', 'content': session_id})}\n\n"
                
                # Stream response tokens
                for chunk in generate_response_stream(message, history):
                    yield f"data: {json.dumps(chunk)}\n\n"
                    
                    if chunk.get("type") == "token":
                        accumulated_text.append(chunk.get("content", ""))
                    elif chunk.get("type") == "meta":
                        sources = chunk.get("sources", [])
                        elapsed_time = chunk.get("elapsed_time", 0.0)
                
                # Save the full answer to SQLite
                full_answer = "".join(accumulated_text)
                if full_answer.strip():
                    db.add_chat(session_id, message, full_answer)
                    logger.info("Saved chat exchange to DB for session: %s", session_id)
                    
            return Response(event_stream(), mimetype="text/event-stream")
            
        else:
            # Sync response fallback
            from chatbot import ask_pdf
            answer = ask_pdf(message)
            db.add_chat(session_id, message, answer)
            return jsonify({
                "session_id": session_id,
                "answer": answer
            })
            
    except Exception as e:
        logger.error("Exception in /chat route: %s", e, exc_info=True)
        return jsonify({"error": f"An error occurred: {e}"}), 500

@app.route("/upload", methods=["POST"])
def upload():
    """Handles PDF file uploads and updates the FAISS vector index."""
    if "file" not in request.files:
        return jsonify({"error": "No file part in the request."}), 400
        
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected."}), 400
        
    if not file.filename.lower().endswith(".pdf"):
        return jsonify({"error": "Only PDF files are supported."}), 400
        
    try:
        from werkzeug.utils import secure_filename
        filename = secure_filename(file.filename)
        
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        file_path = os.path.join(Config.UPLOAD_FOLDER, filename)
        file.save(file_path)
        logger.info("Saved uploaded file to %s", file_path)
        
        # Add entry to database
        db.add_document(filename)
        
        # Rebuild vector store with new file
        from chatbot import add_pdf_to_index
        success = add_pdf_to_index(file_path)
        
        if success:
            return jsonify({
                "message": f"Document '{filename}' successfully uploaded and indexed.",
                "filename": filename
            })
        else:
            return jsonify({
                "error": f"File '{filename}' was uploaded but failed to parse and index into the FAISS database."
            }), 500
            
    except Exception as e:
        logger.error("Failed to process upload: %s", e, exc_info=True)
        return jsonify({"error": f"Server upload failed: {e}"}), 500

@app.route("/history", methods=["GET"])
def history_list():
    """Retrieves unique sessions list for display in the sidebar."""
    try:
        sessions = db.get_sessions()
        return jsonify({"sessions": sessions})
    except Exception as e:
        logger.error("Failed to load session logs: %s", e, exc_info=True)
        return jsonify({"error": str(e)}), 500

@app.route("/history/<session_id>", methods=["GET", "DELETE"])
def session_chats(session_id):
    """GET: Loads message exchanges for a session.
    DELETE: Clears chat records for a session.
    """
    try:
        if request.method == "DELETE":
            success = db.delete_session(session_id)
            if success:
                return jsonify({"message": f"Session '{session_id}' deleted successfully."})
            return jsonify({"error": "Failed to delete session."}), 500
            
        # GET request
        chats = db.get_chats_by_session(session_id)
        return jsonify({"chats": chats})
    except Exception as e:
        logger.error("Error managing session %s: %s", session_id, e, exc_info=True)
        return jsonify({"error": str(e)}), 500

@app.route("/status", methods=["GET"])
def system_status():
    """Exposes real-time model loading, index state, and document statistics."""
    try:
        from chatbot import model_status, model_error, selected_model_name
        docs = db.get_documents()
        has_index = os.path.exists(Config.FAISS_INDEX_PATH)
        
        return jsonify({
            "model_status": model_status,
            "model_error": model_error,
            "selected_model": selected_model_name,
            "documents_count": len(docs),
            "documents": docs,
            "has_index": has_index
        })
    except Exception as e:
        logger.error("Failed to load status logs: %s", e, exc_info=True)
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    logger.info("Starting Flask application...")
    app.run(host="0.0.0.0", port=5000, debug=True)
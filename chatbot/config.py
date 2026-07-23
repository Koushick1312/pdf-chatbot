import os

class Config:
    # Model Configurations
    DEFAULT_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
    FALLBACK_MODEL = "meta-llama/Llama-3.2-1B-Instruct"
    EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
    
    # Path Configurations
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DB_PATH = os.path.join(BASE_DIR, "chat.db")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    FAISS_INDEX_PATH = os.path.join(BASE_DIR, "faiss_index")
    
    # RAG Settings
    CHUNK_SIZE = 500
    CHUNK_OVERLAP = 50
    RETRIEVE_K = 4

    # App Settings
    SECRET_KEY = os.environ.get("SECRET_KEY", "pdf_chatbot_secret_key_12345")

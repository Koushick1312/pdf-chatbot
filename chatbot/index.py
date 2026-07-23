import os
import sys
from config import Config
from logger import logger
from database import Database
from chatbot import add_pdf_to_index

def run_indexing() -> None:
    logger.info("Initializing indexing script...")
    db = Database()
    
    # Check if upload directory exists
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    
    # Path to default workspace PDF
    default_pdf_path = os.path.join(Config.BASE_DIR, "Atezhare_Project_Report.docx.pdf")
    
    if os.path.exists(default_pdf_path):
        logger.info(f"Found default document: {default_pdf_path}")
        
        # Copy to uploads directory to keep uploads folder as the single source of truth
        target_path = os.path.join(Config.UPLOAD_FOLDER, "Atezhare_Project_Report.docx.pdf")
        if not os.path.exists(target_path):
            import shutil
            shutil.copy2(default_pdf_path, target_path)
            logger.info(f"Copied default PDF to upload folder: {target_path}")
        
        # Register in SQLite database
        db.add_document("Atezhare_Project_Report.docx.pdf")
        
        # Build FAISS index
        success = add_pdf_to_index(target_path)
        if success:
            logger.info("FAISS index created successfully from default PDF.")
            print("FAISS index created successfully")
        else:
            logger.error("Failed to build FAISS index.")
            print("FAISS index build failed")
    else:
        logger.warning(f"Default document {default_pdf_path} not found.")
        print("Default PDF file not found. Place it in the directory or upload via the web interface.")

if __name__ == "__main__":
    run_indexing()
import os
import time
import torch
import threading
from typing import Generator, List, Dict, Any, Tuple
from transformers import AutoTokenizer, AutoModelForCausalLM, TextIteratorStreamer
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import Config
from logger import logger

# Threading locks and singletons
_model_lock = threading.Lock()
_model = None
_tokenizer = None
_embeddings = None
_vectorstore = None

# Global loading status variables
model_status = "Not Started"
model_error = ""
selected_model_name = ""

def load_embeddings() -> HuggingFaceEmbeddings:
    """Loads and caches the Sentence Transformers embedding model."""
    global _embeddings
    if _embeddings is None:
        logger.info("Initializing embeddings model: %s", Config.EMBEDDING_MODEL)
        _embeddings = HuggingFaceEmbeddings(model_name=Config.EMBEDDING_MODEL)
        logger.info("Embeddings model loaded successfully.")
    return _embeddings

def load_vectorstore() -> Any:
    """Loads and caches the FAISS vectorstore from disk if it exists."""
    global _vectorstore
    if _vectorstore is None:
        embeddings = load_embeddings()
        if os.path.exists(Config.FAISS_INDEX_PATH):
            logger.info("Loading existing FAISS index from: %s", Config.FAISS_INDEX_PATH)
            try:
                _vectorstore = FAISS.load_local(
                    Config.FAISS_INDEX_PATH,
                    embeddings,
                    allow_dangerous_deserialization=True
                )
                logger.info("FAISS index loaded successfully.")
            except Exception as e:
                logger.error("Failed to load FAISS index: %s", e, exc_info=True)
                _vectorstore = None
        else:
            logger.warning("No FAISS index found at %s. Returning None.", Config.FAISS_INDEX_PATH)
            _vectorstore = None
    return _vectorstore

def load_llm_model() -> Tuple[AutoModelForCausalLM, AutoTokenizer]:
    """Loads the causal language model and cached tokenizer.
    Attempts default model first, falls back to alternative model if needed.
    """
    global _model, _tokenizer, model_status, model_error, selected_model_name
    with _model_lock:
        if _model is not None:
            return _model, _tokenizer

        model_status = "Loading"
        logger.info("Initiating LLM load sequence...")
        
        # Determine device and torch type
        device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        logger.info("Using device: %s, Data type: %s", device, dtype)

        models_to_try = [Config.DEFAULT_MODEL, Config.FALLBACK_MODEL]
        
        for model_name in models_to_try:
            try:
                logger.info("Attempting to load model: %s", model_name)
                tokenizer = AutoTokenizer.from_pretrained(model_name)
                
                # Configure parameters for CPU vs GPU execution
                kwargs = {
                    "torch_dtype": dtype,
                }
                if torch.cuda.is_available():
                    kwargs["device_map"] = "auto"
                
                model = AutoModelForCausalLM.from_pretrained(model_name, **kwargs)
                
                if not torch.cuda.is_available():
                    model = model.to("cpu")
                
                _model = model
                _tokenizer = tokenizer
                selected_model_name = model_name
                model_status = "Loaded"
                logger.info("Model %s loaded successfully.", model_name)
                return _model, _tokenizer
            except Exception as e:
                logger.warning("Failed to load model %s. Error: %s", model_name, e, exc_info=True)
        
        model_status = "Failed"
        model_error = "Failed to load default and fallback models."
        logger.error(model_error)
        raise RuntimeError(model_error)

def init_model_async() -> None:
    """Asynchronously starts loading the LLM model to prevent Flask blockages."""
    thread = threading.Thread(target=load_llm_model, daemon=True)
    thread.start()

def add_pdf_to_index(pdf_path: str) -> bool:
    """Splits an uploaded PDF, generates embeddings, and saves it in the local index."""
    try:
        logger.info("Processing PDF for index update: %s", pdf_path)
        if not os.path.exists(pdf_path):
            logger.error("File does not exist for indexing: %s", pdf_path)
            return False

        loader = PyPDFLoader(pdf_path)
        documents = loader.load()
        
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=Config.CHUNK_SIZE,
            chunk_overlap=Config.CHUNK_OVERLAP
        )
        docs = splitter.split_documents(documents)
        
        if not docs:
            logger.warning("No text chunks could be extracted from: %s", pdf_path)
            return False
            
        embeddings = load_embeddings()
        
        global _vectorstore
        # Reload vector store if null
        if _vectorstore is None:
            _vectorstore = load_vectorstore()
            
        if _vectorstore is None:
            logger.info("Initializing new FAISS index...")
            _vectorstore = FAISS.from_documents(docs, embeddings)
        else:
            logger.info("Appending chunks to existing FAISS index...")
            _vectorstore.add_documents(docs)
            
        os.makedirs(Config.FAISS_INDEX_PATH, exist_ok=True)
        _vectorstore.save_local(Config.FAISS_INDEX_PATH)
        logger.info("FAISS index updated and saved to: %s", Config.FAISS_INDEX_PATH)
        return True
    except Exception as e:
        logger.error("Error adding PDF to index: %s", e, exc_info=True)
        return False

def rebuild_index_from_folder() -> bool:
    """Completely rebuilds the FAISS vector database from all PDF documents in the upload folder."""
    try:
        logger.info("Starting complete index rebuild from folder: %s", Config.UPLOAD_FOLDER)
        if not os.path.exists(Config.UPLOAD_FOLDER):
            os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
            return False
            
        pdf_paths = [
            os.path.join(Config.UPLOAD_FOLDER, f) 
            for f in os.listdir(Config.UPLOAD_FOLDER) 
            if f.lower().endswith(".pdf")
        ]
        
        if not pdf_paths:
            logger.warning("No PDFs found in the upload folder to index.")
            return False
            
        all_docs = []
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=Config.CHUNK_SIZE,
            chunk_overlap=Config.CHUNK_OVERLAP
        )
        
        for path in pdf_paths:
            try:
                loader = PyPDFLoader(path)
                all_docs.extend(splitter.split_documents(loader.load()))
            except Exception as e:
                logger.error("Could not parse file %s: %s", path, e, exc_info=True)
                
        if not all_docs:
            logger.warning("No text extracted from any files. Index rebuild aborted.")
            return False
            
        embeddings = load_embeddings()
        global _vectorstore
        _vectorstore = FAISS.from_documents(all_docs, embeddings)
        _vectorstore.save_local(Config.FAISS_INDEX_PATH)
        logger.info("Index successfully rebuilt with %d chunks.", len(all_docs))
        return True
    except Exception as e:
        logger.error("Failed to rebuild index: %s", e, exc_info=True)
        return False

def generate_response_stream(question: str, history: List[Dict[str, Any]]) -> Generator[Dict[str, Any], None, None]:
    """Generates an answer using similarity search and outputs response tokens as a stream.
    Includes final query response times and document citations.
    """
    start_time = time.time()
    vectorstore = load_vectorstore()
    retrieved_docs = []
    
    if vectorstore is not None:
        try:
            yield {"type": "status", "content": "Querying vector database..."}
            retrieved_docs = vectorstore.similarity_search(question, k=Config.RETRIEVE_K)
        except Exception as e:
            logger.error("Failed to query vector database: %s", e, exc_info=True)
            
    if not retrieved_docs:
        # Fallback response for missing contexts
        yield {"type": "status", "content": "No relevant text documents found."}
        time.sleep(0.5)
        elapsed = time.time() - start_time
        yield {"type": "token", "content": "I couldn't find that information in the uploaded documents."}
        yield {
            "type": "meta",
            "elapsed_time": round(elapsed, 2),
            "sources": []
        }
        return

    # Extract context and build page tags
    context_chunks = []
    for doc in retrieved_docs:
        source_name = os.path.basename(doc.metadata.get("source", "unknown"))
        page_num = doc.metadata.get("page", 0) + 1
        context_chunks.append(f"[Source: {source_name}, Page: {page_num}]\n{doc.page_content}")
    context = "\n\n".join(context_chunks)

    # Ensure model is ready
    global _model, _tokenizer, model_status
    if _model is None or _tokenizer is None:
        if model_status == "Loading":
            yield {"type": "status", "content": "Waiting for LLM initialization..."}
            wait_start = time.time()
            while _model is None and (time.time() - wait_start < 45):
                time.sleep(1)
            if _model is None:
                yield {"type": "error", "content": "LLM loading timed out. Please try again later."}
                return
        elif model_status == "Failed":
            yield {"type": "error", "content": f"LLM loading failed previously: {model_error}"}
            return
        else:
            yield {"type": "status", "content": "Initializing LLM..."}
            try:
                load_llm_model()
            except Exception as e:
                yield {"type": "error", "content": f"LLM initialization error: {e}"}
                return

    # Construct Prompt using chat templates
    system_instruction = (
        "You are a helpful, professional AI chatbot assistant.\n"
        "Use ONLY the retrieved context below to answer the user's question.\n"
        "If the answer cannot be found or derived from the retrieved context, reply exactly with: "
        "\"I couldn't find that information in the uploaded documents.\"\n"
        "Never make up facts or hallucinate. Return your final answer formatted in clean Markdown."
    )
    
    messages = [{"role": "system", "content": system_instruction}]
    
    # Inject chat history logs
    for exchange in history[-5:]:
        messages.append({"role": "user", "content": exchange["question"]})
        messages.append({"role": "assistant", "content": exchange["answer"]})
        
    # Append new query + context
    current_user_message = f"Retrieved Context:\n{context}\n\nQuestion: {question}"
    messages.append({"role": "user", "content": current_user_message})

    yield {"type": "status", "content": "Generating response..."}

    try:
        formatted_prompt = _tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )
        
        inputs = _tokenizer(formatted_prompt, return_tensors="pt")
        input_ids = inputs["input_ids"]
        
        # Shift inputs to target hardware device
        device = next(_model.parameters()).device
        input_ids = input_ids.to(device)
        
        streamer = TextIteratorStreamer(
            _tokenizer,
            skip_prompt=True,
            clean_up_tokenization_spaces=True
        )
        
        # Generation arguments
        generation_kwargs = dict(
            input_ids=input_ids,
            streamer=streamer,
            max_new_tokens=512,
            temperature=0.1,  # Low temperature for factual consistency
            do_sample=True,
            top_p=0.9
        )
        
        # Run generation inside thread with inference mode
        def generate_with_inference_mode():
            with torch.inference_mode():
                _model.generate(**generation_kwargs)
                
        generation_thread = threading.Thread(target=generate_with_inference_mode, daemon=True)
        generation_thread.start()

        generated_answer = ""
        for new_text in streamer:
            # Strip template artifacts
            for tag in ["<|im_end|>", "<|im_start|>", "<|endoftext|>", "assistant", "Assistant:"]:
                new_text = new_text.replace(tag, "")
            
            generated_answer += new_text
            yield {"type": "token", "content": new_text}

        generation_thread.join()

        # Handle empty/unstructured responses
        if not generated_answer.strip():
            yield {"type": "token", "content": "I couldn't find that information in the uploaded documents."}

        # Send completions metadata
        elapsed_time = time.time() - start_time
        sources = list(set([
            f"{os.path.basename(doc.metadata.get('source', 'unknown'))} (Page {doc.metadata.get('page', 0) + 1})"
            for doc in retrieved_docs
        ]))
        
        yield {
            "type": "meta",
            "elapsed_time": round(elapsed_time, 2),
            "sources": sources
        }
        
    except Exception as e:
        logger.error("Error during model generation: %s", e, exc_info=True)
        yield {"type": "error", "content": f"Generation Error: {e}"}

def ask_pdf(question: str) -> str:
    """Synchronous fallback helper to ask questions.
    Returns the accumulated string response.
    """
    history = []
    generator = generate_response_stream(question, history)
    answer_parts = []
    
    for chunk in generator:
        if chunk.get("type") == "token":
            answer_parts.append(chunk.get("content", ""))
        elif chunk.get("type") == "error":
            return f"Error: {chunk.get('content', '')}"
            
    return "".join(answer_parts)
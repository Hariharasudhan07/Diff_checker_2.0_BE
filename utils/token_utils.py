"""
Token counting utilities for batch processing.
"""
import tiktoken
from typing import Tuple


def get_token_count(text: str, model: str = "gpt-4") -> int:
    """
    Estimate token count for a given text using tiktoken.
    
    Parameters
    ----------
    text : str
        The text to count tokens for.
    model : str
        Model name for encoding. Using gpt-4 as default since it's close to LLaMA tokenization.
    
    Returns
    -------
    int
        Estimated token count.
    """
    try:
        encoding = tiktoken.encoding_for_model(model)
        return len(encoding.encode(text))
    except Exception:
        # Fallback: rough estimation (1 token ≈ 4 characters for English)
        return len(text) // 4


def estimate_prompt_tokens(prompt_template: str, doc_a: str, doc_b: str) -> int:
    """
    Estimate total tokens for a prompt with two documents.
    
    Parameters
    ----------
    prompt_template : str
        The prompt template string.
    doc_a : str
        First document content.
    doc_b : str
        Second document content.
    
    Returns
    -------
    int
        Total estimated token count.
    """
    base_tokens = get_token_count(prompt_template)
    doc_a_tokens = get_token_count(doc_a)
    doc_b_tokens = get_token_count(doc_b)
    return base_tokens + doc_a_tokens + doc_b_tokens


def chunk_document(struct_doc: dict, max_chunk_size: int = 5000) -> list:
    """
    Split a structured document into smaller chunks based on pages.
    
    Parameters
    ----------
    struct_doc : dict
        Structured document with 'pages' key.
    max_chunk_size : int
        Maximum tokens per chunk.
    
    Returns
    -------
    list
        List of document chunks, each containing a subset of pages.
    """
    import json
    
    pages = struct_doc.get("pages", [])
    if not pages:
        return [struct_doc]
    
    chunks = []
    current_chunk = {"pages": [], "num_pages": 0, "source_path": struct_doc.get("source_path", "")}
    current_size = 0
    
    for page in pages:
        page_json = json.dumps(page, ensure_ascii=False)
        page_tokens = get_token_count(page_json)
        
        # If a single page exceeds max_chunk_size, include it anyway
        if page_tokens > max_chunk_size:
            # Save current chunk if it has pages
            if current_chunk["pages"]:
                current_chunk["num_pages"] = len(current_chunk["pages"])
                chunks.append(current_chunk)
                current_chunk = {"pages": [], "num_pages": 0, "source_path": struct_doc.get("source_path", "")}
                current_size = 0
            
            # Add the large page as its own chunk
            chunks.append({
                "pages": [page],
                "num_pages": 1,
                "source_path": struct_doc.get("source_path", "")
            })
            continue
        
        # Check if adding this page would exceed the limit
        if current_size + page_tokens > max_chunk_size and current_chunk["pages"]:
            # Save current chunk and start a new one
            current_chunk["num_pages"] = len(current_chunk["pages"])
            chunks.append(current_chunk)
            current_chunk = {"pages": [], "num_pages": 0, "source_path": struct_doc.get("source_path", "")}
            current_size = 0
        
        # Add page to current chunk
        current_chunk["pages"].append(page)
        current_size += page_tokens
    
    # Add the last chunk if it has pages
    if current_chunk["pages"]:
        current_chunk["num_pages"] = len(current_chunk["pages"])
        chunks.append(current_chunk)
    
    return chunks if chunks else [struct_doc]


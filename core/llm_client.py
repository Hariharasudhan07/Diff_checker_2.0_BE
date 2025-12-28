# core/llm_client.py

import json
import time
from typing import Any, Dict, List, Tuple

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate

from config.settings import GROQ_API_KEY, MODEL_NAME, BASE_PROMPT, MAX_TOKENS_PER_REQUEST
from utils.token_utils import estimate_prompt_tokens


class GroqLLMClient:
    """
    Thin wrapper around a Groq-backed chat LLM using LangChain.

    Exposes a `compare` method that sends two docs (A & B) to the model
    using a reusable ChatPromptTemplate and returns the raw text content.
    """

    def __init__(self) -> None:
        self.llm = ChatGroq(
            groq_api_key=GROQ_API_KEY,
            model=MODEL_NAME,
            temperature=0,
        )
        self.prompt = ChatPromptTemplate.from_template(BASE_PROMPT)
        self._chain = self.prompt | self.llm

    def compare(self, doc_a: str, doc_b: str) -> str:
        """
        Compare two documents using the LLM and return the response text.
        Automatically handles batching if documents exceed token limits.

        Parameters
        ----------
        doc_a : str
            First document (e.g., baseline spec/content).
        doc_b : str
            Second document (e.g., updated spec/content).

        Returns
        -------
        str
            The LLM output as a string (expected to be JSON per BASE_PROMPT).
        """
        # Check if we need batch processing
        estimated_tokens = estimate_prompt_tokens(BASE_PROMPT, doc_a, doc_b)
        
        if estimated_tokens <= MAX_TOKENS_PER_REQUEST:
            # Single request - process normally
            response = self._chain.invoke({"doc_a": doc_a, "doc_b": doc_b})
            return getattr(response, "content", str(response))
        else:
            # Need batch processing - delegate to batch_compare
            return self.batch_compare(doc_a, doc_b)
    
    def batch_compare(self, doc_a: str, doc_b: str) -> str:
        """
        Compare two documents in batches when they exceed token limits.
        Splits documents into chunks and processes them separately, then merges results.

        Parameters
        ----------
        doc_a : str
            First document (e.g., baseline spec/content).
        doc_b : str
            Second document (e.g., updated spec/content).

        Returns
        -------
        str
            Merged LLM output as a string (expected to be JSON per BASE_PROMPT).
        """
        from utils.token_utils import chunk_document, get_token_count
        
        # Parse documents back to dicts for chunking
        try:
            struct_a = json.loads(doc_a)
            struct_b = json.loads(doc_b)
        except json.JSONDecodeError:
            # If not JSON, treat as plain text and split by approximate size
            return self._compare_text_chunks(doc_a, doc_b)
        
        # Estimate prompt tokens (base prompt without documents)
        prompt_base_tokens = estimate_prompt_tokens(BASE_PROMPT, "", "")
        # Reserve tokens for prompt and response, leaving room for both document chunks
        available_tokens = MAX_TOKENS_PER_REQUEST - prompt_base_tokens - 1000  # 1000 for response buffer
        chunk_size = max(available_tokens // 2, 2000)  # Split available tokens between two docs, min 2000
        
        # Chunk the documents
        chunks_a = chunk_document(struct_a, max_chunk_size=chunk_size)
        chunks_b = chunk_document(struct_b, max_chunk_size=chunk_size)
        
        # Process each pair of chunks
        batch_results = []
        max_chunks = max(len(chunks_a), len(chunks_b))
        
        for i in range(max_chunks):
            chunk_a = chunks_a[i] if i < len(chunks_a) else {"pages": [], "num_pages": 0}
            chunk_b = chunks_b[i] if i < len(chunks_b) else {"pages": [], "num_pages": 0}
            
            chunk_a_str = json.dumps(chunk_a, ensure_ascii=False, indent=2)
            chunk_b_str = json.dumps(chunk_b, ensure_ascii=False, indent=2)
            
            # Process this batch
            try:
                response = self._chain.invoke({"doc_a": chunk_a_str, "doc_b": chunk_b_str})
                batch_result = getattr(response, "content", str(response))
                batch_results.append(batch_result)
            except Exception as e:
                # If a batch fails, add error info but continue processing
                error_result = json.dumps({
                    "error": f"Batch {i+1} failed: {str(e)}",
                    "batch_number": i + 1
                }, ensure_ascii=False)
                batch_results.append(error_result)
            
            # Small delay between batches to avoid rate limiting (except for last batch)
            if i < max_chunks - 1:
                time.sleep(0.5)  # 500ms delay between batches
        
        # Merge results
        return self._merge_batch_results(batch_results)
    
    def _compare_text_chunks(self, doc_a: str, doc_b: str) -> str:
        """
        Fallback method for comparing plain text documents by splitting into chunks.
        """
        from utils.token_utils import get_token_count
        
        # Estimate prompt tokens and calculate available space
        prompt_base_tokens = estimate_prompt_tokens(BASE_PROMPT, "", "")
        available_tokens = MAX_TOKENS_PER_REQUEST - prompt_base_tokens - 1000
        chunk_size_chars = (available_tokens // 2) * 3  # ~3 chars per token, split between docs
        
        chunks_a = [doc_a[i:i+chunk_size_chars] for i in range(0, len(doc_a), chunk_size_chars)]
        chunks_b = [doc_b[i:i+chunk_size_chars] for i in range(0, len(doc_b), chunk_size_chars)]
        
        batch_results = []
        max_chunks = max(len(chunks_a), len(chunks_b))
        
        for i in range(max_chunks):
            chunk_a = chunks_a[i] if i < len(chunks_a) else ""
            chunk_b = chunks_b[i] if i < len(chunks_b) else ""
            
            try:
                response = self._chain.invoke({"doc_a": chunk_a, "doc_b": chunk_b})
                batch_result = getattr(response, "content", str(response))
                batch_results.append(batch_result)
            except Exception as e:
                error_result = json.dumps({
                    "error": f"Batch {i+1} failed: {str(e)}",
                    "batch_number": i + 1
                }, ensure_ascii=False)
                batch_results.append(error_result)
            
            # Small delay between batches to avoid rate limiting (except for last batch)
            if i < max_chunks - 1:
                time.sleep(0.5)  # 500ms delay between batches
        
        return self._merge_batch_results(batch_results)
    
    def _merge_batch_results(self, batch_results: List[str]) -> str:
        """
        Merge multiple batch comparison results into a single JSON response.
        Deduplicates entries and organizes changes by type.
        
        Parameters
        ----------
        batch_results : List[str]
            List of JSON strings from batch processing.
        
        Returns
        -------
        str
            Merged JSON string.
        """
        from utils.formatter import safe_json_parse
        
        merged = {
            "added": [],
            "removed": [],
            "table_changes": [],
            "modified": [],
            "summary": "",
            "batch_count": len(batch_results),
            "total_changes": 0
        }
        
        summaries = []
        seen_added = set()
        seen_removed = set()
        seen_modified = set()
        seen_table_changes = set()
        
        for i, result_str in enumerate(batch_results):
            result = safe_json_parse(result_str)
            
            if isinstance(result, dict):
                # Merge and deduplicate "added" items
                if "added" in result and isinstance(result["added"], list):
                    for item in result["added"]:
                        item_key = str(item).lower().strip()
                        if item_key not in seen_added:
                            merged["added"].append(item)
                            seen_added.add(item_key)
                
                # Merge and deduplicate "removed" items
                if "removed" in result and isinstance(result["removed"], list):
                    for item in result["removed"]:
                        item_key = str(item).lower().strip()
                        if item_key not in seen_removed:
                            merged["removed"].append(item)
                            seen_removed.add(item_key)
                
                # Merge table_changes with deduplication
                if "table_changes" in result and isinstance(result["table_changes"], list):
                    for change in result["table_changes"]:
                        if isinstance(change, dict):
                            # Create a unique key for this change
                            change_key = (
                                str(change.get("table", "")),
                                str(change.get("field", "")),
                                str(change.get("old_value", "")),
                                str(change.get("new_value", ""))
                            )
                            if change_key not in seen_table_changes:
                                merged["table_changes"].append(change)
                                seen_table_changes.add(change_key)
                
                # Merge modified items with deduplication
                if "modified" in result and isinstance(result["modified"], list):
                    for mod in result["modified"]:
                        if isinstance(mod, dict):
                            mod_key = (
                                str(mod.get("field", "")),
                                str(mod.get("old", "")),
                                str(mod.get("new", ""))
                            )
                            if mod_key not in seen_modified:
                                merged["modified"].append(mod)
                                seen_modified.add(mod_key)
                
                if "summary" in result and result["summary"]:
                    summaries.append(f"Batch {i+1}: {result['summary']}")
        
        # Calculate total changes
        merged["total_changes"] = (
            len(merged["added"]) +
            len(merged["removed"]) +
            len(merged["table_changes"]) +
            len(merged["modified"])
        )
        
        # Create comprehensive summary
        if summaries:
            summary_parts = []
            if merged["total_changes"] > 0:
                summary_parts.append(f"Found {merged['total_changes']} total changes")
                if merged["added"]:
                    summary_parts.append(f"{len(merged['added'])} items added")
                if merged["removed"]:
                    summary_parts.append(f"{len(merged['removed'])} items removed")
                if merged["modified"]:
                    summary_parts.append(f"{len(merged['modified'])} items modified")
                if merged["table_changes"]:
                    summary_parts.append(f"{len(merged['table_changes'])} table changes")
            else:
                summary_parts.append("No changes detected across all batches")
            
            summary_parts.append(f"Processed {len(batch_results)} batch(es)")
            merged["summary"] = ". ".join(summary_parts) + ". " + " | ".join(summaries)
        else:
            if merged["total_changes"] > 0:
                merged["summary"] = f"Found {merged['total_changes']} changes across {len(batch_results)} batch(es)"
            else:
                merged["summary"] = f"No changes detected. Processed {len(batch_results)} batch(es) of document comparison."
        
        return json.dumps(merged, ensure_ascii=False, indent=2)

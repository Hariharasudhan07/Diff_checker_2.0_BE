"""
PDF highlighting utility to mark changes in PDF documents.
Uses PyMuPDF (fitz) to add colored annotations.
"""
import fitz  # PyMuPDF
import re
from typing import Dict, List, Tuple, Optional
import tempfile
import os


class PDFHighlighter:
    """
    Highlights differences in PDF documents based on comparison results.
    - Green for additions (in document B)
    - Red for removals (in document A)
    """
    
    def __init__(self):
        self.green_color = (0.2, 0.8, 0.2)  # RGB for green (additions)
        self.red_color = (1.0, 0.3, 0.3)   # RGB for red (removals)
    
    def highlight_changes(
        self, 
        pdf_path: str, 
        changes: Dict,
        is_before: bool = True
    ) -> str:
        """
        Highlight changes in a PDF document.
        
        Parameters
        ----------
        pdf_path : str
            Path to the PDF file
        changes : dict
            Comparison results from the LLM
        is_before : bool
            True if this is the "before" document (highlight removals in red)
            False if this is the "after" document (highlight additions in green)
        
        Returns
        -------
        str
            Path to the highlighted PDF file
        """
        doc = fitz.open(pdf_path)
        
        # Get text to highlight based on document type
        if is_before:
            # Highlight removals in red
            text_to_highlight = self._extract_removal_texts(changes)
            color = self.red_color
        else:
            # Highlight additions in green
            text_to_highlight = self._extract_addition_texts(changes)
            color = self.green_color
        
        # Also highlight modified items
        modified_texts = self._extract_modified_texts(changes, is_before)
        text_to_highlight.extend(modified_texts)
        
        # Highlight text on each page
        for page_num in range(len(doc)):
            page = doc[page_num]
            page_text = page.get_text()
            
            # Search and highlight each text pattern
            for text_pattern in text_to_highlight:
                if text_pattern:
                    self._highlight_text_on_page(page, text_pattern, color)
        
        # Save highlighted PDF
        output_path = self._save_highlighted_pdf(doc, pdf_path, is_before)
        doc.close()
        
        return output_path
    
    def _extract_removal_texts(self, changes: Dict) -> List[str]:
        """Extract texts that were removed (should be highlighted in red on before doc)."""
        texts = []
        
        if "removed" in changes and isinstance(changes["removed"], list):
            texts.extend(changes["removed"])
        
        if "modified" in changes and isinstance(changes["modified"], list):
            for mod in changes["modified"]:
                if isinstance(mod, dict) and "old" in mod:
                    texts.append(str(mod["old"]))
        
        if "table_changes" in changes and isinstance(changes["table_changes"], list):
            for change in changes["table_changes"]:
                if isinstance(change, dict) and "old_value" in change:
                    texts.append(str(change["old_value"]))
        
        return texts
    
    def _extract_addition_texts(self, changes: Dict) -> List[str]:
        """Extract texts that were added (should be highlighted in green on after doc)."""
        texts = []
        
        if "added" in changes and isinstance(changes["added"], list):
            texts.extend(changes["added"])
        
        if "modified" in changes and isinstance(changes["modified"], list):
            for mod in changes["modified"]:
                if isinstance(mod, dict) and "new" in mod:
                    texts.append(str(mod["new"]))
        
        if "table_changes" in changes and isinstance(changes["table_changes"], list):
            for change in changes["table_changes"]:
                if isinstance(change, dict) and "new_value" in change:
                    texts.append(str(change["new_value"]))
        
        return texts
    
    def _extract_modified_texts(self, changes: Dict, is_before: bool) -> List[str]:
        """Extract modified texts (old for before, new for after)."""
        texts = []
        
        if "modified" in changes and isinstance(changes["modified"], list):
            for mod in changes["modified"]:
                if isinstance(mod, dict):
                    if is_before and "old" in mod:
                        texts.append(str(mod["old"]))
                    elif not is_before and "new" in mod:
                        texts.append(str(mod["new"]))
        
        return texts
    
    def _highlight_text_on_page(self, page, text: str, color: Tuple[float, float, float]):
        """
        Highlight all occurrences of text on a page.
        Uses multiple strategies to find and highlight text.
        """
        if not text or len(text.strip()) < 1:
            return
        
        # Clean text for searching
        search_text = str(text).strip()
        
        # Strategy 1: Try exact match
        text_instances = page.search_for(search_text, flags=fitz.TEXT_DEHYPHENATE)
        
        # Strategy 2: If no exact match, try with normalized whitespace
        if not text_instances:
            cleaned = re.sub(r'\s+', ' ', search_text)
            text_instances = page.search_for(cleaned, flags=fitz.TEXT_DEHYPHENATE)
        
        # Strategy 3: Try case-insensitive search
        if not text_instances:
            text_instances = page.search_for(search_text, flags=fitz.TEXT_DEHYPHENATE | fitz.TEXT_IGNORECASE)
        
        # Strategy 4: Extract and search for key numerical values
        if not text_instances and len(search_text) > 3:
            # Extract numbers, dates, and key values
            patterns = [
                r'[\d,]+\.?\d*[E\+\-]?\d*',  # Numbers with scientific notation
                r'\d{4}[/-]\d{1,2}[/-]\d{1,2}',  # Dates
                r'@\d+°C',  # Temperature values
                r'\d+\s*[m³/h|kW|kcal/h|mmAq]',  # Units
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, search_text)
                for match in matches:
                    instances = page.search_for(match, flags=fitz.TEXT_DEHYPHENATE)
                    text_instances.extend(instances)
        
        # Strategy 5: Try searching for individual words if text is long
        if not text_instances and len(search_text) > 10:
            words = re.findall(r'\b\w+\b', search_text)
            # Search for key words (longer words are more specific)
            important_words = [w for w in words if len(w) > 4][:3]
            for word in important_words:
                instances = page.search_for(word, flags=fitz.TEXT_DEHYPHENATE)
                text_instances.extend(instances)
        
        # Highlight all found instances
        for inst in text_instances:
            try:
                highlight = page.add_highlight_annot(inst)
                highlight.set_colors(stroke=color)
                highlight.set_opacity(0.3)  # Semi-transparent
                highlight.update()
            except Exception:
                # Skip if highlighting fails for this instance
                continue
    
    def _save_highlighted_pdf(self, doc: fitz.Document, original_path: str, is_before: bool) -> str:
        """Save the highlighted PDF to a temporary file."""
        suffix = "_before_highlighted.pdf" if is_before else "_after_highlighted.pdf"
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        tmp.close()
        
        doc.save(tmp.name)
        return tmp.name


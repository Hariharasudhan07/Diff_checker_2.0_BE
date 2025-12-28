from core.extractor import PDFExtractor
from core.compare import DocumentComparator
from utils.formatter import safe_json_parse
from utils.pdf_highlighter import PDFHighlighter

class DiffService:
    def __init__(self):
        self.extractor = PDFExtractor()
        self.comparator = DocumentComparator()
        self.highlighter = PDFHighlighter()

    def compare_pdfs(self, pdf1: str, pdf2: str) -> dict:
        """
        Extract structured JSON from both PDFs and get LLM comparison.
        Also generates highlighted PDFs.
        Returns a dict with comparison results and highlighted PDF paths.
        """
        struct_a = self.extractor.extract_structured(pdf1)
        struct_b = self.extractor.extract_structured(pdf2)

        raw_output = self.comparator.run(struct_a, struct_b)
        comparison_result = safe_json_parse(raw_output)
        
        # Generate highlighted PDFs if comparison was successful
        highlighted_before = None
        highlighted_after = None
        
        if isinstance(comparison_result, dict) and "error" not in comparison_result:
            try:
                highlighted_before = self.highlighter.highlight_changes(
                    pdf1, comparison_result, is_before=True
                )
                highlighted_after = self.highlighter.highlight_changes(
                    pdf2, comparison_result, is_before=False
                )
            except Exception as e:
                # If highlighting fails, continue without it
                comparison_result["highlighting_error"] = str(e)
        
        # Add highlighted PDF paths to result
        comparison_result["highlighted_before_pdf"] = highlighted_before
        comparison_result["highlighted_after_pdf"] = highlighted_after
        comparison_result["original_before_pdf"] = pdf1
        comparison_result["original_after_pdf"] = pdf2
        
        return comparison_result

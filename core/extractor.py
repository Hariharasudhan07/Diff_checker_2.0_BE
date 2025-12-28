import pymupdf4llm


class PDFExtractor:
    @staticmethod
    def extract_structured(path: str) -> dict:
        """
        Extracts the PDF into a structured JSON-like Python dict using pymupdf4llm
        and the LlamaMarkdownReader (per-page objects converted to dicts).
        """
        reader = pymupdf4llm.LlamaMarkdownReader()
        docs = reader.load_data(path)  # list of page-like objects [web:39][web:43]

        pages = [d.to_dict() for d in docs]  # each item is a dict per page [web:39]

        return {
            "pages": pages,
            "num_pages": len(pages),
            "source_path": path,
        }

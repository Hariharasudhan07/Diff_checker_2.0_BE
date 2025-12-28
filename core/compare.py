import json
from core.llm_client import GroqLLMClient

class DocumentComparator:
    def __init__(self):
        self.llm = GroqLLMClient()

    def run(self, struct_a: dict, struct_b: dict) -> str:
        """
        Convert structured dicts to JSON strings and send to LLM for comparison.
        Returns raw LLM text (expected JSON).
        """
        doc_a = json.dumps(struct_a, ensure_ascii=False, indent=2)
        doc_b = json.dumps(struct_b, ensure_ascii=False, indent=2)

        return self.llm.compare(doc_a, doc_b)

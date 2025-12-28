import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MODEL_NAME ="openai/gpt-oss-120b"

# Batch processing configuration
MAX_TOKENS_PER_REQUEST = int(os.getenv("MAX_TOKENS_PER_REQUEST", "8000"))  # Safe limit below 12000 TPM
CHUNK_SIZE_TOKENS = int(os.getenv("CHUNK_SIZE_TOKENS", "5000"))  # Size for document chunks

BASE_PROMPT = """
You are an expert technical document comparison AI specializing in detecting ALL differences between technical specifications.

The documents are extracted using pdfplumber4llm, so you receive structured JSON with:
- tables
- rows/columns
- Japanese & English text
- layout blocks
- numerical values

**CRITICAL INSTRUCTIONS:**
1. Compare EVERY field, value, and section systematically
2. Detect ALL numerical changes (even small ones like 1.304E+06 → 1.345E+06)
3. Detect formatting changes (spacing, alignment, units)
4. Detect missing/added items (fans, sections, rows)
5. Detect temperature changes (e.g., @35°C → @40°C)
6. Detect flow/volume changes (e.g., 1,772 m³/min → 1,603 m³/min)
7. Detect date changes
8. Be extremely thorough - if values differ even slightly, report them
9. For each change, provide the EXACT old and new values

Respond in **valid JSON only**:
{{
 "added": ["item that exists in B but not in A"],
 "removed": ["item that exists in A but not in B"],
 "table_changes": [
    {{
      "table": "table identifier, section name, or page number",
      "field": "field name or label",
      "old_value": "exact value from Document A",
      "new_value": "exact value from Document B",
      "change_type": "numerical|formatting|temperature|flow|date|other"
    }}
 ],
 "modified": [
    {{
      "field": "field name or label",
      "old": "exact value from Document A",
      "new": "exact value from Document B",
      "change_type": "numerical|formatting|temperature|flow|date|other",
      "section": "section name if applicable"
    }}
 ],
 "summary": "comprehensive summary of all changes found"
}}

**IMPORTANT:** If you find NO changes, still return the JSON structure with empty arrays and a summary saying "No differences detected". Be very thorough - technical documents often have subtle but important differences.

--- Document A (BEFORE) ---
{doc_a}

--- Document B (AFTER) ---
{doc_b}
"""

def verify_braces(s):
    from string import Formatter
    for literal_text, field_name, format_spec, conversion in Formatter().parse(s):
        if field_name is None:
            continue
        if field_name not in {"doc_a", "doc_b"}:
            print(f"Unexpected field name '{field_name}'")
    return s


verify_braces(BASE_PROMPT)
import json

def safe_json_parse(text: str) -> dict:
    """
    Try to convert LLM output into JSON. If parsing fails, return an error dict.
    Also strips code fences if present.
    """
    if text is None:
        return {"error": "No output from LLM", "raw_output": text}

    try:
        cleaned = text.strip()
        # remove possible markdown code fences
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```", 2)[-1].strip()
        # sometimes models return ```json ... ```
        cleaned = cleaned.replace("```json", "").replace("```", "").strip()
        return json.loads(cleaned)
    except Exception:
        return {"error": "Invalid JSON returned from LLM", "raw_output": text}
    
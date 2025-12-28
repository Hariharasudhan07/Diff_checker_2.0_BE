"""
Utility to format comparison results into concise, readable summaries.
"""
from typing import Dict, List


def format_concise_summary(changes: Dict) -> str:
    """
    Create a concise, well-formatted summary of changes.
    
    Parameters
    ----------
    changes : dict
        Comparison results from LLM
    
    Returns
    -------
    str
        Formatted summary string
    """
    if not isinstance(changes, dict):
        return "No changes detected."
    
    summary_parts = []
    
    # Count changes by type
    num_added = len(changes.get("added", [])) if isinstance(changes.get("added"), list) else 0
    num_removed = len(changes.get("removed", [])) if isinstance(changes.get("removed"), list) else 0
    num_modified = len(changes.get("modified", [])) if isinstance(changes.get("modified"), list) else 0
    num_table_changes = len(changes.get("table_changes", [])) if isinstance(changes.get("table_changes"), list) else 0
    total = num_added + num_removed + num_modified + num_table_changes
    
    if total == 0:
        return "✅ No differences detected between the documents."
    
    # Header
    summary_parts.append(f"## 📊 Found {total} change(s)")
    
    # Breakdown
    breakdown = []
    if num_added > 0:
        breakdown.append(f"➕ {num_added} added")
    if num_removed > 0:
        breakdown.append(f"➖ {num_removed} removed")
    if num_modified > 0:
        breakdown.append(f"🔄 {num_modified} modified")
    if num_table_changes > 0:
        breakdown.append(f"📋 {num_table_changes} table changes")
    
    if breakdown:
        summary_parts.append("**Breakdown:** " + " | ".join(breakdown))
    
    # Key changes (top 5-10 most important)
    key_changes = _extract_key_changes(changes)
    if key_changes:
        summary_parts.append("\n### 🔑 Key Changes:")
        for i, change in enumerate(key_changes[:10], 1):
            summary_parts.append(f"{i}. {change}")
    
    return "\n".join(summary_parts)


def _extract_key_changes(changes: Dict) -> List[str]:
    """Extract the most important/significant changes."""
    key_changes = []
    
    # Prioritize numerical changes and important modifications
    if "modified" in changes and isinstance(changes["modified"], list):
        for mod in changes["modified"][:5]:  # Top 5 modifications
            if isinstance(mod, dict):
                field = mod.get("field", "Field")
                old_val = mod.get("old", "")
                new_val = mod.get("new", "")
                change_type = mod.get("change_type", "")
                
                if old_val and new_val:
                    change_desc = f"**{field}**: {old_val} → {new_val}"
                    if change_type:
                        change_desc += f" ({change_type})"
                    key_changes.append(change_desc)
    
    # Add table changes
    if "table_changes" in changes and isinstance(changes["table_changes"], list):
        for change in changes["table_changes"][:3]:  # Top 3 table changes
            if isinstance(change, dict):
                field = change.get("field", "Field")
                old_val = change.get("old_value", "")
                new_val = change.get("new_value", "")
                if old_val and new_val:
                    key_changes.append(f"**{field}** (table): {old_val} → {new_val}")
    
    # Add notable additions/removals
    if "added" in changes and isinstance(changes["added"], list):
        for item in changes["added"][:3]:  # Top 3 additions
            if item:
                key_changes.append(f"➕ Added: {str(item)[:100]}")
    
    if "removed" in changes and isinstance(changes["removed"], list):
        for item in changes["removed"][:3]:  # Top 3 removals
            if item:
                key_changes.append(f"➖ Removed: {str(item)[:100]}")
    
    return key_changes


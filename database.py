"""
database.py - Supabase integration for the Candidate Screener Agent
"""

import os
import sys
import os

# Force UTF-8 output on Windows without replacing stdout
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from typing import Optional, Dict, Any, List
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()


def get_supabase_client() -> Optional[Client]:
    """Create and return a Supabase client."""
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_KEY", "").strip()

    if not url or not key:
        return None
    if "your_supabase" in url or "your_supabase" in key:
        return None

    try:
        return create_client(url, key)
    except Exception as e:
        print(f"[DB] Failed to create Supabase client: {e}")
        return None


def save_candidate(client: Client, data: Dict[str, Any]) -> Optional[str]:
    """
    Insert a candidate record into Supabase.
    Returns the new record's UUID on success, None on failure.
    """
    # Only include columns that the schema supports
    record = {
        "filename":        data.get("filename", "unknown.pdf"),
        "score":           int(data.get("score", 0)),
        "grade":           data.get("grade", "F"),
        "recommendation":  data.get("recommendation", ""),
        "summary":         data.get("summary", ""),
    }

    # Optional fields - only add if present and non-empty
    optional_fields = [
        "name", "email", "phone", "location",
        "education_level", "years_experience",
        "strengths", "weaknesses", "skills",
        "raw_resume_text",
    ]
    for field in optional_fields:
        val = data.get(field)
        if val is not None and val != "" and val != [] and val != 0:
            record[field] = val

    try:
        response = client.table("candidates").insert(record).execute()
        if response.data:
            return response.data[0].get("id")
        return None
    except Exception as e:
        print(f"[DB] Insert error: {e}")
        return None


def fetch_all_candidates(client: Client) -> List[Dict[str, Any]]:
    """Fetch all candidates ordered by score descending."""
    try:
        response = (
            client.table("candidates")
            .select("id, name, filename, score, grade, recommendation, summary, created_at")
            .order("score", desc=True)
            .execute()
        )
        return response.data or []
    except Exception as e:
        print(f"[DB] Fetch error: {e}")
        return []

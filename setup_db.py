"""
setup_db.py - One-time Supabase setup helper
Run once before using the screener: python setup_db.py
"""

import os
from dotenv import load_dotenv
load_dotenv()

from database import get_supabase_client


def main():
    print("Testing Supabase connection...")
    client = get_supabase_client()

    if client is None:
        print("\nERROR: Supabase client could not be created.")
        print("  Check SUPABASE_URL and SUPABASE_KEY in your .env file.")
        return

    try:
        response = client.table("candidates").select("id").limit(1).execute()
        count = len(response.data or [])
        print(f"SUCCESS: Connected to Supabase. Candidates table has {count} record(s).")

    except Exception as e:
        err_str = str(e)
        print(f"\nWARNING: {err_str}")

        if "relation" in err_str.lower() or "does not exist" in err_str.lower() or "PGRST" in err_str:
            print("\nThe 'candidates' table does not exist yet.")
            print("Please run the SQL in schema.sql via your Supabase SQL Editor:")
            print("  https://supabase.com/dashboard/project/lrhszbyaxjvakejskxdk/sql/new")
            print("\nCopy the contents of schema.sql and paste + execute them there.")


if __name__ == "__main__":
    main()

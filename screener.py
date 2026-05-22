"""
screener.py - AI Candidate Screener Agent
==========================================
Uses Groq (LLaMA-3.3-70b) to analyse PDF resumes, score them,
generate a recruiter summary, and persist results to Supabase.

Usage:
    python screener.py <resume.pdf>            # Screen a single PDF
    python screener.py <folder/>               # Screen all PDFs in a folder
    python screener.py <resume.pdf> --no-db    # Skip Supabase saving
    python screener.py --list                  # List saved candidates from DB
    python screener.py                         # Interactive menu
"""

import sys
import os
import json
import argparse
import re
from pathlib import Path
from typing import Optional, Dict, Any, List

# Force UTF-8 output on Windows without replacing stdout (avoids Rich crash)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from dotenv import load_dotenv
from groq import Groq
import PyPDF2
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Prompt, Confirm
from rich import box
from rich.text import Text

load_dotenv()

console = Console()

# ── Groq model ────────────────────────────────────────────────────────────────
GROQ_MODEL = "llama-3.3-70b-versatile"

# ── Score thresholds ───────────────────────────────────────────────────────────
GRADE_THRESHOLDS = [
    (90, "A+", "Strong Hire",     "bright_green"),
    (80, "A",  "Hire",            "green"),
    (70, "B+", "Consider",        "yellow"),
    (60, "B",  "Maybe",           "yellow"),
    (50, "C",  "Weak",            "orange1"),
    (0,  "D",  "Do Not Proceed",  "red"),
]


# ─────────────────────────────────────────────────────────────────────────────
# PDF EXTRACTION
# ─────────────────────────────────────────────────────────────────────────────

def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract raw text from a PDF file using PyPDF2."""
    text_parts: List[str] = []
    try:
        with open(pdf_path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
    except Exception as e:
        console.print(f"[red]PDF read error for '{pdf_path}': {e}[/red]")
        return ""
    return "\n".join(text_parts).strip()


# ─────────────────────────────────────────────────────────────────────────────
# GROQ AI ANALYSIS
# ─────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert technical recruiter AI. Your job is to analyse a resume
and return a structured JSON evaluation. Be objective, fair, and thorough.

You MUST respond with ONLY valid JSON — no markdown fences, no extra text.

The JSON must have exactly these keys:
{
  "name":            "<full name or 'Unknown'>",
  "email":           "<email or null>",
  "phone":           "<phone or null>",
  "location":        "<city/country or null>",
  "years_experience": <number (float), e.g. 3.5>,
  "education_level": "<PhD | Master | Bachelor | Diploma | High School | Self-Taught | Unknown>",
  "skills":          ["skill1", "skill2", ...],
  "score":           <integer 0-100>,
  "strengths":       ["strength1", "strength2", ...],
  "weaknesses":      ["weakness1", "weakness2", ...],
  "summary":         "<2-3 sentence recruiter summary suitable for a hiring manager>"
}

Scoring rubric (total 100 points):
  - Relevant skills & tech stack      : 30 pts
  - Years of experience               : 20 pts
  - Education & certifications        : 15 pts
  - Project quality & impact          : 20 pts
  - Communication & resume clarity    : 15 pts
"""

def analyse_resume(groq_client: Groq, resume_text: str, filename: str) -> Optional[Dict[str, Any]]:
    """Send resume text to Groq and return parsed JSON evaluation."""
    if not resume_text.strip():
        console.print(f"[yellow]Warning: No text extracted from '{filename}'. Skipping.[/yellow]")
        return None

    # Truncate very long resumes to stay within context limits (~6000 chars)
    truncated = resume_text[:6000]

    try:
        response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": f"Analyse this resume:\n\n{truncated}"},
            ],
            temperature=0.2,
            max_tokens=1024,
        )
        raw = response.choices[0].message.content.strip()

        # Strip markdown fences if model adds them anyway
        raw = re.sub(r"^```[a-z]*\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

        return json.loads(raw)

    except json.JSONDecodeError as e:
        console.print(f"[red]JSON parse error: {e}[/red]")
        console.print(f"[dim]Raw response: {raw[:500]}[/dim]")
        return None
    except Exception as e:
        console.print(f"[red]Groq API error: {e}[/red]")
        return None


# ─────────────────────────────────────────────────────────────────────────────
# SCORING HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def get_grade_info(score: int):
    """Return (grade, recommendation, color) for a given score."""
    for threshold, grade, rec, color in GRADE_THRESHOLDS:
        if score >= threshold:
            return grade, rec, color
    return "D", "Do Not Proceed", "red"


def make_score_bar(score: int, width: int = 30) -> str:
    """Return an ASCII progress bar for the score."""
    filled = int((score / 100) * width)
    bar = "#" * filled + "-" * (width - filled)
    return f"[{bar}] {score}/100"


# ─────────────────────────────────────────────────────────────────────────────
# DISPLAY
# ─────────────────────────────────────────────────────────────────────────────

def display_result(result: Dict[str, Any], filename: str) -> None:
    """Render a rich panel with the screening result."""
    score = result.get("score", 0)
    grade, recommendation, color = get_grade_info(score)
    result["grade"] = grade
    result["recommendation"] = recommendation

    name = result.get("name", "Unknown")
    email = result.get("email") or "N/A"
    phone = result.get("phone") or "N/A"
    location = result.get("location") or "N/A"
    edu = result.get("education_level", "Unknown")
    exp = result.get("years_experience", 0)
    skills = result.get("skills", [])
    strengths = result.get("strengths", [])
    weaknesses = result.get("weaknesses", [])
    summary = result.get("summary", "")

    # Header panel
    header = Text()
    header.append(f"  {name}\n", style="bold white")
    header.append(f"  {email}  |  {phone}  |  {location}\n", style="dim white")
    header.append(f"  {edu}  |  {exp} years experience\n", style="cyan")
    header.append(f"\n  Score: {make_score_bar(score)}\n", style=color)
    header.append(f"  Grade: {grade}   Recommendation: {recommendation}", style=f"bold {color}")

    console.print(Panel(header, title=f"[bold]{filename}[/bold]", border_style=color, expand=True))

    # Details table
    tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    tbl.add_column("Label",  style="bold dim", width=14)
    tbl.add_column("Value",  style="white")

    tbl.add_row("Skills",    ", ".join(skills[:10]) if skills else "N/A")
    tbl.add_row("Strengths", " | ".join(strengths[:3]) if strengths else "N/A")
    tbl.add_row("Weaknesses"," | ".join(weaknesses[:3]) if weaknesses else "N/A")
    tbl.add_row("Summary",   summary)

    console.print(tbl)
    console.print()


def display_leaderboard(candidates: List[Dict[str, Any]]) -> None:
    """Display all saved candidates as a ranked table."""
    if not candidates:
        console.print("[yellow]No candidates in database yet.[/yellow]")
        return

    tbl = Table(title="Candidate Leaderboard", box=box.ROUNDED, border_style="cyan")
    tbl.add_column("Rank",           style="bold dim",   justify="right", width=5)
    tbl.add_column("Name",           style="bold white",  width=22)
    tbl.add_column("File",           style="dim",         width=22)
    tbl.add_column("Score",          style="bold",        width=8,  justify="right")
    tbl.add_column("Grade",          style="bold",        width=6)
    tbl.add_column("Recommendation", style="white",       width=18)
    tbl.add_column("Summary",        style="dim white",   width=40)

    for i, c in enumerate(candidates, 1):
        score = c.get("score", 0)
        _, _, color = get_grade_info(score)
        tbl.add_row(
            str(i),
            c.get("name") or "Unknown",
            c.get("filename", ""),
            f"[{color}]{score}[/{color}]",
            f"[{color}]{c.get('grade','')}[/{color}]",
            c.get("recommendation", ""),
            (c.get("summary") or "")[:60] + "..." if len(c.get("summary","")) > 60 else c.get("summary",""),
        )

    console.print(tbl)


# ─────────────────────────────────────────────────────────────────────────────
# CORE SCREENING FLOW
# ─────────────────────────────────────────────────────────────────────────────

def screen_resume(
    pdf_path: str,
    groq_client: Groq,
    db_client=None,
    save_to_db: bool = True,
) -> Optional[Dict[str, Any]]:
    """
    Full pipeline: extract PDF -> Groq analysis -> display -> (optionally) save to DB.
    Returns the result dict or None on failure.
    """
    filename = Path(pdf_path).name

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task(f"[cyan]Extracting text from {filename}...", total=None)
        resume_text = extract_text_from_pdf(pdf_path)

        if not resume_text:
            return None

        progress.update(task, description=f"[yellow]Analysing {filename} with Groq AI...")
        result = analyse_resume(groq_client, resume_text, filename)

    if result is None:
        console.print(f"[red]Analysis failed for '{filename}'.[/red]")
        return None

    # Enrich result with metadata
    score = result.get("score", 0)
    grade, recommendation, _ = get_grade_info(score)
    result["grade"] = grade
    result["recommendation"] = recommendation
    result["filename"] = filename
    result["raw_resume_text"] = resume_text[:3000]  # store a preview

    display_result(result, filename)

    # Save to Supabase
    if save_to_db and db_client is not None:
        from database import save_candidate
        record_id = save_candidate(db_client, result)
        if record_id:
            console.print(f"[green]Saved to Supabase [ID: {record_id}][/green]\n")
        else:
            console.print("[yellow]Warning: Could not save to Supabase.[/yellow]\n")
    elif save_to_db and db_client is None:
        console.print("[yellow]Supabase not configured — result not saved.[/yellow]\n")

    return result


def screen_folder(
    folder_path: str,
    groq_client: Groq,
    db_client=None,
    save_to_db: bool = True,
) -> None:
    """Screen every PDF inside a folder and print a leaderboard at the end."""
    folder = Path(folder_path)
    if not folder.is_dir():
        console.print(f"[red]'{folder_path}' is not a valid folder.[/red]")
        return

    pdfs = sorted(folder.glob("*.pdf"))
    if not pdfs:
        console.print(f"[yellow]No PDF files found in '{folder_path}'.[/yellow]")
        return

    console.print(Panel(
        f"[bold cyan]Screening {len(pdfs)} resume(s) from: {folder_path}[/bold cyan]",
        border_style="blue",
    ))

    results: List[Dict[str, Any]] = []
    for pdf in pdfs:
        result = screen_resume(str(pdf), groq_client, db_client, save_to_db=save_to_db)
        if result:
            results.append(result)

    if results:
        # Sort by score and show local leaderboard
        results.sort(key=lambda r: r.get("score", 0), reverse=True)
        console.rule("[bold cyan]Batch Results Leaderboard[/bold cyan]")
        display_leaderboard(results)


# ─────────────────────────────────────────────────────────────────────────────
# INTERACTIVE MENU
# ─────────────────────────────────────────────────────────────────────────────

def interactive_menu(groq_client: Groq, db_client=None) -> None:
    """Show an interactive CLI menu."""
    console.print(Panel(
        "[bold cyan]Candidate Screener Agent[/bold cyan]\n"
        "[dim]Powered by Groq LLaMA-3.3-70b + Supabase[/dim]",
        border_style="cyan",
        expand=False,
    ))

    while True:
        console.print("\n[bold]What would you like to do?[/bold]")
        console.print("  [cyan]1[/cyan] - Screen a single PDF resume")
        console.print("  [cyan]2[/cyan] - Screen all PDFs in a folder")
        console.print("  [cyan]3[/cyan] - View saved candidates (leaderboard)")
        console.print("  [cyan]4[/cyan] - Exit")

        choice = Prompt.ask("\nEnter choice", choices=["1", "2", "3", "4"], default="1")

        if choice == "1":
            path = Prompt.ask("Enter path to PDF").strip().strip('"')
            if not Path(path).is_file():
                console.print(f"[red]File not found: {path}[/red]")
                continue
            use_db = db_client is not None and Confirm.ask("Save result to Supabase?", default=True)
            screen_resume(path, groq_client, db_client, save_to_db=use_db)

        elif choice == "2":
            folder = Prompt.ask("Enter folder path").strip().strip('"')
            use_db = db_client is not None and Confirm.ask("Save results to Supabase?", default=True)
            screen_folder(folder, groq_client, db_client, save_to_db=use_db)

        elif choice == "3":
            if db_client is None:
                console.print("[yellow]Supabase not configured.[/yellow]")
            else:
                from database import fetch_all_candidates
                candidates = fetch_all_candidates(db_client)
                display_leaderboard(candidates)

        elif choice == "4":
            console.print("[dim]Goodbye![/dim]")
            break


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Candidate Screener Agent — AI-powered PDF resume analyser"
    )
    parser.add_argument("path", nargs="?", help="Path to a PDF file or folder of PDFs")
    parser.add_argument("--no-db", action="store_true", help="Skip saving results to Supabase")
    parser.add_argument("--list", action="store_true", help="List all saved candidates from DB")
    args = parser.parse_args()

    # ── Groq client ──────────────────────────────────────────────────────────
    groq_api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not groq_api_key or "your_groq" in groq_api_key:
        console.print("[bold red]Error: GROQ_API_KEY not set in .env[/bold red]")
        sys.exit(1)
    groq_client = Groq(api_key=groq_api_key)

    # ── Supabase client ───────────────────────────────────────────────────────
    db_client = None
    if not args.no_db:
        from database import get_supabase_client
        db_client = get_supabase_client()
        if db_client:
            console.print("[green]Supabase connected.[/green]")
        else:
            console.print("[yellow]Supabase not configured — results will not be saved.[/yellow]")

    # ── Dispatch ──────────────────────────────────────────────────────────────
    if args.list:
        if db_client is None:
            console.print("[red]Supabase required for --list.[/red]")
            sys.exit(1)
        from database import fetch_all_candidates
        display_leaderboard(fetch_all_candidates(db_client))

    elif args.path:
        target = Path(args.path)
        save = not args.no_db

        if target.is_dir():
            screen_folder(str(target), groq_client, db_client, save_to_db=save)
        elif target.is_file() and target.suffix.lower() == ".pdf":
            screen_resume(str(target), groq_client, db_client, save_to_db=save)
        else:
            console.print(f"[red]'{args.path}' is not a PDF file or folder.[/red]")
            sys.exit(1)

    else:
        interactive_menu(groq_client, db_client)


if __name__ == "__main__":
    main()

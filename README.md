# Candidate Screener Agent

An AI-powered candidate screening agent that extracts information from PDF resumes, scores them using a structured rubric, and generates recruiter-friendly summaries. The screening results, including contact details, experience level, key skills, strengths, weaknesses, and scores, are saved to a Supabase database.

## 🚀 Features

*   **PDF Extraction**: Automatically extracts text from PDF resumes.
*   **Groq LLM Analysis**: Uses the `llama-3.3-70b-versatile` model on Groq to evaluate the candidate's profile.
*   **Structured Scoring & Grading**:
    *   Scores resumes out of 100 based on a standardized rubric.
    *   Categorizes candidates into Grades (A+, A, B+, B, C, D) and Recommendations (Strong Hire, Hire, Consider, Maybe, Weak, Do Not Proceed).
*   **Rich CLI Terminal Output**: Displays formatted candidate cards, score bars, and a local leaderboard using `rich`.
*   **Database Persistence**: Automatically saves screening results, parsed contact info, strengths, weaknesses, and a text preview to a Supabase table.
*   **Batch Folder Processing**: Screen an entire folder of resumes at once and displays a final ranked leaderboard.

---

## 🛠️ Setup Instructions

### 1. Prerequisites
Ensure you have Python 3.8+ installed on your system.

### 2. Install Dependencies
Clone this repository and install the required Python packages:
```bash
pip install -r requirements.txt
```

### 3. Setup Environment Variables
Create a `.env` file in the root of the project directory and fill in your API keys:
```env
GROQ_API_KEY=your_groq_api_key
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_KEY=your-supabase-anon-key
```

### 4. Create the Database Schema in Supabase
Log into your Supabase Dashboard, open the **SQL Editor**, create a new query, copy the contents of `schema.sql` into it, and click **Run**. This will create the `candidates` table.

Test your database connection by running:
```bash
python setup_db.py
```

---

## 💻 How to Use

### Run the Interactive Menu
To open the interactive menu interface:
```bash
python screener.py
```

### Screen a Single Resume PDF
```bash
python screener.py path/to/resume.pdf
```

### Screen a Folder of Resumes
```bash
python screener.py path/to/folder/
```

### Skip Database Saving (Local Mode)
To run candidate screening without writing to Supabase, use the `--no-db` flag:
```bash
python screener.py path/to/resume.pdf --no-db
```

### View Saved Candidates Leaderboard
```bash
python screener.py --list
```

---

## 📦 Project Structure

*   `screener.py` — The main CLI agent application (orchestration, parsing, Groq API calling, UI rendering).
*   `database.py` — Database module handling connections and operations with Supabase.
*   `setup_db.py` — Diagnostic script to test connectivity and table structure.
*   `schema.sql` — PostgreSQL database schema for the Supabase `candidates` table.
*   `requirements.txt` — Python libraries needed.
*   `.gitignore` — Files and folders ignored by git.

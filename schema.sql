-- ============================================================
-- Candidate Screener Agent - Supabase Schema
-- Run this SQL in your Supabase SQL Editor
-- ============================================================

-- Drop existing table if it exists (clean slate)
DROP TABLE IF EXISTS candidates CASCADE;

-- Create the candidates table
CREATE TABLE candidates (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Candidate identity
    name            TEXT,
    email           TEXT,
    phone           TEXT,
    location        TEXT,

    -- Resume details
    filename        TEXT NOT NULL,
    years_experience NUMERIC(4,1),
    education_level TEXT,
    skills          TEXT[],

    -- AI screening results
    score           INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    grade           TEXT    NOT NULL,
    recommendation  TEXT    NOT NULL,
    strengths       TEXT[],
    weaknesses      TEXT[],
    summary         TEXT    NOT NULL,
    raw_resume_text TEXT
);

-- Enable Row Level Security (optional but good practice)
ALTER TABLE candidates ENABLE ROW LEVEL SECURITY;

-- Allow all operations (adjust to your needs)
CREATE POLICY "Allow all" ON candidates FOR ALL USING (true) WITH CHECK (true);

-- Useful index
CREATE INDEX idx_candidates_score ON candidates(score DESC);
CREATE INDEX idx_candidates_created ON candidates(created_at DESC);

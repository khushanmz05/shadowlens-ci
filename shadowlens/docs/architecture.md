# Architecture

## Overview

ShadowLens is a FastAPI-based application that analyses AI conversation
transcripts for privacy leaks, illegal or policy-violating requests, and
usage quality.

The application currently uses a plain HTML frontend, a FastAPI backend,
OpenRouter for classification, and SQLite for development storage.

```text
 Admin uploads transcript
          |
          v
    Frontend (HTML)
          |
          v
 FastAPI backend
 /api/transcripts
          |
          v
 Transcript parser
 (plain text / ChatGPT JSON)
          |
          v
 Classification engine
 backend/app/classify.py
          |
          +----------------------+
          |                      |
          v                      v
        Jev                 LLM Judge
 (OpenRouter)             (OpenRouter)
 Primary classifier        Fallback
          |
          v
 Structured classification
          |
          v
 Confidence decision
    /      |       \
   /       |        \
flagged  needs_review  cleared
          |
          v
       SQLite
          |
          v
    Frontend results
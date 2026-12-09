# 🤖 Autonomous AI Recruitment Agent

## Project Overview
An AI-powered recruitment application that automates initial resume screening, candidate skill matching, and interview question generation.

## Features
- Upload and analyze PDF resumes.
- Extract candidate details using Gemini.
- Match candidate skills with job requirements.
- Calculate matching percentages.
- Identify missing skills.
- Generate interview questions.
- Store recruitment data in MySQL.
- Display results using a Streamlit dashboard.

## Technology Stack
- Python
- LangGraph
- LangChain
- Gemini
- PyMuPDF
- Pydantic
- Streamlit
- MySQL

## How to Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

Configure your Gemini API key and MySQL credentials in a `.env` file before running.

## Note
Matching scores are decision-support signals. Final hiring decisions remain with recruiters.

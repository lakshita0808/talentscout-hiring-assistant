# TalentScout Hiring Assistant

**TalentScout** is a lightweight Streamlit-based hiring assistant that performs an initial candidate screening, collects basic details (name, email, phone, years, location, tech stack) and runs a short technical question flow using an LLM.

---

## 🔧 Features

- Conversational data collection for candidate details
- LLM-driven technical question generation (OpenAI)
- Input parsing and validation for key fields (email, phone, years, tech stack)
- Unit tests to validate parsing and flows

---

## 🚀 Quickstart

### Prerequisites

- Python 3.11+ (this project was developed on Python 3.12)
- A working OpenAI API key with the environment variable `OPENAI_API_KEY` set

### Setup

1. Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Add environment variables in a `.env` file (example):

```env
OPENAI_API_KEY=sk-...
# OPTIONAL: other config variables
```

### Run the app

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

---

## ✅ Testing

Run the test suite:

```bash
PYTHONPATH=. pytest -q
```

The repo includes unit tests for parsing, question generation flow, and state transitions.

---

## 🛠 Project layout

- `app.py` — Streamlit UI and main web app
- `utils/llm_handler.py` — Core conversational logic, parsing, and LLM integration
- `tests/` — Pytest test cases
- `requirements.txt` — Python dependencies


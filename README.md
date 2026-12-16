# AI Smart Shopping Assistant

A CrewAI + Google Gemini shopping assistant with a Streamlit frontend.
It searches Amazon India and Flipkart (via DuckDuckGo), recommends three
products within your budget, compares them and names the best value.

> Prices shown in the app are AI estimates based on web search results.
> They are not live prices and do not confirm availability.

## Project structure

```
crew.ai/
├── app.py               Streamlit frontend (run this)
├── helpers.py           Reads the AI response (table, prices, best value) and builds reports
├── main.py              CrewAI + Gemini backend (run_shopping_assistant)
├── search_products.py   DuckDuckGo product search
├── requirements.txt
├── .env                 Your Gemini key (you create this, never commit it)
├── .env.example         Template for .env
├── .gitignore
├── .streamlit/config.toml   Theme
└── assets/
```

## Setup (Windows PowerShell)

```powershell
cd path\to\crew.ai
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks the activate script, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Create a file named `.env` in the project folder:

```
GEMINI_API_KEY=your_real_key_here
```

## Run the web app

```powershell
streamlit run app.py
```

It opens at http://localhost:8501.

## Run the original terminal version (still works)

```powershell
python main.py
```

## Features

- Smart Shopping: request, budget, style, category and occasion
- Product Comparison with the best-value pick highlighted
- Wishlist (save recommendations and search results)
- Budget Dashboard with Plotly charts
- Shopping History (current session)
- CSV and Markdown report download

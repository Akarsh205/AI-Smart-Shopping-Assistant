"""
helpers.py - parsing and report utilities for the Streamlit frontend.

The CrewAI backend returns free text (markdown). These helpers read that text
and pull out the comparison table, the estimated prices and the best-value
pick, so the frontend can build cards, charts and reports from it.

Nothing here invents data: if something cannot be found in the AI response,
the value is simply left empty (None / "").
"""

import re
from urllib.parse import quote_plus

import pandas as pd

_MD_LINK = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")
_URL = re.compile(r"https?://[^\s)\]>|]+")
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_SEPARATOR_CELL = re.compile(r":?-{2,}:?")


# --------------------------------------------------------------------------
# Text cleaning
# --------------------------------------------------------------------------
def clean_text(text):
    """Remove markdown decoration (**bold**, `code`, [text](url), <br>)."""
    if not text:
        return ""
    text = _MD_LINK.sub(r"\1", text)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"[*`]", "", text)
    return text.strip()


def result_to_text(result):
    """CrewAI returns a CrewOutput object. Get the plain text out of it."""
    raw = getattr(result, "raw", None)
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    return str(result).strip()


# --------------------------------------------------------------------------
# Markdown table parsing
# --------------------------------------------------------------------------
def _split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [cell.strip() for cell in line.split("|")]


def _find_table_blocks(raw):
    blocks, current = [], []
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("|") and stripped.count("|") >= 2:
            current.append(stripped)
        else:
            if len(current) >= 3:
                blocks.append(current)
            current = []
    if len(current) >= 3:
        blocks.append(current)
    return blocks


def parse_markdown_table(raw):
    """Return (headers, rows) of the best comparison table, or None."""
    candidates = []
    for block in _find_table_blocks(raw):
        rows = [_split_row(line) for line in block]
        header, separator, body = rows[0], rows[1], rows[2:]
        # Second line of a markdown table must be like |---|---|
        if not all(_SEPARATOR_CELL.fullmatch(c.replace(" ", "")) for c in separator if c):
            continue
        width = len(header)
        fixed = [(r + [""] * width)[:width] for r in body]
        if fixed:
            candidates.append((header, fixed))

    if not candidates:
        return None

    # Prefer the table that has a price column (that is the comparison table).
    for header, rows in candidates:
        if any("price" in clean_text(h).lower() for h in header):
            return header, rows
    return candidates[0]


# --------------------------------------------------------------------------
# Price handling
# --------------------------------------------------------------------------
def extract_price(text):
    """
    Turn text such as 'Approx. Rs. 12,999' or '₹1,000 - ₹1,500' into a number.
    Ranges become their midpoint. Returns None if no price is found.
    """
    if not text:
        return None
    numbers = []
    for match in _NUMBER.findall(text.replace("₹", " ")):
        try:
            value = float(match.replace(",", ""))
        except ValueError:
            continue
        if value >= 10:  # ignore things like "4.5 stars"
            numbers.append(value)
    if not numbers:
        return None
    if len(numbers) >= 2 and re.search(r"(-|–|—|\bto\b)", text):
        return round((numbers[0] + numbers[1]) / 2, 2)
    return numbers[0]


def format_inr(value):
    if value is None:
        return "Not available"
    return f"₹{value:,.0f}"


# --------------------------------------------------------------------------
# Recommendations
# --------------------------------------------------------------------------
def _name_aliases(name):
    """Different ways the AI may refer to the same product in its text."""
    base = clean_text(name)
    aliases = {base.lower()}
    stripped = re.sub(r"^(option|product)\s*[a-c0-9]*\s*[:.\-–—]\s*", "", base, flags=re.I)
    aliases.add(stripped.lower())
    aliases.add(re.split(r"\s*\(", stripped)[0].strip().lower())
    for part in re.split(r"\s*[:–—]\s*", stripped):
        if len(part) >= 6:
            aliases.add(part.strip().lower())
    return {a for a in aliases if len(a) >= 4}


def search_name(name):
    """A clean product name for building store search links."""
    stripped = re.sub(r"^(option|product)\s*[a-c0-9]*\s*[:.\-–—]\s*", "", clean_text(name), flags=re.I)
    return re.split(r"\s*\(", stripped)[0].strip() or clean_text(name)


def store_search_links(name):
    """
    Search links for the two stores. These open a store *search* for the
    product name. They are not product pages and say nothing about price or
    availability.
    """
    query = quote_plus(search_name(name))
    return {
        "Amazon India": f"https://www.amazon.in/s?k={query}",
        "Flipkart": f"https://www.flipkart.com/search?q={query}",
    }


def _match_source_link(row_text, sources):
    """Accept a link from the AI only if it really came from the search results."""
    source_links = [s["link"] for s in sources]
    for url in _URL.findall(row_text):
        url = url.rstrip(".,;")
        for link in source_links:
            if url == link or url.startswith(link) or link.startswith(url):
                return link
    return None


def build_recommendations(raw, sources):
    """Read the AI comparison table into a list of recommendation dicts."""
    parsed = parse_markdown_table(raw)
    if not parsed:
        return []

    headers, rows = parsed
    clean_headers = [clean_text(h) or f"Column {i + 1}" for i, h in enumerate(headers)]
    lowered = [h.lower() for h in clean_headers]

    def find(*keys):
        for i, h in enumerate(lowered):
            if any(k in h for k in keys):
                return i
        return None

    i_name = find("product", "option", "name")
    i_name = 0 if i_name is None else i_name
    i_price = find("price")
    i_features = find("feature")
    i_value = find("value")

    recommendations = []
    for row in rows:
        name = clean_text(row[i_name])
        if not name:
            continue
        price_text = clean_text(row[i_price]) if i_price is not None else ""
        recommendations.append({
            "name": name,
            "price_text": price_text,
            "price": extract_price(price_text),
            "features": clean_text(row[i_features]) if i_features is not None else "",
            "value": clean_text(row[i_value]) if i_value is not None else "",
            "link": _match_source_link(" ".join(row), sources),
            "cells": {h: clean_text(c) for h, c in zip(clean_headers, row)},
        })
    return recommendations


def detect_best_value(raw, recommendations):
    """
    Find which recommendation the AI called the best value.
    Looks at the text right after phrases like "best value".
    Returns the index in `recommendations`, or None if it cannot tell.
    """
    if not recommendations:
        return None
    text = clean_text(raw).lower()
    aliases = [_name_aliases(r["name"]) for r in recommendations]

    for match in re.finditer(r"best[\s\-]*value", text):
        window = text[match.end(): match.end() + 450]
        best_index, best_pos = None, None
        for i, names in enumerate(aliases):
            for alias in names:
                pos = window.find(alias)
                if pos != -1 and (best_pos is None or pos < best_pos):
                    best_index, best_pos = i, pos
        if best_index is not None:
            return best_index
    return None


def extract_final_recommendation(raw):
    """Return the text under 'Final Recommendation', or None."""
    matches = list(re.finditer(
        r"final\s+(?:recommendation|verdict|choice)\b[:\s\-*#]*([^\n]*)\n?(.*)",
        raw, flags=re.I | re.S))
    if not matches:
        return None
    first, rest = matches[-1].group(1).strip(), matches[-1].group(2).strip()
    text = (first + "\n\n" + rest).strip()
    return text or None


# --------------------------------------------------------------------------
# Budget
# --------------------------------------------------------------------------
def budget_summary(items, budget):
    """items: list of {'name', 'price'}. Returns totals and a status."""
    total = sum(i["price"] for i in items if i.get("price") is not None)
    remaining = budget - total
    utilisation = (total / budget * 100) if budget > 0 else 0.0
    if utilisation > 100:
        status, level = "Over budget", "over"
    elif utilisation >= 85:
        status, level = "Close to the limit", "close"
    else:
        status, level = "Within budget", "ok"
    return {"total": total, "remaining": remaining, "utilisation": utilisation,
            "status": status, "level": level}


# --------------------------------------------------------------------------
# Reports
# --------------------------------------------------------------------------
REPORT_COLUMNS = [
    "Search date", "Shopping request", "Category", "Occasion", "Budget (INR)",
    "Preferred style", "Product option", "Estimated price (INR, AI estimate)",
    "Estimated price (as written by AI)", "Features", "Value for money",
    "Best value pick", "Final recommendation", "Source links from search",
]


def record_to_rows(record):
    sources = "; ".join(s["link"] for s in record.get("sources", []))
    final = clean_text(record.get("final_text") or "")
    base = {
        "Search date": record["timestamp"],
        "Shopping request": record["request"],
        "Category": record["category"],
        "Occasion": record["occasion"],
        "Budget (INR)": record["budget"],
        "Preferred style": record["style"],
        "Final recommendation": final,
        "Source links from search": sources,
    }
    rows = []
    recs = record.get("recs", [])
    if not recs:
        row = dict(base)
        row["Product option"] = "(see full AI response)"
        row["Features"] = clean_text(record.get("raw", ""))
        rows.append(row)
        return rows
    for i, rec in enumerate(recs):
        row = dict(base)
        row.update({
            "Product option": rec["name"],
            "Estimated price (INR, AI estimate)": rec["price"],
            "Estimated price (as written by AI)": rec["price_text"],
            "Features": rec["features"],
            "Value for money": rec["value"],
            "Best value pick": "Yes" if record.get("best_idx") == i else "",
        })
        rows.append(row)
    return rows


def records_to_dataframe(records):
    rows = []
    for record in records:
        rows.extend(record_to_rows(record))
    return pd.DataFrame(rows, columns=REPORT_COLUMNS)


def dataframe_to_csv_bytes(df):
    # utf-8-sig so Excel shows the rupee symbol correctly
    return df.to_csv(index=False).encode("utf-8-sig")

"""
AI Smart Shopping Assistant - Streamlit frontend.

Keep this file in the same folder as:
    main.py
    search_products.py
    helpers.py
    .env

Run:
    python -m streamlit run app.py
"""

import inspect
import os
import uuid
from datetime import datetime
from pathlib import Path
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

import helpers as H
from search_products import search_products

# Load the .env file from this app.py folder.
load_dotenv(Path(__file__).resolve().parent / ".env")

st.set_page_config(
    page_title="AI Smart Shopping Assistant",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------- Styling -------------------------------------

TEAL = "#0F6B63"
DARK = "#0A4A45"
GOLD = "#F2A33A"
RED = "#C8452F"
GREEN = "#1E8E5A"
INK = "#14272B"

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Outfit:wght@500;600;700&display=swap');
    html, body, [class*="st-"] {font-family:'DM Sans',sans-serif;}
    h1,h2,h3 {font-family:'Outfit',sans-serif;color:#14272B;}
    .block-container {max-width:1180px;padding-top:2rem;padding-bottom:4rem;}
    [data-testid="stSidebar"] {background:#0A4A45;}
    [data-testid="stSidebar"] * {color:#E9F3F1;}
    .hero {background:#0F6B63;color:white;padding:2rem 2.2rem;border-radius:20px;margin-bottom:1.2rem;}
    .hero h1 {color:white!important;margin:0 0 .4rem 0;}
    .hero p {color:#D6EBE7;margin:0;max-width:680px;}
    .stat {background:white;border:1px solid #DCE5E2;border-radius:14px;padding:1rem;height:100%;}
    .stat .label {font-size:.85rem;color:#5E7276;}
    .stat .value {font-size:1.7rem;font-weight:700;color:#14272B;}
    .stat .sub {font-size:.78rem;color:#5E7276;}
    .tile {background:white;border:1px solid #DCE5E2;border-left:4px solid #0F6B63;border-radius:12px;padding:1rem;height:100%;}
    .notice {background:#EAF3F1;border-radius:10px;padding:.8rem 1rem;color:#24474A;margin:.5rem 0 1rem;}
    .winner {background:#FFF6E4;border:1px solid #F2D49B;border-radius:14px;padding:1rem;margin-bottom:1rem;}
    .p-name {font-size:1.1rem;font-weight:700;color:#14272B;}
    .p-price {font-size:1.4rem;font-weight:700;color:#0F6B63;}
    .muted {font-size:.82rem;color:#5E7276;}
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------- State ---------------------------------------

PAGES = [
    "Home", "Smart Shopping", "Product Comparison", "Wishlist",
    "Budget Dashboard", "Shopping History", "Download Report",
]
ICONS = {
    "Home": "🏠", "Smart Shopping": "🛒", "Product Comparison": "⚖️",
    "Wishlist": "❤️", "Budget Dashboard": "📊",
    "Shopping History": "🕘", "Download Report": "⬇️",
}


def init_state():
    defaults = {
        "page": "Home",
        "history": [],
        "wishlist": [],
        "current": None,
        "last_budget": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


init_state()


def go_to(page):
    st.session_state.page = page


# ---------------------------- Backend -------------------------------------

@st.cache_resource(show_spinner=False)
def get_backend():
    """Import the AI backend only when needed, so the UI can still load."""
    try:
        import main
        return main, None
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def backend_error_message(error):
    msg = str(error).lower()
    if any(word in msg for word in ("api key", "api_key", "401", "403", "unauthenticated")):
        return "Gemini rejected the API key. Check GEMINI_API_KEY in your .env file."
    if any(word in msg for word in ("429", "quota", "rate limit", "resource_exhausted")):
        return "Gemini quota or rate limit reached. Wait a little and try again."
    if any(word in msg for word in ("timeout", "connection", "network", "ssl")):
        return "Could not connect to Gemini. Check your internet connection."
    return f"The AI request failed: {type(error).__name__}: {error}"


# ---------------------------- UI helpers ----------------------------------

def stat_card(label, value, note=""):
    st.markdown(
        f'<div class="stat"><div class="label">{escape(str(label))}</div>'
        f'<div class="value">{escape(str(value))}</div>'
        f'<div class="sub">{escape(str(note))}</div></div>',
        unsafe_allow_html=True,
    )


def header(title, subtitle):
    st.title(title)
    st.caption(subtitle)


def price_notice():
    st.markdown(
        '<div class="notice"><b>Price note:</b> prices are AI-generated estimates '
        'from search snippets. They are not verified live prices or stock information. '
        'Check the retailer page before purchasing.</div>',
        unsafe_allow_html=True,
    )


def format_price(value):
    return H.format_inr(value) if value is not None else "Price not available"


def add_to_wishlist(item):
    for saved in st.session_state.wishlist:
        if (saved.get("name", "").lower() == item.get("name", "").lower()
                and (saved.get("link") or "") == (item.get("link") or "")):
            st.toast("Already saved in your wishlist.")
            return
    item = dict(item)
    item["id"] = uuid.uuid4().hex[:8]
    item["saved_at"] = datetime.now().strftime("%d %b %Y, %I:%M %p")
    item.setdefault("price", None)
    item.setdefault("price_text", "")
    item.setdefault("link", "")
    item.setdefault("store_links", {})
    item.setdefault("query", "")
    item.setdefault("kind", "Product")
    st.session_state.wishlist.append(item)
    st.toast("Added to wishlist.")


def remove_wishlist(item_id):
    st.session_state.wishlist = [
        item for item in st.session_state.wishlist if item["id"] != item_id
    ]


def clear_wishlist():
    st.session_state.wishlist = []


def open_history_record(record_id, page):
    for record in st.session_state.history:
        if record["id"] == record_id:
            st.session_state.current = record
            break
    st.session_state.page = page


def price_chart(items, budget=None, selected=None):
    priced = [(i, x) for i, x in enumerate(items) if x.get("price") is not None]
    if not priced:
        return None
    names = [x["name"][:25] + ("…" if len(x["name"]) > 25 else "") for _, x in priced]
    values = [x["price"] for _, x in priced]
    colors = []
    for original_index, item in priced:
        if budget and item["price"] > budget:
            colors.append(RED)
        elif selected is not None and original_index not in selected:
            colors.append("#B8C9C6")
        else:
            colors.append(TEAL)
    fig = go.Figure(go.Bar(
        x=names, y=values, marker_color=colors,
        text=[f"₹{v:,.0f}" for v in values], textposition="outside",
        hovertemplate="%{x}<br>₹%{y:,.0f} (estimate)<extra></extra>",
    ))
    if budget:
        fig.add_hline(y=budget, line_dash="dash", line_color=GOLD,
                      annotation_text=f"Budget ₹{budget:,.0f}")
    fig.update_layout(
        height=350, margin=dict(l=10, r=10, t=35, b=10),
        yaxis_title="Estimated price (INR)",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="white",
        font=dict(color=INK),
    )
    return fig


def budget_gauge(percent):
    colour = GREEN if percent < 85 else (GOLD if percent <= 100 else RED)
    maximum = max(120, percent * 1.1)
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=percent,
        number={"suffix": "%", "valueformat": ".0f"},
        title={"text": "Budget used"},
        gauge={
            "axis": {"range": [0, maximum], "ticksuffix": "%"},
            "bar": {"color": colour},
            "steps": [
                {"range": [0, 85], "color": "#E3F4EC"},
                {"range": [85, 100], "color": "#FCEFD2"},
                {"range": [100, maximum], "color": "#F8DDD7"},
            ],
            "threshold": {"line": {"color": INK, "width": 3},
                          "thickness": 0.8, "value": 100},
        },
    ))
    fig.update_layout(height=290, margin=dict(l=15, r=15, t=45, b=5))
    return fig


def render_sidebar():
    backend, error = get_backend()
    with st.sidebar:
        st.markdown(
            "<div style='font-size:1.35rem;font-weight:700'>AI Smart Shopping Assistant"
            "<div style='font-size:.8rem;font-weight:400;opacity:.8'>Budget-aware product picks</div></div>",
            unsafe_allow_html=True,
        )
        st.radio(
            "Navigation", PAGES, key="page",
            format_func=lambda page: f"{ICONS[page]}  {page}",
            label_visibility="collapsed",
        )
        st.divider()
        st.markdown(
            f"**Searches this session:** {len(st.session_state.history)}  \n"
            f"**Saved products:** {len(st.session_state.wishlist)}  \n"
            f"**Last budget:** {format_price(st.session_state.last_budget) if st.session_state.last_budget else '—'}"
        )
        st.divider()
        if error:
            st.warning("AI backend not ready")
            st.caption(error)
            if st.button("Retry loading backend"):
                get_backend.clear()
                st.rerun()
        else:
            st.success("AI backend ready")
        st.caption("API key status: " + ("found" if os.getenv("GEMINI_API_KEY") else "not found"))
        st.caption("Search history and wishlist last for this browser session.")


# ---------------------------- Home ----------------------------------------

def page_home():
    st.markdown(
        '<div class="hero"><h1>AI Smart Shopping Assistant</h1>'
        '<p>Describe what you need, set your budget and style, search product pages, '
        'and get AI-supported recommendations.</p></div>',
        unsafe_allow_html=True,
    )
    budget = st.session_state.last_budget
    cols = st.columns(4)
    with cols[0]:
        stat_card("Searches performed", len(st.session_state.history), "This session")
    with cols[1]:
        stat_card("Saved products", len(st.session_state.wishlist), "Wishlist")
    with cols[2]:
        stat_card("Last budget", f"₹{budget:,.0f}" if budget else "Not set", "INR")
    with cols[3]:
        stat_card("Search source", "DuckDuckGo", "Web search results")
    st.write("")
    st.button("Start shopping", type="primary", on_click=go_to, args=("Smart Shopping",))
    st.subheader("Project features")
    features = [
        ("Smart Shopping", "Search products using a request, budget, style and purpose."),
        ("AI Recommendations", "CrewAI and Gemini analyse the retrieved search results."),
        ("Product Comparison", "Compare extracted options and estimated prices."),
        ("Wishlist", "Save useful product pages during the session."),
        ("Budget Dashboard", "Estimate totals and compare them with a budget."),
        ("Shopping History & Reports", "Reopen searches and export CSV or Markdown reports."),
    ]
    cols = st.columns(3)
    for i, (name, description) in enumerate(features):
        with cols[i % 3]:
            st.markdown(
                f'<div class="tile"><b>{escape(name)}</b><p>{escape(description)}</p></div>',
                unsafe_allow_html=True,
            )


# ---------------------------- Search workflow -----------------------------

STYLE_OPTIONS = [
    "Casual", "Formal", "Sporty", "Minimalist", "Trendy", "Premium",
    "Budget-friendly", "Traditional", "No preference",
]
CATEGORY_OPTIONS = [
    "Any", "Electronics", "Fashion & Apparel", "Footwear", "Home & Kitchen",
    "Beauty & Personal Care", "Sports & Fitness", "Books & Stationery",
    "Toys & Kids", "Other",
]
OCCASION_OPTIONS = [
    "Everyday use", "Work / Office", "College / Study", "Party / Festival",
    "Wedding", "Travel", "Gift", "Fitness / Sports", "Other",
]


def run_search(item, budget, style, category, occasion):
    """Search, show sources, call CrewAI, then save the complete result."""

    query = item if category == "Any" else f"{item} {category}"
    request_text = (
        f"{item} (category: {category}; occasion/purpose: {occasion})"
    )

    # First search and visibly render the actual results.
    with st.status("Searching the web for product pages...", expanded=True) as status:
        try:
            sources = search_products(query)
        except Exception as exc:
            status.update(label="Product search failed", state="error")
            st.error(f"Search error: {type(exc).__name__}: {exc}")
            return False

        if not sources:
            status.update(label="No search results", state="error")
            st.warning(
                "No product pages were returned. Try a shorter or broader search "
                "term, or retry when the search service is available."
            )
            return False

        status.update(
            label=f"Found {len(sources)} product search results",
            state="complete",
        )

        st.markdown("**Products found:**")
        for index, product in enumerate(sources, start=1):
            title = product.get("title") or "Product page"
            link = product.get("link") or ""
            st.markdown(f"{index}. [{title}]({link})" if link else f"{index}. {title}")

        # Pass exactly the same results to the AI backend.
        status.update(
            label="Sending search results to the AI assistant...",
            state="running",
        )
        backend, import_error = get_backend()
        if import_error:
            status.update(label="AI backend could not load", state="error")
            st.error(import_error)
            st.info(
                "Check the Gemini provider installation and GEMINI_API_KEY in "
                "the .env file beside app.py."
            )
            return False

        try:
            kwargs = dict(shopping_request=request_text, budget=budget, style=style)
            # Pass the search results only if this version of main.py accepts them.
            if "search_results" in inspect.signature(backend.run_shopping_assistant).parameters:
                kwargs["search_results"] = sources
            result = backend.run_shopping_assistant(**kwargs)
        except Exception as exc:
            status.update(label="AI recommendation failed", state="error")
            st.error(backend_error_message(exc))
            with st.expander("Technical details"):
                st.code(f"{type(exc).__name__}: {exc}")
            return False

        text = H.result_to_text(result)
        if not text:
            status.update(label="AI returned an empty response", state="error")
            st.warning("Search results were found, but the AI response was empty.")
            return False

        status.update(label="AI recommendations are ready", state="complete",
                      expanded=False)

    recommendations = H.build_recommendations(text, sources)
    record = {
        "id": uuid.uuid4().hex[:8],
        "timestamp": datetime.now().strftime("%d %b %Y, %I:%M %p"),
        "request": item,
        "query": query,
        "category": category,
        "occasion": occasion,
        "budget": int(budget),
        "style": style,
        "sources": sources,
        "raw": text,
        "recs": recommendations,
        "best_idx": H.detect_best_value(text, recommendations),
        "final_text": H.extract_final_recommendation(text),
    }
    st.session_state.history.insert(0, record)
    st.session_state.current = record
    st.session_state.last_budget = int(budget)
    return True


def product_card(rec, index, record, is_best):
    with st.container(border=True):
        if is_best:
            st.markdown("🏆 **Best value pick**")
        st.markdown(f'<div class="p-name">{escape(rec.get("name", "Product"))}</div>',
                    unsafe_allow_html=True)
        price = rec.get("price")
        if price is not None:
            st.markdown(f'<div class="p-price">≈ {H.format_inr(price)}</div>',
                        unsafe_allow_html=True)
            st.caption("AI estimate, not a verified live price")
        else:
            st.caption("Price not available in the search data")
        if rec.get("features"):
            st.markdown("**Features**")
            st.write(rec["features"])
        if rec.get("value"):
            st.markdown("**Value for money**")
            st.write(rec["value"])
        if record["budget"] and price is not None and price > record["budget"]:
            st.warning("This estimate is above your budget.")

        links = H.store_search_links(rec.get("name", ""))
        for store, url in links.items():
            st.link_button(f"Search on {store}", url, width="stretch")
        if rec.get("link"):
            st.link_button("Open source page", rec["link"], width="stretch")

        st.button(
            "❤️ Save to wishlist",
            key=f"save_rec_{record['id']}_{index}",
            on_click=add_to_wishlist,
            args=({
                "kind": "AI recommendation",
                "name": rec.get("name", "Product"),
                "price": price,
                "price_text": rec.get("price_text", ""),
                "link": rec.get("link", ""),
                "store_links": links,
                "query": record["request"],
            },),
            width="stretch",
        )


def render_results(record):
    st.divider()
    st.subheader(f"Results for: {record['request']}")
    st.caption(
        f"{record['timestamp']} · Budget ₹{record['budget']:,.0f} · "
        f"Style: {record['style']} · {record['category']} · {record['occasion']}"
    )
    price_notice()

    tab_ai, tab_search = st.tabs([
        "✨ AI recommendations",
        f"🔎 Search results ({len(record['sources'])})",
    ])

    with tab_ai:
        recs = record["recs"]
        if not recs:
            st.warning("The AI response could not be parsed into comparison cards.")
            st.markdown(record["raw"])
        else:
            if len(recs) < 3:
                st.info(f"The AI returned {len(recs)} option(s), rather than three.")
            for start in range(0, len(recs), 3):
                chunk = recs[start:start + 3]
                columns = st.columns(len(chunk))
                for offset, (column, rec) in enumerate(zip(columns, chunk)):
                    with column:
                        index = start + offset
                        product_card(rec, index, record, record["best_idx"] == index)
            with st.expander("Read full AI response"):
                st.markdown(record["raw"])
            st.button("Open product comparison", type="primary",
                      on_click=go_to, args=("Product Comparison",))

    with tab_search:
        st.caption("These are web search results, not confirmed product listings or live prices.")
        for i, source in enumerate(record["sources"]):
            title = source.get("title") or "Product page"
            link = source.get("link") or ""
            description = source.get("description") or ""
            with st.container(border=True):
                st.markdown(f"**{i + 1}. {escape(title)}**")
                if description:
                    st.write(description)
                if link.startswith(("https://", "http://")):
                    st.link_button("Open page ↗", link)
                st.button(
                    "Save",
                    key=f"save_result_{record['id']}_{i}",
                    on_click=add_to_wishlist,
                    args=({
                        "kind": "Search result", "name": title,
                        "price": None, "price_text": "", "link": link,
                        "store_links": {}, "query": record["request"],
                    },),
                )


def page_shopping():
    header(
        "Smart Shopping",
        "Describe what you need. The app searches product pages and asks the AI for recommendations.",
    )
    with st.form("shopping_form"):
        item = st.text_input(
            "What would you like to shop for?",
            placeholder="e.g. wireless earbuds for college",
        )
        c1, c2 = st.columns(2)
        budget = c1.number_input(
            "Your budget (INR)", min_value=0, value=5000, step=500
        )
        style = c2.selectbox("Preferred style", STYLE_OPTIONS)
        c3, c4 = st.columns(2)
        category = c3.selectbox("Product category", CATEGORY_OPTIONS)
        occasion = c4.selectbox("Occasion or purpose", OCCASION_OPTIONS)
        submitted = st.form_submit_button("🔎 Search products", type="primary")

    if submitted:
        item = item.strip()
        if len(item) < 3:
            st.error("Please enter at least 3 characters describing the product.")
        elif budget <= 0:
            st.error("Please enter a budget greater than ₹0.")
        else:
            success = run_search(item, int(budget), style, category, occasion)
            if success:
                st.rerun()

    if st.session_state.current:
        render_results(st.session_state.current)


# ---------------------------- Comparison ----------------------------------

def page_comparison():
    header("Product Comparison", "Compare AI recommendations and estimated prices.")
    record = st.session_state.current
    if not record:
        st.info("Run a shopping search first.")
        st.button("Go to Smart Shopping", on_click=go_to, args=("Smart Shopping",))
        return
    recs = record["recs"]
    if not recs:
        st.warning("No structured recommendations are available.")
        st.markdown(record["raw"])
        return

    price_notice()
    best_idx = record.get("best_idx")
    if best_idx is not None and 0 <= best_idx < len(recs):
        best = recs[best_idx]
        st.markdown(
            f'<div class="winner"><b>🏆 Best value: {escape(best["name"])}</b><br>'
            f'{format_price(best.get("price"))}</div>',
            unsafe_allow_html=True,
        )

    comparison_rows = []
    for rec in recs:
        row = dict(rec.get("cells", {}))
        if not row:
            row = {
                "Product": rec.get("name", ""),
                "Estimated price": format_price(rec.get("price")),
                "Features": rec.get("features", ""),
                "Value for money": rec.get("value", ""),
            }
        comparison_rows.append(row)
    st.dataframe(pd.DataFrame(comparison_rows), width="stretch", hide_index=True)

    chart_items = [
        {"name": r.get("name", "Product"), "price": r.get("price")}
        for r in recs
    ]
    fig = price_chart(chart_items, budget=record["budget"])
    if fig:
        st.subheader("Estimated prices against your budget")
        st.plotly_chart(fig)
    if record.get("final_text"):
        st.subheader("Final recommendation")
        st.write(record["final_text"])
    with st.expander("Full AI response"):
        st.markdown(record["raw"])


# ---------------------------- Wishlist ------------------------------------

def page_wishlist():
    header("Wishlist", "Products saved during this browser session.")
    wishlist = st.session_state.wishlist
    if not wishlist:
        st.info("Your wishlist is empty. Save a product from Smart Shopping.")
        return

    priced = [x["price"] for x in wishlist if x.get("price") is not None]
    c1, c2 = st.columns(2)
    with c1:
        stat_card("Saved products", len(wishlist))
    with c2:
        stat_card("Estimated total", H.format_inr(sum(priced)) if priced else "—",
                  "AI estimates only")
    price_notice()

    for item in wishlist:
        with st.container(border=True):
            c1, c2, c3 = st.columns([5, 2, 2])
            with c1:
                st.markdown(f"**{escape(item.get('name', 'Product'))}**")
                st.caption(f"{item.get('kind', 'Product')} · Saved {item.get('saved_at', '')}")
                if item.get("query"):
                    st.caption(f"Search: {item['query']}")
            with c2:
                st.write(format_price(item.get("price")))
            with c3:
                if item.get("link", "").startswith(("https://", "http://")):
                    st.link_button("Open page", item["link"], width="stretch")
                st.button(
                    "Remove",
                    key=f"remove_{item['id']}",
                    on_click=remove_wishlist,
                    args=(item["id"],),
                    width="stretch",
                )

    df = pd.DataFrame([{
        "Type": x.get("kind"),
        "Product": x.get("name"),
        "Estimated price INR": x.get("price"),
        "Link": x.get("link"),
        "Search": x.get("query"),
        "Saved at": x.get("saved_at"),
    } for x in wishlist])
    st.download_button(
        "Download wishlist CSV",
        H.dataframe_to_csv_bytes(df),
        file_name="wishlist.csv",
        mime="text/csv",
    )
    if st.button("Clear wishlist"):
        clear_wishlist()
        st.rerun()


# ---------------------------- Budget dashboard ---------------------------

def page_budget():
    header("Budget Dashboard", "Estimate selected product costs against a spending limit.")
    record = st.session_state.current
    wishlist = st.session_state.wishlist
    choices = []
    if record and record.get("recs"):
        choices.append("Latest recommendations")
    if wishlist:
        choices.append("My wishlist")
    if not choices:
        st.info("Search for products or save items first.")
        return

    source = st.radio("Analyse", choices, horizontal=True)
    if source == "Latest recommendations":
        items = [
            {"name": r.get("name", "Product"), "price": r.get("price")}
            for r in record["recs"]
        ]
        default_budget = int(record["budget"])
        best = record.get("best_idx")
        default_selected = (
            [best] if best is not None and best < len(items)
            and items[best]["price"] is not None else
            [i for i, x in enumerate(items) if x["price"] is not None][:1]
        )
        key = record["id"]
    else:
        items = [
            {"name": x.get("name", "Product"), "price": x.get("price")}
            for x in wishlist
        ]
        default_budget = int(st.session_state.last_budget or 5000)
        default_selected = [i for i, x in enumerate(items) if x["price"] is not None]
        key = f"wishlist_{len(wishlist)}"

    priced_indices = [i for i, x in enumerate(items) if x["price"] is not None]
    if not priced_indices:
        st.warning("No estimated prices are available for these products.")
        return

    col1, col2 = st.columns([1, 2])
    budget = col1.number_input(
        "Budget (INR)", min_value=1, value=max(default_budget, 1),
        step=500, key=f"budget_{key}",
    )
    selected = col2.multiselect(
        "Products to include", priced_indices, default=default_selected,
        format_func=lambda i: f"{items[i]['name']} — {H.format_inr(items[i]['price'])}",
        key=f"selected_{key}",
    )

    chosen = [items[i] for i in selected]
    total = sum(x["price"] for x in chosen)
    remaining = budget - total
    utilisation = (total / budget * 100) if budget else 0
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        stat_card("Budget", f"₹{budget:,.0f}")
    with m2:
        stat_card("Selected cost", f"₹{total:,.0f}")
    with m3:
        stat_card("Remaining", f"₹{remaining:,.0f}")
    with m4:
        stat_card("Budget used", f"{utilisation:.0f}%")

    if remaining < 0:
        st.error(f"Selected products exceed the budget by ₹{abs(remaining):,.0f}.")
    elif utilisation >= 85:
        st.warning("You are using most of your budget.")
    else:
        st.success("Your selected products are within budget.")

    left, right = st.columns([1, 1.5])
    with left:
        st.plotly_chart(budget_gauge(utilisation))
    with right:
        fig = price_chart(items, budget=budget, selected=set(selected))
        if fig:
            st.plotly_chart(fig)
    price_notice()


# ---------------------------- Shopping history ---------------------------

def page_history():
    header("Shopping History", "Searches saved during this browser session.")
    history = st.session_state.history
    if not history:
        st.info("No searches yet.")
        return
    df = pd.DataFrame([{
        "Date": r["timestamp"],
        "Request": r["request"],
        "Budget INR": r["budget"],
        "Style": r["style"],
        "Category": r["category"],
        "Occasion": r["occasion"],
        "Recommendations": len(r["recs"]),
    } for r in history])
    st.dataframe(df, width="stretch", hide_index=True)

    labels = {
        r["id"]: f"{r['timestamp']} — {r['request']}"
        for r in history
    }
    chosen = st.selectbox("Choose a previous search", list(labels), format_func=lambda x: labels[x])
    a, b = st.columns(2)
    a.button("Open results", type="primary", width="stretch",
             on_click=open_history_record, args=(chosen, "Smart Shopping"))
    if b.button("Clear history", width="stretch"):
        st.session_state.history = []
        st.session_state.current = None
        st.rerun()


# ---------------------------- Reports -------------------------------------

def markdown_report(record):
    sources_text = "\n".join(
        f"- {x.get('title', 'Product')}: {x.get('link', '')}"
        for x in record["sources"]
    )
    return (
        f"# Shopping report: {record['request']}\n\n"
        f"- Date: {record['timestamp']}\n"
        f"- Budget: INR {record['budget']:,.0f}\n"
        f"- Style: {record['style']}\n"
        f"- Category: {record['category']}\n"
        f"- Occasion: {record['occasion']}\n\n"
        "> Prices are AI estimates and are not verified live prices.\n\n"
        "## AI recommendations\n\n"
        f"{record['raw']}\n\n"
        "## Search results\n\n"
        f"{sources_text}\n"
    )


def page_report():
    header("Download Report", "Export a search as CSV or Markdown.")
    history = st.session_state.history
    if not history:
        st.info("Run a search before downloading a report.")
        return

    labels = {r["id"]: f"{r['timestamp']} — {r['request']}" for r in history}
    ids = list(labels)
    current = st.session_state.current
    default_index = ids.index(current["id"]) if current and current["id"] in ids else 0
    chosen = st.selectbox(
        "Select a search to export", ids, index=default_index,
        format_func=lambda x: labels[x],
    )
    record = next(r for r in history if r["id"] == chosen)

    df = H.records_to_dataframe([record])
    st.subheader("Report preview")
    st.dataframe(df, width="stretch", hide_index=True)
    price_notice()

    c1, c2, c3 = st.columns(3)
    c1.download_button(
        "Download this search CSV",
        H.dataframe_to_csv_bytes(df),
        file_name=f"shopping_report_{record['id']}.csv",
        mime="text/csv",
        width="stretch",
    )
    c2.download_button(
        "Download all searches CSV",
        H.dataframe_to_csv_bytes(H.records_to_dataframe(history)),
        file_name="shopping_report_all.csv",
        mime="text/csv",
        width="stretch",
    )
    c3.download_button(
        "Download Markdown report",
        markdown_report(record).encode("utf-8"),
        file_name=f"shopping_report_{record['id']}.md",
        mime="text/markdown",
        width="stretch",
    )


# ---------------------------- Router --------------------------------------

render_sidebar()

ROUTES = {
    "Home": page_home,
    "Smart Shopping": page_shopping,
    "Product Comparison": page_comparison,
    "Wishlist": page_wishlist,
    "Budget Dashboard": page_budget,
    "Shopping History": page_history,
    "Download Report": page_report,
}

ROUTES[st.session_state.page]()
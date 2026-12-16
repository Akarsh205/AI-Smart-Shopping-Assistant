
from ddgs import DDGS


def search_products(query, max_results=8):
    """
    Search DuckDuckGo for real product pages.
    Returns a list of dictionaries containing title, link and description.
    """

    if not query or not query.strip():
        return []

    search_queries = [
        f"{query} buy online India",
        f"{query} Amazon India",
        f"{query} Flipkart India",
    ]

    products = []
    seen_links = set()
    errors = []

    try:
        with DDGS() as ddgs:
            for search_query in search_queries:
                try:
                    results = ddgs.text(
                        search_query,
                        max_results=max_results,
                    )

                    for result in results or []:
                        title = result.get("title") or "Product page"
                        link = result.get("href") or ""
                        description = result.get("body") or ""

                        if not link.startswith(("https://", "http://")):
                            continue

                        if link in seen_links:
                            continue

                        seen_links.add(link)

                        products.append({
                            "title": title,
                            "link": link,
                            "description": description,
                        })

                        if len(products) >= max_results:
                            return products

                except Exception as error:
                    errors.append(str(error))

    except Exception as error:
        errors.append(str(error))

    if not products and errors:
        print("DuckDuckGo search errors:", errors)

    return products

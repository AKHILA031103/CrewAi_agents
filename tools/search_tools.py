import json

from crewai.tools import tool
from ddgs import DDGS


@tool("duckduckgo_search")
def duckduckgo_search(query: str, max_results: int = 5) -> str:
    """Search the web with DuckDuckGo. Returns titles, links and snippets."""
    try:
        return json.dumps(DDGS().text(query, max_results=min(max_results, 10)))
    except Exception as exc:
        return f"ERROR: search failed: {exc}"


@tool("duckduckgo_news")
def duckduckgo_news(query: str, max_results: int = 5) -> str:
    """Search recent news with DuckDuckGo."""
    try:
        return json.dumps(DDGS().news(query, max_results=min(max_results, 10)))
    except Exception as exc:
        return f"ERROR: news search failed: {exc}"

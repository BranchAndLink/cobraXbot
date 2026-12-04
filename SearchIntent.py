import re
import unicodedata
import requests


def wikisearch(query, lang="en", max_results=5, **kwargs):
    url = f"https://{lang}.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "format": "json",
        "srlimit": max_results,
    }
    headers = {"User-Agent": "SearchIntentDetector/1.0"}

    try:
        response = requests.get(
            url, params=params, headers=headers, timeout=10
        )
        data = response.json()
    except Exception as e:
        return [f"Error fetching Wikipedia results: {e}"]

    results = []
    for item in data.get("query", {}).get("search", []):
        title = item.get("title", "")
        snippet = item.get("snippet", "")
        clean_snippet = re.sub(r"<[^>]+>", "", snippet)
        results.append([title, clean_snippet])
    print(f"Wikipedia search for '{query}' returned {results}.")
    return results


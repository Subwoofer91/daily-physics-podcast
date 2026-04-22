import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
import logging

logger = logging.getLogger(__name__)

def fetch_arxiv(categories: list[str], max_per_category: int) -> list[dict]:
    """
    Fetch papers from arXiv API for given categories.

    Args:
        categories: A list of arXiv category strings (e.g., ["hep-ph"]).
        max_per_category: The maximum number of results to fetch per category.

    Returns:
        A list of dictionaries, each containing: title, summary, authors, published, arxiv_id, url.
        Only papers published within the last 24 hours are returned.
    """
    base_url = "http://export.arxiv.org/api/query"
    results = []

    now = datetime.now(timezone.utc)
    twenty_four_hours_ago = now - timedelta(hours=24)

    for category in categories:
        query = f"cat:{category}"
        params = {
            "search_query": query,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": max_per_category
        }

        try:
            response = requests.get(base_url, params=params, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
            if response.status_code != 200:
                logger.error(f"Failed to fetch arXiv data for {category}: HTTP {response.status_code}")
                continue

            xml_data = response.content

            if not xml_data:
                logger.warning(f"Empty response from arXiv API for category: {category}")
                continue

            root = ET.fromstring(xml_data)

            ns = {'atom': 'http://www.w3.org/2005/Atom'}

            for entry in root.findall('atom:entry', ns):
                published_str = entry.find('atom:published', ns).text
                if not published_str:
                    continue

                try:
                    # arXiv returns format like "2024-04-20T18:00:00Z"
                    published = datetime.strptime(published_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                except ValueError as e:
                    logger.error(f"Error parsing date {published_str}: {e}")
                    continue

                if published >= twenty_four_hours_ago:
                    title = entry.find('atom:title', ns).text.replace('\n', ' ').strip()
                    summary = entry.find('atom:summary', ns).text.replace('\n', ' ').strip()

                    authors = []
                    for author in entry.findall('atom:author', ns):
                        authors.append(author.find('atom:name', ns).text)

                    entry_id = entry.find('atom:id', ns).text
                    arxiv_id = entry_id.split('/abs/')[-1]

                    link = entry.find('atom:link[@rel="alternate"]', ns)
                    if link is not None:
                         url = link.get('href')
                    else:
                         url = entry_id

                    results.append({
                        "title": title,
                        "summary": summary,
                        "authors": authors,
                        "published": published,
                        "arxiv_id": arxiv_id,
                        "url": url
                    })

        except Exception as e:
            logger.error(f"Exception occurred while fetching arXiv data for {category}: {e}")

    return results
import feedparser
from datetime import datetime, timezone, timedelta
import calendar
import logging

logger = logging.getLogger(__name__)

def fetch_rss(feed_urls: list[str]) -> list[dict]:
    """
    Fetch and parse RSS feeds.

    Args:
        feed_urls: A list of RSS feed URLs.

    Returns:
        A list of dictionaries, each containing: title, summary, published, url, source.
        Only items published within the last 24 hours are returned.
    """
    results = []
    now = datetime.now(timezone.utc)
    twenty_four_hours_ago = now - timedelta(hours=24)

    for url in feed_urls:
        try:
            feed = feedparser.parse(url)

            if feed.bozo and feed.bozo_exception:
                logger.error(f"Error parsing feed {url}: {feed.bozo_exception}")
                # Sometimes bozo is set but we still get entries, so we don't return early here

            source_title = feed.feed.get('title', url)

            for entry in feed.entries:
                # Get the publication date
                published_parsed = entry.get('published_parsed') or entry.get('updated_parsed')
                if not published_parsed:
                    continue

                # Convert struct_time to datetime aware object
                try:
                    published = datetime.fromtimestamp(calendar.timegm(published_parsed), timezone.utc)
                except Exception as e:
                     logger.error(f"Error converting date for entry {entry.get('title')}: {e}")
                     continue

                if published >= twenty_four_hours_ago:
                    title = entry.get('title', '').strip()
                    # Some feeds put the main text in 'content' instead of 'summary'
                    summary = ''
                    if hasattr(entry, 'summary'):
                         summary = entry.summary
                    elif hasattr(entry, 'content') and len(entry.content) > 0:
                         # Depending on feedparser version, content might be a list of dicts or FeedParserDicts
                         content_item = entry.content[0]
                         if isinstance(content_item, dict) and 'value' in content_item:
                             summary = content_item['value']
                         elif hasattr(content_item, 'value'):
                             summary = content_item.value

                    summary = summary.replace('\n', ' ').strip()

                    item_url = entry.get('link', '')

                    results.append({
                        "title": title,
                        "summary": summary,
                        "published": published,
                        "url": item_url,
                        "source": source_title
                    })

        except Exception as e:
            logger.error(f"Exception occurred while fetching RSS data for {url}: {e}")

    return results
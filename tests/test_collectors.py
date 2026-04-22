import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone, timedelta
import requests
from src.collectors.arxiv_collector import fetch_arxiv
from src.collectors.rss_collector import fetch_rss
import time

def test_fetch_arxiv_success():
    # Mock arXiv XML response
    now = datetime.now(timezone.utc)
    recent_date = (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    old_date = (now - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

    mock_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>http://arxiv.org/abs/2404.12345</id>
        <published>{recent_date}</published>
        <title>Recent Paper Title</title>
        <summary>Summary of recent paper.</summary>
        <author><name>Author One</name></author>
        <link href="http://arxiv.org/abs/2404.12345" rel="alternate" type="text/html"/>
      </entry>
      <entry>
        <id>http://arxiv.org/abs/2404.11111</id>
        <published>{old_date}</published>
        <title>Old Paper Title</title>
        <summary>Summary of old paper.</summary>
        <author><name>Author Two</name></author>
        <link href="http://arxiv.org/abs/2404.11111" rel="alternate" type="text/html"/>
      </entry>
    </feed>
    """

    with patch('requests.get') as mock_get:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = mock_xml.encode('utf-8')
        mock_get.return_value = mock_response

        results = fetch_arxiv(['hep-ph'], 2)

        # Only the recent paper should be returned
        assert len(results) == 1
        assert results[0]['title'] == 'Recent Paper Title'
        assert results[0]['arxiv_id'] == '2404.12345'
        assert results[0]['authors'] == ['Author One']

def test_fetch_arxiv_network_error():
    with patch('requests.get') as mock_get:
        mock_get.side_effect = requests.exceptions.RequestException("Network unreachable")
        results = fetch_arxiv(['hep-ph'], 2)
        assert results == []

def test_fetch_arxiv_empty_response():
    with patch('requests.get') as mock_get:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = b""
        mock_get.return_value = mock_response

        results = fetch_arxiv(['hep-ph'], 2)
        assert results == []

def test_fetch_arxiv_http_error():
     with patch('requests.get') as mock_get:
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_get.return_value = mock_response

        results = fetch_arxiv(['hep-ph'], 2)
        assert results == []

def test_fetch_rss_success():
    now = datetime.now(timezone.utc)
    recent_time = now - timedelta(hours=2)
    old_time = now - timedelta(days=2)

    # Create mock feedparser entries
    mock_feed = MagicMock()
    mock_feed.bozo = False
    mock_feed.feed = {'title': 'Test Physics Feed'}

    recent_entry = {
        'title': 'Recent News',
        'summary': 'Summary of recent news.',
        'published_parsed': recent_time.timetuple(),
        'link': 'http://example.com/recent'
    }

    old_entry = {
        'title': 'Old News',
        'summary': 'Summary of old news.',
        'published_parsed': old_time.timetuple(),
        'link': 'http://example.com/old'
    }

    # Simulate an entry without published_parsed but with updated_parsed
    updated_entry = {
        'title': 'Updated News',
        'content': [{'value': 'Content of updated news.'}],
        'updated_parsed': recent_time.timetuple(),
        'link': 'http://example.com/updated'
    }

    mock_feed.entries = [MagicMock(**recent_entry), MagicMock(**old_entry), MagicMock(**updated_entry)]

    # MagicMock doesn't handle dict.get easily when initialized with kwargs,
    # so we explicitly set up the get method for each entry
    def mock_get_recent(key, default=None):
        return recent_entry.get(key, default)
    mock_feed.entries[0].get = MagicMock(side_effect=mock_get_recent)

    def mock_get_old(key, default=None):
        return old_entry.get(key, default)
    mock_feed.entries[1].get = MagicMock(side_effect=mock_get_old)

    def mock_get_updated(key, default=None):
        return updated_entry.get(key, default)
    mock_feed.entries[2].get = MagicMock(side_effect=mock_get_updated)

    # Feedparser sets these attributes directly
    mock_feed.entries[0].summary = recent_entry['summary']
    mock_feed.entries[1].summary = old_entry['summary']
    mock_feed.entries[2].content = updated_entry['content']
    del mock_feed.entries[2].summary # Ensure summary is not present to test content branch

    with patch('feedparser.parse') as mock_parse:
        mock_parse.return_value = mock_feed

        results = fetch_rss(['http://example.com/feed'])

        # Should return recent_entry and updated_entry
        assert len(results) == 2

        titles = [r['title'] for r in results]
        assert 'Recent News' in titles
        assert 'Updated News' in titles
        assert 'Old News' not in titles

        # Test the content fallback logic
        updated_res = next(r for r in results if r['title'] == 'Updated News')
        assert updated_res['summary'] == 'Content of updated news.'

def test_fetch_rss_network_error():
    with patch('feedparser.parse') as mock_parse:
        mock_parse.side_effect = Exception("Connection error")
        results = fetch_rss(['http://example.com/feed'])
        assert results == []

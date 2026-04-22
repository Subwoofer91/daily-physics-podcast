import pytest
from unittest.mock import patch, MagicMock
from src.curator import rank_items, generate_podcast_script

def test_rank_items_empty():
    items = []
    result = rank_items(items, "量子力学")
    assert result == []

@patch('src.curator.get_client')
def test_rank_items_single(mock_get_client):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = '[{"id": "test_id_1", "score": 9.5, "reason": "Good match"}]'
    mock_client.models.generate_content.return_value = mock_response
    mock_get_client.return_value = mock_client

    items = [{"id": "test_id_1", "title": "Quantum Paper", "abstract": "About quantum mechanics."}]
    result = rank_items(items, "量子力学")

    assert len(result) == 1
    assert result[0]["id"] == "test_id_1"
    assert result[0]["score"] == 9.5

@patch('src.curator.get_client')
def test_rank_items_multiple_and_fallback(mock_get_client):
    mock_client = MagicMock()
    mock_response = MagicMock()
    # Mocking that the first call fails (e.g. model not found), falling back to second
    mock_client.models.generate_content.side_effect = [
        Exception("Model gemini-3-flash not found"),
        mock_response
    ]
    mock_response.text = '''
    [
        {"id": "id1", "score": 7.0, "reason": "Okay"},
        {"id": "id2", "score": 9.5, "reason": "Excellent"},
        {"id": "id3", "score": 8.0, "reason": "Good"}
    ]
    '''
    mock_get_client.return_value = mock_client

    items = [
        {"id": "id1", "title": "Paper 1", "abstract": "Abstract 1"},
        {"id": "id2", "title": "Paper 2", "abstract": "Abstract 2"},
        {"id": "id3", "title": "Paper 3", "abstract": "Abstract 3"}
    ]

    result = rank_items(items, "量子力学", top_n=2)

    assert len(result) == 2
    assert result[0]["id"] == "id2"
    assert result[0]["score"] == 9.5
    assert result[1]["id"] == "id3"
    assert result[1]["score"] == 8.0

@patch('src.curator.get_client')
def test_rank_items_json_parsing_with_markdown(mock_get_client):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = '```json\n[{"id": "id1", "score": 8.5, "reason": "Good"}]\n```'
    mock_client.models.generate_content.return_value = mock_response
    mock_get_client.return_value = mock_client

    items = [{"id": "id1", "title": "Paper 1", "abstract": "Abstract 1"}]
    result = rank_items(items, "测试")
    assert len(result) == 1
    assert result[0]["score"] == 8.5

def test_generate_podcast_script_empty():
    assert generate_podcast_script([]) == ""

@patch('src.curator.get_client')
def test_generate_podcast_script_success(mock_get_client):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = "Speaker 1: 大家好。\nSpeaker 2: 今天我们来聊聊量子力学。\nSpeaker 1: 今日播客到此结束。"
    mock_client.models.generate_content.return_value = mock_response
    mock_get_client.return_value = mock_client

    items = [{"title": "Quantum News", "abstract": "Latest quantum physics news."}]
    script = generate_podcast_script(items)

    assert script != ""
    assert "Speaker 1" in script
    assert "今日播客到此结束" in script

@patch('src.curator.get_client')
def test_generate_podcast_script_fallback(mock_get_client):
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = "Speaker 1: Fallback success"
    mock_client.models.generate_content.side_effect = [
        Exception("Model gemini-3.1-pro not found"),
        mock_response
    ]
    mock_get_client.return_value = mock_client

    items = [{"title": "Quantum News", "abstract": "Latest quantum physics news."}]
    script = generate_podcast_script(items)

    assert script == "Speaker 1: Fallback success"

import os
import json
import logging
from typing import List, Dict, Any

from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

def get_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.warning("GEMINI_API_KEY environment variable is not set. API calls will fail if not using ADC.")
    return genai.Client(api_key=api_key)

def rank_items(items: List[Dict[str, Any]], user_interests: str, top_n: int = 5) -> List[Dict[str, Any]]:
    """
    用 Gemini 3 Flash 对采集到的 items 按用户兴趣打分排序，返回 top_n。
    如果 "gemini-3-flash" 不存在， 用 "gemini-2.5-flash" 作为 fallback。待手动确认模型 id。
    """
    if not items:
        return []

    client = get_client()

    # Create a simplified list for the prompt
    simplified_items = []
    for item in items:
        # Generate an ID if one doesn't exist (e.g. from RSS without clear IDs)
        item_id = item.get("arxiv_id") or item.get("link") or item.get("id", str(hash(item.get("title", ""))))
        item["_internal_id"] = item_id # Store for matching later

        title = item.get("title", "")
        abstract = item.get("summary", "") or item.get("abstract", "")
        # truncate abstract
        abstract = abstract[:200].replace('\n', ' ')
        simplified_items.append(f"ID:{item_id} | Title:{title} | Abstract:{abstract}")

    items_text = "\n".join(simplified_items)

    prompt = f"""
Please evaluate the following physics articles based on the user's interests.
User Interests: {user_interests}

Articles:
{items_text}

Task:
Score each article from 0.0 to 10.0 indicating how closely it matches the user's interests.
Return a JSON array of objects. Each object must have three keys:
- "id": The ID of the article.
- "score": A float representing the score.
- "reason": A brief 1-sentence explanation of why it received this score.

Output exactly the JSON array and nothing else.
"""

    model_id = "gemini-3-flash"
    fallback_model_id = "gemini-2.5-flash"

    try:
        response = client.models.generate_content(
            model=model_id,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            )
        )
    except Exception as e:
        logger.warning(f"Failed to call {model_id}, falling back to {fallback_model_id}. Error: {e}")
        response = client.models.generate_content(
            model=fallback_model_id,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            )
        )

    try:
        text = response.text
        # Sometimes models wrap JSON in markdown block even with response_mime_type
        if text.startswith("```json"):
            text = text[7:-3].strip()
        elif text.startswith("```"):
            text = text[3:-3].strip()

        scores_data = json.loads(text)
    except Exception as e:
        logger.error(f"Failed to parse JSON response from Gemini: {e}\nResponse text: {response.text}")
        scores_data = []

    # Match scores to items
    score_map = {str(d.get("id")): float(d.get("score", 0)) for d in scores_data if "id" in d}

    for item in items:
        item_id = str(item["_internal_id"])
        item["score"] = score_map.get(item_id, 0.0)

    # Sort and return top_n
    sorted_items = sorted(items, key=lambda x: x["score"], reverse=True)

    # Cleanup internal id
    for item in sorted_items:
        if "_internal_id" in item:
            del item["_internal_id"]

    return sorted_items[:top_n]


def generate_podcast_script(top_items: List[Dict[str, Any]], language: str = "zh-CN") -> str:
    """
    用 Gemini 3 Pro 生成双人对话播客脚本。
    如果 "gemini-3.1-pro" 失败，用 "gemini-2.5-pro" 作为 fallback。待手动确认模型 id。
    """
    if not top_items:
        return ""

    client = get_client()

    articles_text = ""
    for idx, item in enumerate(top_items, 1):
        title = item.get("title", "")
        abstract = item.get("summary", "") or item.get("abstract", "")
        articles_text += f"Article {idx}:\nTitle: {title}\nAbstract: {abstract}\n\n"

    prompt = f"""
You are a scriptwriter for a daily physics podcast.
Write a conversational podcast script based on the following selected articles.
Language: {language}

Output Requirements:
1. Every line must start with "Speaker 1: " or "Speaker 2: " (or their equivalent in the target language if strictly required, but usually just use "Speaker 1: " and "Speaker 2: ").
2. Introduction (about 30 seconds): Warm greeting and briefly state the main topics of the day.
3. Body: Discuss each article for about 1 to 1.5 minutes each. Total length should be around 7-10 minutes (approximately 1500-2000 Chinese characters).
4. Conclusion: Must end with "今日播客到此结束" (or similar natural concluding phrase ending with that exact meaning).
5. Personalities: The two hosts should have different but complementary styles. Speaker 1 is more theoretical and abstract, while Speaker 2 is more experimental and practical.
6. Tone: Natural spoken language, engaging, avoid dumping overly academic jargon without explanation. It should sound like two experts casually but excitedly chatting about recent physics news.

Articles to discuss:
{articles_text}

Remember: Output ONLY the script, with lines alternating like:
Speaker 1: ...
Speaker 2: ...
"""

    model_id = "gemini-3.1-pro"
    fallback_model_id = "gemini-2.5-pro"

    try:
        response = client.models.generate_content(
            model=model_id,
            contents=prompt
        )
    except Exception as e:
        logger.warning(f"Failed to call {model_id}, falling back to {fallback_model_id}. Error: {e}")
        response = client.models.generate_content(
            model=fallback_model_id,
            contents=prompt
        )

    return response.text.strip()

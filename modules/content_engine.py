"""
modules/content_engine.py — Module 2: AI Content Engine
Generates SEO-optimized text content and product images using AI.
"""

import os
import json
import time
import requests
from pathlib import Path
from config import (
    logger, AI_PROVIDER, OPENAI_API_KEY, GEMINI_API_KEY, ASSETS_DIR,
)
from database import insert_api_cost


# ── Cost estimates (USD) ─────────────────────────────────────
COST_MAP = {
    "gpt-4o": 0.005,         # per 1K tokens (blended)
    "gpt-4o-mini": 0.00015,  # per 1K tokens
    "dall-e-3": 0.040,       # per image (1024x1024)
    "gemini-pro": 0.00025,   # per 1K tokens
}


def _estimate_token_cost(model: str, tokens: int) -> float:
    rate = COST_MAP.get(model, 0.001)
    return round((tokens / 1000) * rate, 6)


# ── Text Generation ──────────────────────────────────────────
def generate_content_openai(product_name: str, category: str, price: float,
                            description: str, affiliate_link: str) -> dict:
    """Use OpenAI GPT to generate marketing content."""
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)

    prompt = f"""You are an expert affiliate marketing copywriter. Generate content for this product:

Product: {product_name}
Category: {category}
Price: ${price:.2f}
Description: {description}
Affiliate Link: {affiliate_link}

Return a JSON object with these exact keys:
- "pinterest_title": SEO-optimized Pinterest pin title (max 100 chars, include power words)
- "pinterest_description": Engaging description with 5-8 relevant hashtags (max 500 chars)
- "instagram_caption": Instagram caption with emojis, call-to-action, and 10-15 hashtags (max 2200 chars)
- "twitter_caption": Short punchy tweet with 1-2 hashtags (max 250 chars, leave room for link)
- "image_prompt": A detailed prompt for generating a photorealistic DSLR-quality lifestyle image of this product

Return ONLY valid JSON, no markdown formatting."""

    model = "gpt-4o-mini"
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.8,
        response_format={"type": "json_object"},
    )

    tokens_used = response.usage.total_tokens if response.usage else 500
    cost = _estimate_token_cost(model, tokens_used)
    insert_api_cost("openai", "chat", model, tokens_used, 0, cost)
    logger.info("Text generation cost: $%.4f (%d tokens)", cost, tokens_used)

    content = json.loads(response.choices[0].message.content)
    return content


def generate_content_gemini(product_name: str, category: str, price: float,
                            description: str, affiliate_link: str) -> dict:
    """Use Google Gemini to generate marketing content."""
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)

    prompt = f"""You are an expert affiliate marketing copywriter. Generate content for this product:

Product: {product_name}
Category: {category}
Price: ${price:.2f}
Description: {description}
Affiliate Link: {affiliate_link}

Return a JSON object with these exact keys:
- "pinterest_title": SEO-optimized Pinterest pin title (max 100 chars)
- "pinterest_description": Engaging description with 5-8 relevant hashtags (max 500 chars)
- "instagram_caption": Instagram caption with emojis, CTA, and 10-15 hashtags (max 2200 chars)
- "twitter_caption": Short punchy tweet with 1-2 hashtags (max 250 chars)
- "image_prompt": Detailed prompt for a photorealistic DSLR-quality lifestyle image

Return ONLY valid JSON."""

    model = genai.GenerativeModel("gemini-pro")
    response = model.generate_content(prompt)

    est_tokens = len(prompt.split()) + len(response.text.split())
    cost = _estimate_token_cost("gemini-pro", est_tokens)
    insert_api_cost("gemini", "chat", "gemini-pro", est_tokens, 0, cost)

    text = response.text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


def generate_text_content(product) -> dict:
    """Route to the configured AI provider for text generation."""
    logger.info("Generating text content for: %s", product.product_name)
    try:
        if AI_PROVIDER == "gemini" and GEMINI_API_KEY:
            return generate_content_gemini(
                product.product_name, product.category, product.price,
                product.description, product.affiliate_link)
        elif OPENAI_API_KEY:
            return generate_content_openai(
                product.product_name, product.category, product.price,
                product.description, product.affiliate_link)
        else:
            logger.warning("No AI API key configured. Using template content.")
            return _fallback_content(product)
    except Exception as e:
        logger.error("AI text generation failed: %s", e)
        return _fallback_content(product)


def _fallback_content(product) -> dict:
    """Template-based content when AI APIs are unavailable."""
    name = product.product_name
    return {
        "pinterest_title": f"Must-Have {name} — Top Pick for 2026!",
        "pinterest_description": (
            f"Discover the {name}! Perfect for everyday use. "
            f"Currently ${product.price:.2f}. Shop now! "
            f"#trending #musthave #{product.category} #deals #shopping"
        ),
        "instagram_caption": (
            f"🔥 {name} is TRENDING right now!\n\n"
            f"💰 Only ${product.price:.2f}\n"
            f"⭐ {product.rating}/5 rating\n\n"
            f"Link in bio! 🛒\n\n"
            f"#{product.category} #trending #musthave #deals #shopping "
            f"#bestproducts #lifestyle #recommended #toprated #viral"
        ),
        "twitter_caption": (
            f"🔥 {name} is a must-have! "
            f"${product.price:.2f} #{product.category} #trending"
        ),
        "image_prompt": (
            f"Photorealistic, DSLR-quality lifestyle image of {name}, "
            f"aesthetic flat lay, soft natural lighting, minimalist background"
        ),
    }


# ── Image Generation ─────────────────────────────────────────
def generate_product_image(product_name: str, image_prompt: str) -> str:
    """Generate a product image using DALL-E 3 and save locally."""
    safe_name = "".join(c if c.isalnum() or c in " -_" else "" for c in product_name)
    safe_name = safe_name.replace(" ", "_")[:50]
    timestamp = int(time.time())
    filename = f"{safe_name}_{timestamp}.png"
    filepath = ASSETS_DIR / filename

    if not OPENAI_API_KEY:
        logger.warning("No OpenAI key for image generation. Creating placeholder.")
        _create_placeholder_image(filepath, product_name)
        return str(filepath)

    try:
        from openai import OpenAI
        client = OpenAI(api_key=OPENAI_API_KEY)

        full_prompt = (
            f"Photorealistic, highly aesthetic, DSLR-quality lifestyle image: {image_prompt}. "
            f"Clean composition, professional photography, soft natural lighting, "
            f"shallow depth of field, no text or watermarks."
        )

        response = client.images.generate(
            model="dall-e-3",
            prompt=full_prompt[:4000],
            size="1024x1024",
            quality="standard",
            n=1,
        )

        image_url = response.data[0].url
        img_data = requests.get(image_url, timeout=60).content
        with open(filepath, "wb") as f:
            f.write(img_data)

        cost = COST_MAP["dall-e-3"]
        insert_api_cost("openai", "image", "dall-e-3", 0, 1, cost)
        logger.info("Image generated and saved: %s (cost: $%.3f)", filename, cost)

    except Exception as e:
        logger.error("DALL-E image generation failed: %s", e)
        _create_placeholder_image(filepath, product_name)

    return str(filepath)


def _create_placeholder_image(filepath: Path, product_name: str):
    """Create a simple placeholder image when AI generation is unavailable."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", (1024, 1024), color=(30, 30, 40))
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("arial.ttf", 36)
            small_font = ImageFont.truetype("arial.ttf", 24)
        except OSError:
            font = ImageFont.load_default()
            small_font = font
        draw.text((512, 480), product_name, fill=(255, 255, 255), font=font, anchor="mm")
        draw.text((512, 540), "[ AI Image Placeholder ]", fill=(150, 150, 150), font=small_font, anchor="mm")
        img.save(str(filepath))
        logger.info("Placeholder image created: %s", filepath.name)
    except Exception as e:
        logger.error("Could not create placeholder image: %s", e)


# ── Main orchestrator ────────────────────────────────────────
def generate_all_content(product) -> dict:
    """
    Full content engine pipeline for a single product:
    1. Generate text (title, descriptions, captions)
    2. Generate product image
    3. Return combined content dict
    """
    logger.info("=" * 50)
    logger.info("MODULE 2 — CONTENT ENGINE: %s", product.product_name)
    logger.info("=" * 50)

    # Step 1: Text content
    content = generate_text_content(product)

    # Step 2: Image
    image_prompt = content.get("image_prompt", f"Lifestyle image of {product.product_name}")
    image_path = generate_product_image(product.product_name, image_prompt)

    # Combine everything
    result = {
        "product_name": product.product_name,
        "category": product.category,
        "price": product.price,
        "affiliate_link": product.affiliate_link,
        "pinterest_title": content.get("pinterest_title", ""),
        "description": content.get("pinterest_description", ""),
        "instagram_caption": content.get("instagram_caption", ""),
        "twitter_caption": content.get("twitter_caption", ""),
        "image_path": image_path,
    }

    logger.info("Content generation complete for: %s", product.product_name)
    return result

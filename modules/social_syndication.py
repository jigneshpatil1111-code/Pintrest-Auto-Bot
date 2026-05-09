"""
modules/social_syndication.py — Module 3: Social Media Syndication
Auto-posts content to Pinterest, Instagram, and Twitter/X.
"""

import time
import requests
from config import (
    logger,
    PINTEREST_ACCESS_TOKEN, PINTEREST_BOARD_ID,
    INSTAGRAM_ACCESS_TOKEN, INSTAGRAM_BUSINESS_ACCOUNT_ID,
    TWITTER_API_KEY, TWITTER_API_SECRET,
    TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_TOKEN_SECRET,
)
from database import insert_daily_log


MAX_RETRIES = 3
RETRY_DELAY = 5  # seconds


def _retry_with_backoff(func, *args, **kwargs):
    """Execute a function with exponential backoff on failure."""
    for attempt in range(MAX_RETRIES):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            if attempt < MAX_RETRIES - 1:
                wait = RETRY_DELAY * (2 ** attempt)
                logger.warning("Attempt %d failed: %s. Retrying in %ds...", attempt + 1, e, wait)
                time.sleep(wait)
            else:
                raise


# ═══════════════════════════════════════════════════════════════
# PINTEREST
# ═══════════════════════════════════════════════════════════════
def post_to_pinterest(product_id: int, title: str, description: str,
                      image_path: str, affiliate_link: str) -> dict:
    """Upload a pin to Pinterest using the v5 API."""
    platform = "pinterest"

    if not PINTEREST_ACCESS_TOKEN:
        msg = "Pinterest API not configured (no access token)"
        logger.warning(msg)
        insert_daily_log(product_id, platform, "skipped", msg)
        return {"status": "skipped", "error": msg}

    try:
        def _do_post():
            # Step 1: Upload image to Pinterest media
            headers = {
                "Authorization": f"Bearer {PINTEREST_ACCESS_TOKEN}",
                "Content-Type": "application/json",
            }

            # Register media upload
            media_body = {"media_type": "image"}
            media_resp = requests.post(
                "https://api.pinterest.com/v5/media",
                headers=headers, json=media_body, timeout=30,
            )

            if media_resp.status_code == 200:
                media_data = media_resp.json()
                media_id = media_data.get("media_id")
                upload_url = media_data.get("upload_url")

                # Upload the actual image
                with open(image_path, "rb") as img_file:
                    requests.put(upload_url, data=img_file.read(), timeout=60)

                # Wait for media processing
                time.sleep(5)

                # Create pin with media_id
                pin_body = {
                    "title": title[:100],
                    "description": description[:500],
                    "board_id": PINTEREST_BOARD_ID,
                    "media_source": {"source_type": "media_id", "media_id": media_id},
                    "link": affiliate_link,
                }
            else:
                # Fallback: create pin with image URL (requires publicly accessible URL)
                pin_body = {
                    "title": title[:100],
                    "description": description[:500],
                    "board_id": PINTEREST_BOARD_ID,
                    "media_source": {
                        "source_type": "image_url",
                        "url": affiliate_link,  # placeholder
                    },
                    "link": affiliate_link,
                }

            resp = requests.post(
                "https://api.pinterest.com/v5/pins",
                headers=headers, json=pin_body, timeout=30,
            )
            resp.raise_for_status()
            return resp.json()

        result = _retry_with_backoff(_do_post)
        pin_id = result.get("id", "unknown")
        logger.info("Pinterest pin created: %s", pin_id)
        insert_daily_log(product_id, platform, "success")
        return {"status": "success", "pin_id": pin_id, "data": result}

    except Exception as e:
        error_msg = str(e)[:500]
        logger.error("Pinterest posting failed: %s", error_msg)
        insert_daily_log(product_id, platform, "failed", error_msg)
        return {"status": "failed", "error": error_msg}


# ═══════════════════════════════════════════════════════════════
# INSTAGRAM
# ═══════════════════════════════════════════════════════════════
def post_to_instagram(product_id: int, caption: str,
                      image_path: str, image_url: str = None) -> dict:
    """Post to Instagram using the Graph API (requires a public image URL)."""
    platform = "instagram"

    if not INSTAGRAM_ACCESS_TOKEN or not INSTAGRAM_BUSINESS_ACCOUNT_ID:
        msg = "Instagram API not configured"
        logger.warning(msg)
        insert_daily_log(product_id, platform, "skipped", msg)
        return {"status": "skipped", "error": msg}

    try:
        def _do_post():
            base_url = "https://graph.facebook.com/v19.0"

            # Instagram requires a publicly accessible image URL
            # In production, upload to a CDN first; here we use image_url if available
            if not image_url:
                raise ValueError(
                    "Instagram Graph API requires a public image URL. "
                    "Upload image to a CDN first."
                )

            # Step 1: Create media container
            container_resp = requests.post(
                f"{base_url}/{INSTAGRAM_BUSINESS_ACCOUNT_ID}/media",
                params={
                    "image_url": image_url,
                    "caption": caption[:2200],
                    "access_token": INSTAGRAM_ACCESS_TOKEN,
                },
                timeout=30,
            )
            container_resp.raise_for_status()
            container_id = container_resp.json()["id"]

            # Step 2: Wait for processing
            time.sleep(10)

            # Step 3: Publish
            publish_resp = requests.post(
                f"{base_url}/{INSTAGRAM_BUSINESS_ACCOUNT_ID}/media_publish",
                params={
                    "creation_id": container_id,
                    "access_token": INSTAGRAM_ACCESS_TOKEN,
                },
                timeout=30,
            )
            publish_resp.raise_for_status()
            return publish_resp.json()

        result = _retry_with_backoff(_do_post)
        post_id = result.get("id", "unknown")
        logger.info("Instagram post published: %s", post_id)
        insert_daily_log(product_id, platform, "success")
        return {"status": "success", "post_id": post_id}

    except Exception as e:
        error_msg = str(e)[:500]
        logger.error("Instagram posting failed: %s", error_msg)
        insert_daily_log(product_id, platform, "failed", error_msg)
        return {"status": "failed", "error": error_msg}


# ═══════════════════════════════════════════════════════════════
# TWITTER / X
# ═══════════════════════════════════════════════════════════════
def post_to_twitter(product_id: int, caption: str,
                    image_path: str, affiliate_link: str) -> dict:
    """Post to Twitter/X using Tweepy (API v2 with v1.1 media upload)."""
    platform = "twitter"

    if not all([TWITTER_API_KEY, TWITTER_API_SECRET,
                TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_TOKEN_SECRET]):
        msg = "Twitter API not configured"
        logger.warning(msg)
        insert_daily_log(product_id, platform, "skipped", msg)
        return {"status": "skipped", "error": msg}

    try:
        import tweepy

        def _do_post():
            # v1.1 auth for media upload
            auth = tweepy.OAuthHandler(TWITTER_API_KEY, TWITTER_API_SECRET)
            auth.set_access_token(TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_TOKEN_SECRET)
            api_v1 = tweepy.API(auth)

            # v2 client for tweeting
            client = tweepy.Client(
                consumer_key=TWITTER_API_KEY,
                consumer_secret=TWITTER_API_SECRET,
                access_token=TWITTER_ACCESS_TOKEN,
                access_token_secret=TWITTER_ACCESS_TOKEN_SECRET,
            )

            # Upload media via v1.1
            media = api_v1.media_upload(filename=image_path)

            # Compose tweet text
            tweet_text = f"{caption}\n\n{affiliate_link}"
            if len(tweet_text) > 280:
                tweet_text = f"{caption[:230]}...\n\n{affiliate_link}"

            # Post tweet with media
            response = client.create_tweet(
                text=tweet_text,
                media_ids=[media.media_id],
            )
            return response

        result = _retry_with_backoff(_do_post)
        tweet_id = result.data.get("id", "unknown") if result.data else "unknown"
        logger.info("Twitter post published: %s", tweet_id)
        insert_daily_log(product_id, platform, "success")
        return {"status": "success", "tweet_id": tweet_id}

    except Exception as e:
        error_msg = str(e)[:500]
        logger.error("Twitter posting failed: %s", error_msg)
        insert_daily_log(product_id, platform, "failed", error_msg)
        return {"status": "failed", "error": error_msg}


# ═══════════════════════════════════════════════════════════════
# PINTEREST ANALYTICS
# ═══════════════════════════════════════════════════════════════
def fetch_pinterest_analytics(pin_id: str) -> dict:
    """Fetch analytics for a specific pin from Pinterest API."""
    if not PINTEREST_ACCESS_TOKEN:
        return {"impressions": 0, "saves": 0, "outbound_clicks": 0}

    try:
        headers = {"Authorization": f"Bearer {PINTEREST_ACCESS_TOKEN}"}
        resp = requests.get(
            f"https://api.pinterest.com/v5/pins/{pin_id}/analytics",
            headers=headers,
            params={
                "start_date": "2026-01-01",
                "end_date": "2026-12-31",
                "metric_types": "IMPRESSION,SAVE,OUTBOUND_CLICK",
            },
            timeout=30,
        )
        if resp.status_code == 200:
            data = resp.json()
            return {
                "impressions": sum(d.get("IMPRESSION", 0) for d in data.get("all", {}).get("daily_metrics", [])),
                "saves": sum(d.get("SAVE", 0) for d in data.get("all", {}).get("daily_metrics", [])),
                "outbound_clicks": sum(d.get("OUTBOUND_CLICK", 0) for d in data.get("all", {}).get("daily_metrics", [])),
            }
    except Exception as e:
        logger.warning("Pinterest analytics fetch failed: %s", e)

    return {"impressions": 0, "saves": 0, "outbound_clicks": 0}


# ═══════════════════════════════════════════════════════════════
# MAIN ORCHESTRATOR
# ═══════════════════════════════════════════════════════════════
def syndicate_to_all_platforms(product_id: int, content: dict) -> dict:
    """Post content to all configured social media platforms."""
    logger.info("=" * 50)
    logger.info("MODULE 3 — SOCIAL SYNDICATION: %s", content.get("product_name"))
    logger.info("=" * 50)

    results = {}

    # Pinterest
    results["pinterest"] = post_to_pinterest(
        product_id=product_id,
        title=content.get("pinterest_title", ""),
        description=content.get("description", ""),
        image_path=content.get("image_path", ""),
        affiliate_link=content.get("affiliate_link", ""),
    )

    # Instagram
    results["instagram"] = post_to_instagram(
        product_id=product_id,
        caption=content.get("instagram_caption", ""),
        image_path=content.get("image_path", ""),
    )

    # Twitter
    results["twitter"] = post_to_twitter(
        product_id=product_id,
        caption=content.get("twitter_caption", ""),
        image_path=content.get("image_path", ""),
        affiliate_link=content.get("affiliate_link", ""),
    )

    # Summary
    for platform, res in results.items():
        emoji = "✓" if res["status"] == "success" else "✗" if res["status"] == "failed" else "○"
        logger.info("  %s %s: %s", emoji, platform.upper(), res["status"])

    return results

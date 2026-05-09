"""
main.py — Entry point: runs the full affiliate marketing pipeline once.
Usage: python main.py
"""

import sys
from config import logger
from database import init_db, insert_posted_product
from modules.trend_sniper import discover_products
from modules.content_engine import generate_all_content
from modules.social_syndication import syndicate_to_all_platforms


def run_pipeline():
    """Execute the full daily pipeline: discover → generate → syndicate."""
    logger.info("=" * 60)
    logger.info("  AFFILIATE MARKETING BUSINESS MACHINE — DAILY RUN")
    logger.info("=" * 60)

    # Ensure DB is ready
    init_db()

    # ── Step 1: Discover trending products ───────────────────
    products = discover_products()
    if not products:
        logger.error("No products found. Pipeline aborted.")
        return False

    all_results = []

    for i, product in enumerate(products, 1):
        logger.info("-" * 50)
        logger.info("Processing product %d/%d: %s", i, len(products), product.product_name)
        logger.info("-" * 50)

        # ── Step 2: Generate AI content ──────────────────────
        try:
            content = generate_all_content(product)
        except Exception as e:
            logger.error("Content generation failed for %s: %s", product.product_name, e)
            continue

        # ── Step 3: Save to database ─────────────────────────
        try:
            product_id = insert_posted_product(content)
            logger.info("Saved to database with ID: %d", product_id)
        except Exception as e:
            logger.error("Database insert failed: %s", e)
            continue

        # ── Step 4: Syndicate to social platforms ────────────
        try:
            results = syndicate_to_all_platforms(product_id, content)
            all_results.append({
                "product": product.product_name,
                "product_id": product_id,
                "results": results,
            })
        except Exception as e:
            logger.error("Syndication failed for %s: %s", product.product_name, e)

    # ── Summary ──────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("  PIPELINE COMPLETE — %d/%d products processed", len(all_results), len(products))
    logger.info("=" * 60)

    for item in all_results:
        logger.info("  %s (ID: %d)", item["product"], item["product_id"])
        for platform, res in item["results"].items():
            logger.info("    %s: %s", platform, res["status"])

    return len(all_results) > 0


if __name__ == "__main__":
    success = run_pipeline()
    sys.exit(0 if success else 1)

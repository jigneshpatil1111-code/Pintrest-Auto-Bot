"""
modules/trend_sniper.py — Module 1: The Trend Sniper
Discovers trending keywords and finds matching products.
"""

import csv
import random
from dataclasses import dataclass, asdict
from config import (
    logger, AMAZON_ACCESS_KEY, AMAZON_SECRET_KEY, AMAZON_PARTNER_TAG,
    AMAZON_REGION, PRODUCTS_CSV, TREND_CATEGORIES, DAILY_PRODUCT_LIMIT,
)


@dataclass
class TrendProduct:
    product_name: str
    category: str
    price: float
    rating: float
    affiliate_link: str
    image_url: str
    description: str
    trend_keyword: str = ""
    def to_dict(self) -> dict:
        return asdict(self)


def fetch_trending_keywords(categories=None, max_keywords=10):
    categories = categories or TREND_CATEGORIES
    keywords = []
    try:
        from pytrends.request import TrendReq
        pytrends = TrendReq(hl="en-US", tz=330)
        trending_df = pytrends.trending_searches(pn="united_states")
        raw_keywords = trending_df[0].tolist()[:20]
        for kw in raw_keywords:
            keywords.append(kw)
            if len(keywords) >= max_keywords:
                break
        logger.info("Fetched %d trending keywords from Google Trends", len(keywords))
    except Exception as e:
        logger.warning("Google Trends unavailable (%s). Using fallback.", e)
        fallback = {
            "tech": ["best wireless earbuds 2026", "smart home gadgets"],
            "fitness": ["home gym equipment", "fitness tracker"],
            "home": ["smart doorbell", "LED strip lights"],
            "beauty": ["skincare routine", "hair styling tools"],
            "kitchen": ["coffee maker", "air fryer"],
        }
        for cat in categories:
            keywords.extend(fallback.get(cat, [f"best {cat} products"]))
        random.shuffle(keywords)
        keywords = keywords[:max_keywords]
    return keywords


def search_amazon_products(keyword, max_results=3):
    if not all([AMAZON_ACCESS_KEY, AMAZON_SECRET_KEY, AMAZON_PARTNER_TAG]):
        return []
    products = []
    try:
        from paapi5_python_sdk.api.default_api import DefaultApi
        from paapi5_python_sdk.models.search_items_request import SearchItemsRequest
        from paapi5_python_sdk.models.search_items_resource import SearchItemsResource
        from paapi5_python_sdk.models.partner_type import PartnerType

        api = DefaultApi(access_key=AMAZON_ACCESS_KEY, secret_key=AMAZON_SECRET_KEY,
                         host=f"webservices.amazon.com", region=AMAZON_REGION)
        search_request = SearchItemsRequest(
            partner_tag=AMAZON_PARTNER_TAG, partner_type=PartnerType.ASSOCIATES,
            keywords=keyword, search_index="All", item_count=max_results,
            resources=[SearchItemsResource.ITEMINFO_TITLE, SearchItemsResource.OFFERS_LISTINGS_PRICE,
                       SearchItemsResource.IMAGES_PRIMARY_LARGE])
        response = api.search_items(search_request)
        if response.search_result:
            for item in response.search_result.items:
                title = item.item_info.title.display_value if item.item_info and item.item_info.title else keyword
                price = 0.0
                if item.offers and item.offers.listings:
                    price = item.offers.listings[0].price.amount if item.offers.listings[0].price else 0.0
                image_url = ""
                if item.images and item.images.primary and item.images.primary.large:
                    image_url = item.images.primary.large.url
                products.append(TrendProduct(product_name=title, category=keyword, price=price,
                    rating=4.5, affiliate_link=item.detail_page_url, image_url=image_url,
                    description=title, trend_keyword=keyword))
        logger.info("Found %d products on Amazon for '%s'", len(products), keyword)
    except Exception as e:
        logger.warning("Amazon PA-API error for '%s': %s", keyword, e)
    return products


def load_products_from_csv(keyword=None):
    products = []
    try:
        with open(PRODUCTS_CSV, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if keyword:
                    kw = keyword.lower()
                    if not (kw in row["product_name"].lower() or kw in row["category"].lower()
                            or kw in row.get("description", "").lower()):
                        continue
                products.append(TrendProduct(
                    product_name=row["product_name"], category=row["category"],
                    price=float(row.get("price", 0)), rating=float(row.get("rating", 4.0)),
                    affiliate_link=row.get("affiliate_link", ""), image_url=row.get("image_url", ""),
                    description=row.get("description", ""), trend_keyword=keyword or row["category"]))
    except FileNotFoundError:
        logger.error("products.csv not found at %s", PRODUCTS_CSV)
    except Exception as e:
        logger.error("Error reading products.csv: %s", e)
    return products


def discover_products():
    """Full pipeline: trends → Amazon → CSV fallback → return products."""
    logger.info("=" * 50)
    logger.info("MODULE 1 — TREND SNIPER: Starting product discovery")
    logger.info("=" * 50)

    keywords = fetch_trending_keywords()
    logger.info("Trending keywords: %s", keywords[:5])

    all_products = []
    for kw in keywords:
        amazon_results = search_amazon_products(kw, max_results=2)
        if amazon_results:
            all_products.extend(amazon_results)
        else:
            csv_results = load_products_from_csv(kw)
            all_products.extend(csv_results)
        if len(all_products) >= DAILY_PRODUCT_LIMIT:
            break

    if not all_products:
        logger.info("No API results. Loading all from CSV fallback.")
        all_products = load_products_from_csv()
        random.shuffle(all_products)

    seen = set()
    unique = []
    for p in all_products:
        if p.product_name not in seen:
            seen.add(p.product_name)
            unique.append(p)

    result = unique[:DAILY_PRODUCT_LIMIT]
    logger.info("Trend Sniper complete. Returning %d products.", len(result))
    for p in result:
        logger.info("  -> %s ($%.2f) [%s]", p.product_name, p.price, p.category)
    return result

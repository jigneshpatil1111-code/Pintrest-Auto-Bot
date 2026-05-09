# 🏗️ Affiliate Marketing Business Machine — Architecture

## System Overview

A fully autonomous pipeline that discovers trending products, generates AI-powered marketing content, syndicates posts across Pinterest / Instagram / Twitter, and visualizes performance through a real-time Streamlit dashboard.

---

## Folder Structure

```
Pinterest-Auto-Bot/
│
├── architecture.md          # You are here — system blueprint
├── .env.example             # Template for all required API keys
├── .env                     # Your actual secrets (git-ignored)
├── requirements.txt         # Python dependencies
├── products.csv             # Fallback product catalogue
│
├── config.py                # Centralised configuration & env loader
├── database.py              # SQLite schema + CRUD helpers
├── main.py                  # Entry-point — runs the full pipeline once
├── scheduler.py             # APScheduler — daily 10:00 AM automation
├── dashboard.py             # Streamlit "Live Command Center"
│
├── modules/
│   ├── __init__.py
│   ├── trend_sniper.py      # Module 1 — Google/Pinterest trend discovery
│   ├── content_engine.py    # Module 2 — AI text + image generation
│   └── social_syndication.py# Module 3 — Pinterest / Instagram / Twitter posting
│
├── assets/
│   └── generated/           # AI-generated product images stored here
│
└── logs/
    └── app.log              # Rotating application log file
```

---

## Module Responsibilities

### Module 1 — Trend Sniper (`modules/trend_sniper.py`)
| Step | Action |
|------|--------|
| 1 | Query **Google Trends** (pytrends) for today's rising keywords in chosen categories |
| 2 | Optionally query **Pinterest Trends** RSS feed |
| 3 | Search **Amazon PA-API** for top-rated products matching those keywords |
| 4 | **Fallback**: if Amazon API is unavailable, load from `products.csv` |
| 5 | Return a list of `TrendProduct` dataclass objects |

### Module 2 — AI Content Engine (`modules/content_engine.py`)
| Step | Action |
|------|--------|
| 1 | Send product details to **Gemini / OpenAI** → receive SEO title, description, hashtags, captions |
| 2 | Send an image prompt to **DALL-E 3 / OpenAI** → receive a photorealistic lifestyle image |
| 3 | Save image to `assets/generated/` |
| 4 | Log estimated API cost to `api_costs` table |

### Module 3 — Social Syndication (`modules/social_syndication.py`)
| Step | Action |
|------|--------|
| 1 | Upload pin to **Pinterest** (image + title + description + affiliate link) |
| 2 | Post to **Instagram** via Graph API (image + caption) |
| 3 | Post to **Twitter/X** via API v2 (image + short caption + link) |
| 4 | Handle rate-limits with exponential back-off |
| 5 | Log success / failure to `daily_logs` table |

### Module 4 — Database & Scheduler (`database.py` + `scheduler.py`)
| Table | Purpose |
|-------|---------|
| `daily_logs` | One row per post attempt — platform, status, error message, timestamp |
| `api_costs` | Per-call cost tracking — model, endpoint, tokens/images, cost_usd |
| `analytics_data` | Periodic snapshots from Pinterest Analytics API |
| `posted_products` | Full history of every product posted with image path, links, content |

The **APScheduler** `CronTrigger` fires the pipeline at **10:00 AM daily**.

### Module 5 — Live Command Center (`dashboard.py`)
| Widget | Data Source |
|--------|-------------|
| 🟢 System Health | Latest `daily_logs` row |
| 💰 API Cost Tracker | Aggregated `api_costs` (daily / monthly) |
| 📊 Live Metrics | Pinterest Analytics API → impressions, saves, clicks |
| 🏆 Top Leaderboard | Top 5 pins by clicks/saves |
| 📋 Recent Activity | Last 10 rows from `posted_products` |

---

## Data Flow Diagram

```mermaid
graph LR
    A[Google Trends / Pinterest] -->|keywords| B[Amazon PA-API / CSV]
    B -->|product list| C[Gemini / OpenAI - Text]
    B -->|product list| D[DALL-E 3 - Image]
    C -->|title, desc, caption| E[Social Syndication]
    D -->|image file| E
    E -->|Pinterest API| F[Pinterest]
    E -->|Instagram Graph API| G[Instagram]
    E -->|Twitter API v2| H[Twitter / X]
    E -->|logs| I[(SQLite DB)]
    I -->|queries| J[Streamlit Dashboard]
```

---

## Getting Started

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy and fill in your API keys
copy .env.example .env

# 3. Run the pipeline once (manual test)
python main.py

# 4. Start the scheduler (runs daily at 10 AM)
python scheduler.py

# 5. Launch the dashboard
streamlit run dashboard.py
```

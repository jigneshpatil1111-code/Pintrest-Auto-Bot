"""
scheduler.py — Module 4: APScheduler automation.
Runs the full pipeline daily at the configured time.
Usage: python scheduler.py
"""

import signal
import sys
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from config import logger, TIMEZONE, SCHEDULE_HOUR, SCHEDULE_MINUTE
from main import run_pipeline


def create_scheduler() -> BlockingScheduler:
    """Create and configure the APScheduler instance."""
    scheduler = BlockingScheduler(timezone=TIMEZONE)

    # Main daily job
    scheduler.add_job(
        func=run_pipeline,
        trigger=CronTrigger(
            hour=SCHEDULE_HOUR,
            minute=SCHEDULE_MINUTE,
            timezone=TIMEZONE,
        ),
        id="daily_affiliate_pipeline",
        name="Daily Affiliate Marketing Pipeline",
        replace_existing=True,
        misfire_grace_time=3600,  # Allow 1 hour late execution
    )

    logger.info(
        "Scheduler configured: pipeline will run daily at %02d:%02d (%s)",
        SCHEDULE_HOUR, SCHEDULE_MINUTE, TIMEZONE,
    )

    return scheduler


def graceful_shutdown(signum, frame):
    """Handle shutdown signals gracefully."""
    logger.info("Shutdown signal received. Stopping scheduler...")
    sys.exit(0)


def main():
    """Start the scheduler and keep it running."""
    logger.info("=" * 60)
    logger.info("  AFFILIATE MARKETING BOT — SCHEDULER STARTING")
    logger.info("=" * 60)
    logger.info("  Schedule: Daily at %02d:%02d %s", SCHEDULE_HOUR, SCHEDULE_MINUTE, TIMEZONE)
    logger.info("  Press Ctrl+C to stop")
    logger.info("=" * 60)

    # Register signal handlers
    signal.signal(signal.SIGINT, graceful_shutdown)
    signal.signal(signal.SIGTERM, graceful_shutdown)

    scheduler = create_scheduler()

    # Print next run time
    jobs = scheduler.get_jobs()
    for job in jobs:
        logger.info("Next run: %s", job.next_run_time)

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")


if __name__ == "__main__":
    main()

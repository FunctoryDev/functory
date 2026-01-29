"""
Pipeline Scheduler.
Runs the pipeline at configured intervals.
"""

import asyncio
import json
import logging
import os
import signal
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import yaml

from .pipeline import ZombieBlogPipeline, PipelineStats

logger = logging.getLogger(__name__)


class PipelineScheduler:
    """
    Background scheduler for running the pipeline.
    Runs at configured intervals (default: 4 hours).
    """

    def __init__(self, config_path: str = None):
        self.config = self._load_config(config_path)

        # Scheduling settings
        scraping_config = self.config.get("scraping", {})
        self.interval_hours = scraping_config.get("interval_hours", 4)
        self.interval_seconds = self.interval_hours * 3600

        # Generation settings
        generation_config = self.config.get("generation", {})
        self.max_articles_per_run = generation_config.get("max_articles_per_day", 10)

        # Publication settings
        publication_config = self.config.get("publication", {})
        self.auto_publish = publication_config.get("auto_publish", False)

        # State
        self._running = False
        self._shutdown_event = asyncio.Event()
        self._run_count = 0
        self._last_run: Optional[datetime] = None
        self._last_stats: Optional[PipelineStats] = None
        self._errors: list = []

        # Status file
        self.status_file = Path(os.path.dirname(__file__)) / ".." / "scheduler_status.json"

    def _load_config(self, config_path: str = None) -> dict:
        """Load configuration."""
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(__file__),
                "..", "config", "pipeline_config.yaml"
            )

        try:
            with open(config_path, "r") as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            return {}

    async def start(self):
        """Start the scheduler."""
        logger.info(f"Starting scheduler (interval: {self.interval_hours}h)")
        self._running = True
        self._setup_signal_handlers()

        # Load previous state
        self._load_status()

        try:
            while self._running:
                # Run pipeline
                await self._run_pipeline()

                # Wait for next run or shutdown
                logger.info(f"Next run in {self.interval_hours} hours")
                try:
                    await asyncio.wait_for(
                        self._shutdown_event.wait(),
                        timeout=self.interval_seconds
                    )
                    # Shutdown was triggered
                    break
                except asyncio.TimeoutError:
                    # Normal timeout, continue to next run
                    pass

        except Exception as e:
            logger.error(f"Scheduler error: {e}")
            self._errors.append(str(e))

        finally:
            self._save_status()
            logger.info("Scheduler stopped")

    def stop(self):
        """Stop the scheduler gracefully."""
        logger.info("Stopping scheduler...")
        self._running = False
        self._shutdown_event.set()

    async def _run_pipeline(self):
        """Run a single pipeline execution."""
        self._run_count += 1
        self._last_run = datetime.utcnow()

        logger.info(f"Starting pipeline run #{self._run_count}")

        pipeline = ZombieBlogPipeline()
        try:
            stats = await pipeline.run_full_pipeline(
                max_articles=self.max_articles_per_run,
                auto_publish=self.auto_publish,
            )
            self._last_stats = stats

            if stats.errors:
                self._errors.extend(stats.errors[-5:])  # Keep last 5 errors

            logger.info(f"Pipeline run #{self._run_count} completed")

        except Exception as e:
            logger.error(f"Pipeline run #{self._run_count} failed: {e}")
            self._errors.append(str(e))

        finally:
            pipeline.close()
            self._save_status()

    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        def handle_signal(signum, frame):
            logger.info(f"Received signal {signum}")
            self.stop()

        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)

    def _save_status(self):
        """Save scheduler status to file."""
        status = {
            "running": self._running,
            "run_count": self._run_count,
            "last_run": self._last_run.isoformat() if self._last_run else None,
            "last_stats": self._last_stats.to_dict() if self._last_stats else None,
            "interval_hours": self.interval_hours,
            "auto_publish": self.auto_publish,
            "recent_errors": self._errors[-10:],
            "updated_at": datetime.utcnow().isoformat(),
        }

        try:
            with open(self.status_file, "w") as f:
                json.dump(status, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save status: {e}")

    def _load_status(self):
        """Load previous scheduler status."""
        try:
            if self.status_file.exists():
                with open(self.status_file, "r") as f:
                    status = json.load(f)
                    self._run_count = status.get("run_count", 0)
                    if status.get("last_run"):
                        self._last_run = datetime.fromisoformat(status["last_run"])
                    logger.info(f"Loaded previous state: {self._run_count} runs")
        except Exception as e:
            logger.warning(f"Failed to load status: {e}")

    def get_status(self) -> dict:
        """Get current scheduler status."""
        return {
            "running": self._running,
            "run_count": self._run_count,
            "last_run": self._last_run.isoformat() if self._last_run else None,
            "next_run": (
                (self._last_run.timestamp() + self.interval_seconds)
                if self._last_run else None
            ),
            "interval_hours": self.interval_hours,
            "auto_publish": self.auto_publish,
        }


async def run_scheduler():
    """Run the scheduler."""
    scheduler = PipelineScheduler()
    await scheduler.start()


def main():
    """Entry point for scheduler."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("scheduler.log"),
        ],
    )

    asyncio.run(run_scheduler())


if __name__ == "__main__":
    main()

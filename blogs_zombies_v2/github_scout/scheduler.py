"""
Module de planification des tâches pour GitHubRepoScout
Exécute automatiquement le scouting selon un calendrier défini
"""
import logging
import signal
import sys
from datetime import datetime
from typing import Callable, Optional

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from config import SCHEDULE_HOUR, SCHEDULE_DAY
from cli import CLI

logger = logging.getLogger(__name__)


class ScoutScheduler:
    """Planificateur de tâches pour le scouting GitHub."""

    def __init__(self):
        self.scheduler = BlockingScheduler()
        self.cli = CLI()
        self._setup_signal_handlers()

    def _setup_signal_handlers(self):
        """Configure les handlers pour arrêt propre."""
        signal.signal(signal.SIGINT, self._shutdown)
        signal.signal(signal.SIGTERM, self._shutdown)

    def _shutdown(self, signum, frame):
        """Arrête le scheduler proprement."""
        logger.info("Arrêt du scheduler...")
        self.scheduler.shutdown(wait=False)
        sys.exit(0)

    def run_scout_job(self, period: str = "daily", quick: bool = False):
        """
        Job de scouting à exécuter selon le planning.

        Args:
            period: Période trending (daily, weekly, monthly)
            quick: Analyse rapide ou complète
        """
        logger.info(f"Démarrage du job de scouting ({period})...")
        start_time = datetime.now()

        try:
            self.cli.trending(period=period, quick=quick)
            duration = (datetime.now() - start_time).total_seconds()
            logger.info(f"Job terminé en {duration:.1f}s")
        except Exception as e:
            logger.error(f"Erreur pendant le job: {e}", exc_info=True)

    def add_daily_job(self, hour: int = SCHEDULE_HOUR):
        """
        Ajoute un job quotidien.

        Args:
            hour: Heure d'exécution (0-23)
        """
        self.scheduler.add_job(
            func=lambda: self.run_scout_job(period="daily", quick=True),
            trigger=CronTrigger(hour=hour, minute=0),
            id="daily_scout",
            name="Daily GitHub Scout",
            replace_existing=True
        )
        logger.info(f"Job quotidien programmé à {hour}:00")

    def add_weekly_job(self, day: str = SCHEDULE_DAY, hour: int = SCHEDULE_HOUR):
        """
        Ajoute un job hebdomadaire (analyse complète).

        Args:
            day: Jour de la semaine (monday, tuesday, etc.)
            hour: Heure d'exécution
        """
        day_map = {
            "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
            "friday": 4, "saturday": 5, "sunday": 6
        }
        day_of_week = day_map.get(day.lower(), 0)

        self.scheduler.add_job(
            func=lambda: self.run_scout_job(period="weekly", quick=False),
            trigger=CronTrigger(day_of_week=day_of_week, hour=hour, minute=0),
            id="weekly_scout",
            name="Weekly GitHub Scout (Full Analysis)",
            replace_existing=True
        )
        logger.info(f"Job hebdomadaire programmé le {day} à {hour}:00")

    def add_custom_job(
        self,
        job_id: str,
        func: Callable,
        cron_expression: str = None,
        hour: int = None,
        minute: int = 0,
        day_of_week: str = None
    ):
        """
        Ajoute un job personnalisé.

        Args:
            job_id: Identifiant unique du job
            func: Fonction à exécuter
            cron_expression: Expression cron complète (prioritaire)
            hour: Heure d'exécution
            minute: Minute d'exécution
            day_of_week: Jour de la semaine (0-6 ou mon,tue,wed...)
        """
        if cron_expression:
            # Parser l'expression cron
            parts = cron_expression.split()
            if len(parts) >= 5:
                trigger = CronTrigger(
                    minute=parts[0] if parts[0] != "*" else None,
                    hour=parts[1] if parts[1] != "*" else None,
                    day=parts[2] if parts[2] != "*" else None,
                    month=parts[3] if parts[3] != "*" else None,
                    day_of_week=parts[4] if parts[4] != "*" else None
                )
            else:
                raise ValueError(f"Expression cron invalide: {cron_expression}")
        else:
            trigger = CronTrigger(
                hour=hour,
                minute=minute,
                day_of_week=day_of_week
            )

        self.scheduler.add_job(
            func=func,
            trigger=trigger,
            id=job_id,
            name=f"Custom Job: {job_id}",
            replace_existing=True
        )
        logger.info(f"Job personnalisé '{job_id}' ajouté")

    def list_jobs(self):
        """Liste tous les jobs programmés."""
        jobs = self.scheduler.get_jobs()
        if not jobs:
            print("Aucun job programmé.")
            return

        print("\nJobs programmés:")
        print("-" * 50)
        for job in jobs:
            # Compatible avec APScheduler 3.x et 4.x
            try:
                next_run_time = getattr(job, 'next_run_time', None)
                if next_run_time:
                    next_run = next_run_time.strftime("%Y-%m-%d %H:%M:%S")
                else:
                    next_run = "N/A"
            except Exception:
                next_run = "Scheduled"
            print(f"  [{job.id}] {job.name}")
            print(f"      Prochaine exécution: {next_run}")
            print()

    def remove_job(self, job_id: str):
        """Supprime un job."""
        try:
            self.scheduler.remove_job(job_id)
            logger.info(f"Job '{job_id}' supprimé")
        except Exception as e:
            logger.error(f"Erreur suppression job: {e}")

    def run_now(self, period: str = "daily", quick: bool = True):
        """Exécute immédiatement un scouting."""
        self.run_scout_job(period=period, quick=quick)

    def start(self):
        """Démarre le scheduler (bloquant)."""
        logger.info("Démarrage du scheduler...")
        print("\nScheduler démarré. Ctrl+C pour arrêter.\n")
        self.list_jobs()
        try:
            self.scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            logger.info("Scheduler arrêté.")


def run_scheduler(
    daily: bool = True,
    weekly: bool = True,
    daily_hour: int = SCHEDULE_HOUR,
    weekly_day: str = SCHEDULE_DAY,
    weekly_hour: int = SCHEDULE_HOUR
):
    """
    Fonction utilitaire pour démarrer le scheduler avec configuration.

    Args:
        daily: Activer le job quotidien
        weekly: Activer le job hebdomadaire
        daily_hour: Heure du job quotidien
        weekly_day: Jour du job hebdomadaire
        weekly_hour: Heure du job hebdomadaire
    """
    scheduler = ScoutScheduler()

    if daily:
        scheduler.add_daily_job(hour=daily_hour)

    if weekly:
        scheduler.add_weekly_job(day=weekly_day, hour=weekly_hour)

    scheduler.start()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Scheduler GitHubRepoScout")
    parser.add_argument("--daily-hour", type=int, default=SCHEDULE_HOUR,
                        help=f"Heure du job quotidien (défaut: {SCHEDULE_HOUR})")
    parser.add_argument("--weekly-day", default=SCHEDULE_DAY,
                        help=f"Jour du job hebdomadaire (défaut: {SCHEDULE_DAY})")
    parser.add_argument("--weekly-hour", type=int, default=SCHEDULE_HOUR,
                        help=f"Heure du job hebdomadaire (défaut: {SCHEDULE_HOUR})")
    parser.add_argument("--no-daily", action="store_true",
                        help="Désactiver le job quotidien")
    parser.add_argument("--no-weekly", action="store_true",
                        help="Désactiver le job hebdomadaire")
    parser.add_argument("--run-now", choices=["daily", "weekly"],
                        help="Exécuter immédiatement puis démarrer le scheduler")

    args = parser.parse_args()

    # Configurer logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    scheduler = ScoutScheduler()

    # Exécution immédiate si demandée
    if args.run_now:
        quick = args.run_now == "daily"
        scheduler.run_now(period=args.run_now, quick=quick)

    # Ajouter les jobs
    if not args.no_daily:
        scheduler.add_daily_job(hour=args.daily_hour)

    if not args.no_weekly:
        scheduler.add_weekly_job(day=args.weekly_day, hour=args.weekly_hour)

    # Démarrer
    scheduler.start()

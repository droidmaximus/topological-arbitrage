"""
WINDOWS TASK SCHEDULER SCRIPT
==============================
Helper script for running live paper trading with Windows Task Scheduler.

Setup Instructions:
-------------------
1. Open Task Scheduler (taskschd.msc)
2. Create Basic Task:
   - Name: "Live Paper Trading Daily Update"
   - Trigger: Daily at market close (e.g., 4:30 PM EST)
   - Action: Start a program
     - Program: C:\Users\ASUS\Documents\dsml\fuckass\.venv\Scripts\python.exe
     - Arguments: "C:\Users\ASUS\Documents\dsml\fuckass\schedule_live_trading.py"
     - Start in: C:\Users\ASUS\Documents\dsml\fuckass

Alternative: Use this script directly
--------------------------------------
python schedule_live_trading.py

Or run as Windows service (24/7 daemon):
python schedule_live_trading.py --daemon
"""

import schedule
import time
import subprocess
import logging
from datetime import datetime
from pathlib import Path
import argparse
import sys

# Setup logging
log_dir = Path('live_trading_logs')
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'scheduler.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def run_daily_update():
    """Execute the daily trading update."""
    logger.info("="*60)
    logger.info("SCHEDULED TASK: Running daily update")
    logger.info("="*60)
    
    try:
        # Get the virtual environment python
        venv_python = Path(__file__).parent / '.venv' / 'Scripts' / 'python.exe'
        
        if not venv_python.exists():
            # Fallback to system python
            venv_python = 'python'
            logger.warning("Virtual environment not found, using system python")
        
        # Run the live trading script
        script_path = Path(__file__).parent / 'live_paper_trading.py'
        
        result = subprocess.run(
            [str(venv_python), str(script_path)],
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        # Log output
        if result.stdout:
            logger.info(f"Output:\n{result.stdout}")
        
        if result.returncode != 0:
            logger.error(f"Script failed with return code {result.returncode}")
            if result.stderr:
                logger.error(f"Error output:\n{result.stderr}")
        else:
            logger.info("✅ Daily update completed successfully")
        
    except subprocess.TimeoutExpired:
        logger.error("⏱️ Script timeout (>5 minutes)")
    except Exception as e:
        logger.error(f"❌ Failed to run daily update: {e}")
    
    logger.info("="*60 + "\n")


def run_daemon_mode():
    """Run as a continuous daemon process."""
    logger.info("="*60)
    logger.info("DAEMON MODE: Starting continuous scheduler")
    logger.info("="*60)
    
    # Schedule daily run at 4:30 PM (after market close)
    schedule.every().day.at("16:30").do(run_daily_update)
    
    logger.info("📅 Scheduled: Daily at 4:30 PM EST")
    logger.info("⏳ Waiting for next run...")
    logger.info("Press Ctrl+C to stop\n")
    
    try:
        while True:
            schedule.run_pending()
            time.sleep(60)  # Check every minute
    except KeyboardInterrupt:
        logger.info("\n👋 Scheduler stopped by user")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Live Paper Trading Scheduler')
    parser.add_argument(
        '--daemon',
        action='store_true',
        help='Run as continuous daemon (24/7 process)'
    )
    parser.add_argument(
        '--now',
        action='store_true',
        help='Run update immediately (for testing)'
    )
    
    args = parser.parse_args()
    
    if args.now:
        logger.info("Running update NOW (test mode)")
        run_daily_update()
    elif args.daemon:
        run_daemon_mode()
    else:
        # Single run (for Task Scheduler)
        run_daily_update()


if __name__ == "__main__":
    main()

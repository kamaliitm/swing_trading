#!/usr/bin/env python3
"""
Executable script for pool creation job.
Invoked by cron at 4:30 PM IST on weekdays.
"""

import sys
import os
from datetime import datetime
import pytz
import logging
from logging.handlers import TimedRotatingFileHandler

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.pool_creation_job import create_pool


def setup_logging():
    """Setup logging with daily rotation."""
    # Create logs directory if it doesn't exist
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(log_dir, 'pool_creation.log')
    
    # Configure logging with daily rotation
    # Rotate at midnight, keep 30 days of logs
    handler = TimedRotatingFileHandler(
        log_file,
        when='midnight',
        interval=1,
        backupCount=30,
        encoding='utf-8'
    )
    
    # Set format
    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    handler.setFormatter(formatter)
    
    # Configure root logger
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    
    # Also log to stdout for cron output
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    return logger


def is_trading_day() -> bool:
    """
    Check if today is a trading day (weekday, not a holiday).
    For now, we only check if it's a weekday.
    In production, you would also check against a holiday calendar.
    """
    ist = pytz.timezone('Asia/Kolkata')
    now_ist = datetime.now(ist)
    
    # Check if it's a weekday (Monday=0, Sunday=6)
    is_weekday = now_ist.weekday() < 5
    
    return is_weekday


def main():
    """Main entry point for the script."""
    # Setup logging
    logger = setup_logging()
    
    ist = pytz.timezone('Asia/Kolkata')
    now_ist = datetime.now(ist)
    
    logger.info(f"Pool Creation Job - Started at {now_ist.strftime('%Y-%m-%d %H:%M:%S IST')}")
    
    # Validate it's a trading day
    if not is_trading_day():
        logger.info(f"Today is not a trading day. Skipping pool creation.")
        sys.exit(0)
    
    try:
        # Run the pool creation job
        result_df = create_pool()
        
        logger.info(f"Pool Creation Job - Completed at {datetime.now(ist).strftime('%Y-%m-%d %H:%M:%S IST')}")
        sys.exit(0)
    
    except Exception as e:
        logger.error(f"Error in pool creation job: {e}")
        import traceback
        logger.error(traceback.format_exc())
        sys.exit(1)


if __name__ == "__main__":
    main()


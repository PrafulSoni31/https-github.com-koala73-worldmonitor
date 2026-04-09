#!/usr/bin/env python3
"""
Shadow Trader - Main Runner
Entry point for the full trading intelligence system.
Called by cron job every hour to process news, generate alerts, and deliver to Telegram.
"""

import sys
import os
import logging
from datetime import datetime

# Ensure required directories exist before anything else
os.makedirs('logs', exist_ok=True)
os.makedirs('data', exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler('logs/shadow_trader.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Add paths for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'analysis'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'alerts'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scrapers'))

from alert_engine import ShadowTraderAlertEngine
from telegram_bridge import TelegramBridge


def main():
    """Main Shadow Trader execution cycle"""
    print("SHADOW TRADER - MAIN EXECUTION CYCLE")
    print("=" * 60)
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 60)

    # Step 1: Verify data streams
    print("\n[1/4] Verifying data streams...")
    try:
        log_file = "logs/raw_feeds.jsonl"
        if os.path.exists(log_file):
            with open(log_file, 'r') as f:
                lines = sum(1 for _ in f)
            print(f"      OK Raw feeds active: {lines} entries")
        else:
            print(f"      WARN No raw feed data found at {log_file}")
            print(f"      TIP  Run: python scrapers/commodity_scout.py")
    except Exception as e:
        logger.error(f"Error reading raw feeds: {e}")
        print(f"      ERROR reading raw feeds: {e}")

    # Step 2: Process alerts
    print("\n[2/4] Processing volatility signals...")
    engine = None
    alerts = []
    try:
        engine = ShadowTraderAlertEngine()
        alerts = engine.process_news_cycle()
        if alerts:
            print(f"      OK Generated {len(alerts)} volatility signal(s)")
            for alert in alerts:
                print(f"        - {alert.asset}: {alert.alert_level}")
        else:
            print(f"      INFO No high-probability signals detected")
    except Exception as e:
        logger.error(f"Error in alert processing: {e}")
        print(f"      ERROR Alert processing failed: {e}")

    # Step 3: Deliver to Telegram
    print("\n[3/4] Delivering alerts to Telegram...")
    bridge = None
    try:
        bridge = TelegramBridge()
        sent = bridge.send_pending_alerts()
        if sent > 0:
            print(f"      OK Delivered {sent} alert(s) to Telegram")
        else:
            print(f"      INFO No pending alerts to deliver")
    except Exception as e:
        logger.error(f"Error in Telegram delivery: {e}")
        print(f"      ERROR Telegram delivery failed: {e}")

    # Step 4: Status report
    print("\n[4/4] System status...")
    try:
        if bridge:
            stats = bridge.get_delivery_stats()
            print(f"      Total alerts delivered (all time): {stats['total_delivered']}")
            print(f"      Critical: {stats['by_level']['CRITICAL']} | "
                  f"High: {stats['by_level']['HIGH']} | "
                  f"Medium: {stats['by_level']['MEDIUM']}")
    except Exception as e:
        logger.error(f"Error fetching delivery stats: {e}")

    print("\n" + "=" * 60)
    print("CYCLE COMPLETE - The Shadow Trader watches.")
    print("=" * 60)


if __name__ == "__main__":
    main()

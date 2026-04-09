#!/usr/bin/env python3
"""
Shadow Trader - Telegram Alert Bridge
Delivers high-priority volatility alerts via Telegram Bot API.

Required environment variables:
    TELEGRAM_BOT_TOKEN  - Bot token from @BotFather
    TELEGRAM_CHAT_ID    - Target chat/user ID to receive alerts
"""

import json
import os
import urllib.request
import urllib.error
from datetime import datetime
from typing import List, Dict, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID', '')


class TelegramBridge:
    """
    Bridges the Shadow Trader alert engine to Telegram delivery.
    Reads from logs/alert_history.jsonl and delivers high-priority alerts
    via the Telegram Bot API.
    """

    def __init__(self):
        self.alert_history_file = "logs/alert_history.jsonl"
        self.delivery_log_file = "logs/telegram_delivered.jsonl"
        self.bot_token = TELEGRAM_BOT_TOKEN
        self.target_chat_id = TELEGRAM_CHAT_ID
        self.min_alert_level = "MEDIUM"

        os.makedirs('logs', exist_ok=True)

        if not self.bot_token:
            print("      WARN TELEGRAM_BOT_TOKEN not set — alerts logged locally only.")
        if not self.target_chat_id:
            print("      WARN TELEGRAM_CHAT_ID not set — alerts logged locally only.")

    # ------------------------------------------------------------------
    # Telegram API
    # ------------------------------------------------------------------

    def _send_telegram_message(self, text: str) -> bool:
        """Send a message via Telegram Bot API. Returns True on success."""
        if not self.bot_token or not self.target_chat_id:
            return False

        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = json.dumps({
            "chat_id": self.target_chat_id,
            "text": text,
            "parse_mode": "Markdown"
        }).encode('utf-8')

        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                result = json.loads(response.read().decode('utf-8'))
                return result.get('ok', False)
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8')
            print(f"      ERROR Telegram API {e.code}: {error_body}")
            return False
        except urllib.error.URLError as e:
            print(f"      ERROR Network error sending to Telegram: {e.reason}")
            return False

    # ------------------------------------------------------------------
    # Alert management
    # ------------------------------------------------------------------

    def get_undelivered_alerts(self) -> List[Dict]:
        """Return alerts that haven't been delivered yet."""
        if not os.path.exists(self.alert_history_file):
            return []

        # Collect already-delivered timestamps
        delivered_timestamps = set()
        if os.path.exists(self.delivery_log_file):
            with open(self.delivery_log_file, 'r') as f:
                for line in f:
                    try:
                        entry = json.loads(line.strip())
                        delivered_timestamps.add(entry.get('alert_timestamp'))
                    except json.JSONDecodeError:
                        continue

        level_priority = {'LOW': 1, 'MEDIUM': 2, 'HIGH': 3, 'CRITICAL': 4}
        min_priority = level_priority.get(self.min_alert_level, 2)

        undelivered = []
        with open(self.alert_history_file, 'r') as f:
            for line in f:
                try:
                    alert = json.loads(line.strip())
                    # Fix: compare alert['timestamp'] (not 'alert_timestamp') against delivered set
                    if alert['timestamp'] not in delivered_timestamps:
                        if level_priority.get(alert['alert_level'], 0) >= min_priority:
                            undelivered.append(alert)
                except json.JSONDecodeError:
                    continue

        return undelivered

    def format_telegram_message(self, alert: Dict) -> str:
        """Format alert for Telegram delivery."""
        return alert.get('formatted_message', self._fallback_format(alert))

    def _fallback_format(self, alert: Dict) -> str:
        """Fallback formatter when formatted_message is missing."""
        emoji_map = {'LOW': 'INFO', 'MEDIUM': 'WARN', 'HIGH': 'HIGH', 'CRITICAL': 'CRIT'}
        level = alert.get('alert_level', 'LOW')
        timestamp_str = datetime.fromtimestamp(alert['timestamp']).strftime('%H:%M UTC')

        return (
            f"*SHIVA ALERT: {alert['asset']}*\n\n"
            f"*Level:* {level}\n"
            f"*Time:* {timestamp_str}\n\n"
            f"*Price Action:* {alert['price_change_pct']:+.2f}%\n"
            f"*Sentiment Score:* {alert['sentiment_score']:.2f}/1.0\n"
            f"*Volume Spike:* {'YES' if alert.get('volume_spike') else 'No'}\n\n"
            f"*Triggers:*\n{alert.get('trigger_reason', 'Market anomaly detected')}\n\n"
            f"_The Shadow Trader has spoken._"
        )

    def mark_as_delivered(self, alert: Dict):
        """Record that an alert has been processed."""
        delivery_entry = {
            'alert_timestamp': alert['timestamp'],   # stored key used for dedup lookup
            'delivered_at': datetime.now().timestamp(),
            'target_chat_id': self.target_chat_id,
            'alert_level': alert['alert_level'],
            'asset': alert['asset']
        }
        with open(self.delivery_log_file, 'a') as f:
            f.write(json.dumps(delivery_entry) + '\n')

    def send_pending_alerts(self) -> int:
        """Send all undelivered alerts via Telegram Bot API."""
        alerts = self.get_undelivered_alerts()
        sent_count = 0

        for alert in alerts:
            message = self.format_telegram_message(alert)
            success = self._send_telegram_message(message)

            if success:
                print(f"      OK  Sent [{alert['alert_level']}] {alert['asset']} alert")
            else:
                # Credentials missing or send failed — log locally so it isn't retried
                print(f"      FALLBACK Alert (Telegram not configured):")
                print(f"{'=' * 60}")
                print(message)
                print(f"{'=' * 60}")

            self.mark_as_delivered(alert)
            sent_count += 1

        return sent_count

    def get_delivery_stats(self) -> Dict:
        """Return cumulative delivery statistics."""
        stats = {
            'total_delivered': 0,
            'by_level': {'CRITICAL': 0, 'HIGH': 0, 'MEDIUM': 0, 'LOW': 0},
            'last_delivery': None
        }

        if not os.path.exists(self.delivery_log_file):
            return stats

        with open(self.delivery_log_file, 'r') as f:
            for line in f:
                try:
                    entry = json.loads(line.strip())
                    stats['total_delivered'] += 1
                    level = entry.get('alert_level', 'LOW')
                    if level in stats['by_level']:
                        stats['by_level'][level] += 1
                    delivered_at = entry.get('delivered_at')
                    if delivered_at and (
                        stats['last_delivery'] is None
                        or delivered_at > stats['last_delivery']
                    ):
                        stats['last_delivery'] = delivered_at
                except json.JSONDecodeError:
                    continue

        return stats


def main():
    print("Shadow Trader - Telegram Alert Bridge\n")
    bridge = TelegramBridge()

    pending = bridge.get_undelivered_alerts()
    print(f"Pending alerts to deliver: {len(pending)}")

    if pending:
        sent = bridge.send_pending_alerts()
        print(f"Processed {sent} alert(s)")
    else:
        print("No pending alerts. All caught up!")

    stats = bridge.get_delivery_stats()
    print(f"\nDelivery Statistics:")
    print(f"  Total:    {stats['total_delivered']}")
    print(f"  Critical: {stats['by_level']['CRITICAL']}")
    print(f"  High:     {stats['by_level']['HIGH']}")
    print(f"  Medium:   {stats['by_level']['MEDIUM']}")
    if stats['last_delivery']:
        last_time = datetime.fromtimestamp(stats['last_delivery']).strftime('%H:%M:%S UTC')
        print(f"  Last:     {last_time}")


if __name__ == "__main__":
    main()

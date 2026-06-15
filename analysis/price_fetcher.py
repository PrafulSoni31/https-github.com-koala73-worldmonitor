#!/usr/bin/env python3
"""
Shadow Trader - Price Feed Fetcher
Fetches commodity prices. Currently uses simulated data; see fetch_live_price()
for the hook to wire in a real API key (GoldAPI, Metals-API, etc.).

Environment variables (optional, for live feeds):
    COMMODITIES_API_KEY  - API key for live price data
"""

import json
import os
from datetime import datetime
from typing import Optional, Dict
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import urllib.request
    import urllib.error
    _HAS_URLLIB = True
except ImportError:
    _HAS_URLLIB = False

COMMODITIES_API_KEY = os.getenv('COMMODITIES_API_KEY', '')


@dataclass
class PriceData:
    asset: str
    symbol: str
    price: float
    change_24h: float
    change_pct_24h: float
    timestamp: float
    source: str
    volume_24h: Optional[float] = None


class PriceFeedFetcher:
    """Fetches commodity prices with a 5-minute in-memory cache."""

    def __init__(self):
        self._cache: Dict[str, PriceData] = {}
        self._cache_ts: Dict[str, float] = {}
        self.cache_ttl = 300  # seconds

    def _is_cache_valid(self, symbol: str) -> bool:
        if symbol not in self._cache_ts:
            return False
        return (datetime.now().timestamp() - self._cache_ts[symbol]) < self.cache_ttl

    def _cache_set(self, symbol: str, data: PriceData):
        self._cache[symbol] = data
        self._cache_ts[symbol] = datetime.now().timestamp()

    # ------------------------------------------------------------------
    # Live price hook — wire a real API here when ready
    # ------------------------------------------------------------------

    def fetch_live_price(self, symbol: str) -> Optional[PriceData]:
        """
        Attempt to fetch a live price from Metals-API (or equivalent).
        Returns None if the API key is not set or the request fails.
        """
        if not COMMODITIES_API_KEY or not _HAS_URLLIB:
            return None

        try:
            url = (
                f"https://metals-api.com/api/latest"
                f"?access_key={COMMODITIES_API_KEY}&base=USD&symbols={symbol}"
            )
            req = urllib.request.Request(url, headers={'User-Agent': 'ShadowTrader/1.0'})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            if not data.get('success'):
                return None
            rate = data['rates'].get(symbol)
            if rate is None:
                return None
            # Metals-API returns units per USD; invert for USD per unit
            price = 1 / rate
            return PriceData(
                asset=symbol,
                symbol=symbol,
                price=price,
                change_24h=0.0,
                change_pct_24h=0.0,
                timestamp=datetime.now().timestamp(),
                source="metals-api"
            )
        except Exception:
            return None

    # ------------------------------------------------------------------
    # Per-asset fetchers
    # ------------------------------------------------------------------

    def get_gold_price(self) -> Optional[PriceData]:
        """Fetch XAU/USD price."""
        if self._is_cache_valid('XAUUSD'):
            return self._cache['XAUUSD']

        live = self.fetch_live_price('XAU')
        if live:
            live.asset = "Gold"
            live.symbol = "XAUUSD"
            self._cache_set('XAUUSD', live)
            return live

        # Simulated fallback
        data = PriceData(
            asset="Gold", symbol="XAUUSD",
            price=2935.50, change_24h=12.30, change_pct_24h=0.42,
            timestamp=datetime.now().timestamp(), source="simulated"
        )
        self._cache_set('XAUUSD', data)
        return data

    def get_oil_price_wti(self) -> Optional[PriceData]:
        """Fetch WTI Crude price."""
        if self._is_cache_valid('USOIL'):
            return self._cache['USOIL']

        live = self.fetch_live_price('WTIOIL')
        if live:
            live.asset = "WTI Oil"
            live.symbol = "USOIL"
            self._cache_set('USOIL', live)
            return live

        # Simulated fallback
        data = PriceData(
            asset="WTI Oil", symbol="USOIL",
            price=70.45, change_24h=-1.55, change_pct_24h=-2.15,
            timestamp=datetime.now().timestamp(), source="simulated"
        )
        self._cache_set('USOIL', data)
        return data

    def get_oil_price_brent(self) -> Optional[PriceData]:
        """Fetch Brent Crude price."""
        if self._is_cache_valid('UKOIL'):
            return self._cache['UKOIL']

        live = self.fetch_live_price('BRENTOIL')
        if live:
            live.asset = "Brent Oil"
            live.symbol = "UKOIL"
            self._cache_set('UKOIL', live)
            return live

        # Simulated fallback
        data = PriceData(
            asset="Brent Oil", symbol="UKOIL",
            price=74.20, change_24h=-1.20, change_pct_24h=-1.59,
            timestamp=datetime.now().timestamp(), source="simulated"
        )
        self._cache_set('UKOIL', data)
        return data

    def get_all_prices(self) -> Dict[str, PriceData]:
        """Fetch all tracked commodity prices."""
        return {
            "XAUUSD": self.get_gold_price(),
            "USOIL":  self.get_oil_price_wti(),
            "UKOIL":  self.get_oil_price_brent(),
        }

    def format_price_report(self) -> str:
        """Generate a formatted price report string."""
        prices = self.get_all_prices()
        report = f"SHIVA PRICE PULSE — {datetime.now().strftime('%H:%M UTC')}\n\n"
        for symbol, data in prices.items():
            if data:
                arrow = "UP" if data.change_pct_24h > 0 else "DN"
                src   = f" [{data.source}]" if data.source == "simulated" else ""
                report += (
                    f"  [{arrow}] {data.asset} ({data.symbol}){src}\n"
                    f"       Price: ${data.price:.2f}\n"
                    f"       24h:   {data.change_24h:+.2f} ({data.change_pct_24h:+.2f}%)\n\n"
                )
        return report.rstrip()


def main():
    print("Shadow Trader - Price Feed Test\n")
    fetcher = PriceFeedFetcher()
    print(fetcher.format_price_report())

    prices = fetcher.get_all_prices()
    print("\nRaw data for mapper integration:")
    for symbol, data in prices.items():
        if data:
            print(f"  {symbol}: ${data.price:.2f} ({data.change_pct_24h:+.2f}%) [{data.source}]")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Shadow Trader - Sentiment Engine
Keyword-based sentiment scoring for commodity headlines.
Intended to be replaced by an LLM call in the High-Velocity Phase.
"""

import sys
import json


def analyze_sentiment(headline: str) -> float:
    """
    Score a headline from negative (bearish) to positive (bullish).
    Returns a float; positive = bullish, negative = bearish.
    """
    indicators = {
        "bullish": ["surge", "rise", "low supply", "cut", "demand spike", "rally"],
        "bearish": ["drop", "oversupply", "low demand", "plunge", "surplus", "recession"]
    }

    headline_lower = headline.lower()
    score = 0
    for word in indicators["bullish"]:
        if word in headline_lower:
            score += 1
    for word in indicators["bearish"]:
        if word in headline_lower:
            score -= 1

    return score


if __name__ == "__main__":
    test_headline = "OPEC announces supply cuts as global demand for Oil surges"
    result = analyze_sentiment(test_headline)
    print(f"Test Headline: {test_headline}")
    print(f"Base Sentiment Score: {result}")

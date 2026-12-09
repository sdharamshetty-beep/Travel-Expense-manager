"""Rule-based expense categorizer.

Keyword scoring (no ML, no API): the category whose keywords match the
description the most wins; ties go to the earlier category in the list.
It is deterministic, instant, works offline and is trivial to extend, which
is the right trade-off for short free-text like "uber to airport".
"""
from __future__ import annotations

import re

CATEGORIES: dict[str, list[str]] = {
    "Transport": [
        "flight", "airline", "airport", "taxi", "cab", "uber", "ola", "lyft", "bus", "train", "metro",
        "railway", "ticket", "fuel", "petrol", "diesel", "toll", "parking", "auto", "rickshaw", "ferry",
        "rental car", "bike rental", "scooter",
    ],
    "Accommodation": [
        "hotel", "hostel", "resort", "airbnb", "homestay", "stay", "lodge", "room", "villa", "booking",
        "check-in", "checkin", "guesthouse",
    ],
    "Food & Drinks": [
        "lunch", "dinner", "breakfast", "restaurant", "cafe", "coffee", "tea", "snack", "meal", "food",
        "pizza", "burger", "biryani", "thali", "street food", "bar", "beer", "juice", "bakery", "dhaba",
        "swiggy", "zomato", "groceries",
    ],
    "Sightseeing": [
        "museum", "fort", "temple", "entry", "admission", "guide", "tour", "safari", "park", "show",
        "trek", "trekking", "boat", "ride", "adventure", "activity", "sightseeing", "palace", "beach",
    ],
    "Shopping": [
        "shopping", "souvenir", "gift", "market", "mall", "clothes", "shirt", "bag", "handicraft",
        "jewellery", "jewelry", "shoes",
    ],
    "Health": [
        "pharmacy", "medicine", "doctor", "hospital", "clinic", "insurance", "sanitizer", "first aid",
    ],
    "Communication": [
        "sim", "data pack", "recharge", "roaming", "wifi", "wi-fi", "internet", "phone",
    ],
    "Other": [],
}

DEFAULT_CATEGORY = "Other"
PAYMENT_METHODS = ["Cash", "UPI", "Credit Card", "Debit Card", "Wallet", "Other"]


def suggest_category(description: str) -> str:
    """Return the best-matching category for a free-text description."""
    text = (description or "").lower()
    if not text.strip():
        return DEFAULT_CATEGORY
    words = set(re.findall(r"[a-z0-9\-]+", text))

    best, best_score = DEFAULT_CATEGORY, 0
    for category, keywords in CATEGORIES.items():
        score = 0
        for kw in keywords:
            # Multi-word keywords match as substrings, single words match whole tokens
            # so "bar" does not fire inside "barcelona".
            if (" " in kw and kw in text) or kw in words:
                score += 1
        if score > best_score:
            best, best_score = category, score
    return best

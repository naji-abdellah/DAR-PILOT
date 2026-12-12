"""Generates synthetic data for DarPilot.

Creates fictional real-estate listings in Morocco (Casablanca/Marrakech) in
the same database the app uses (DARPILOT_DB_PATH, default darpilot.db at the
repo root). Creates the tables first if needed.

Listings are shared round-robin among existing agent accounts, so each agent
sees listings on their dashboard. Create agents first with
``scripts/create_user.py --role agent``; without any, listings get no owner.

Rules:
- No real names or contact details.
- Prices in MAD.
- Neighborhoods appropriate for the cities.

Usage (from the repo root):
    python data/generate_listings.py
"""

from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from backend import repositories  # noqa: E402
from backend.database import init_db  # noqa: E402

# Data for generation
CITIES = {
    "Casablanca": ["Anfa", "Maarif", "Gauthier", "Sidi Maarouf"],
    "Marrakech": ["Gueliz", "Hivernage", "Medina", "Palmeraie"],
}
TYPES = ["Apartment", "Villa", "Studio", "Riad"]
ADJECTIVES = ["Charming", "Modern", "Spacious", "Renovated", "Bright"]

Listing = Tuple[str, str, int, str, str, str, str, Optional[int]]


def generate_listings(n: int = 100, agent_ids: Optional[List[int]] = None) -> List[Listing]:
    """Return ``n`` fictional listings, owners assigned round-robin from ``agent_ids``."""
    agent_ids = agent_ids or []
    listings: List[Listing] = []
    for i in range(n):
        city = random.choice(list(CITIES.keys()))
        neighborhood = random.choice(CITIES[city])
        p_type = random.choice(TYPES)
        title = f"{random.choice(ADJECTIVES)} {p_type} in {neighborhood}"
        price = random.randint(500000, 5000000)
        owner = agent_ids[i % len(agent_ids)] if agent_ids else None
        listings.append((
            title,
            f"Beautiful {p_type.lower()} located in {neighborhood}, {city}.",
            price,
            city,
            neighborhood,
            p_type,
            "available",
            owner,
        ))
    return listings


def populate_db(n: int = 100) -> int:
    """Insert ``n`` listings unless some already exist. Returns how many were inserted."""
    init_db()
    if repositories.get_all_listings():
        print("Listings already exist. Skipping population.")
        return 0

    agent_ids = repositories.get_user_ids_by_role("agent")
    if not agent_ids:
        print("No agent accounts found: listings will have no owner. "
              "Create one with scripts/create_user.py --role agent, then delete "
              "darpilot.db and run this again.")

    for listing in generate_listings(n, agent_ids):
        repositories.create_listing(*listing)
    print(f"Inserted {n} synthetic listings"
          + (f", shared among {len(agent_ids)} agent(s)." if agent_ids else "."))
    return n


if __name__ == "__main__":
    from dotenv import load_dotenv

    # Use the same DARPILOT_DB_PATH as the app (existing env wins).
    load_dotenv(REPO_ROOT / ".env")
    populate_db()

"""
RoomDrop Background Checker (Step 9)
Checks RVR Secaucus floor plans for newly available watched layouts
and sends a real push notification to your phone via ntfy.sh.

Uses only Python's built-in standard library (no pip install needed).
"""

import json
import os
import re
import urllib.request
from pathlib import Path

# ---- 1. Customize these settings ----
FLOORPLAN_URL = "https://map.liveatrvr.com/floorplans"
WATCHED_LAYOUTS = [
    "Residence G1A",
    "Residence A1",
    "Residence A2",
    # Add more layout names here, e.g.: "Residence A3", "Residence B"
]
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "roomdrop-rvr-alerts")
STATE_FILE = Path("seen.json")
# -------------------------------------


def fetch_html(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (compatible; RoomDropPersonalChecker/1.0)"
            )
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def find_available_layouts(html: str, watched: list[str]) -> list[str]:
    """
    Looks for each watched layout name near an 'Availability' or 'Available'
    marker while ignoring 'Contact for Availability' sections.
    Note: Some leasing pages load unit data dynamically with JavaScript;
    if RVR's raw HTML doesn't include live unit buttons, see the README note
    in the chat for inspecting the JSON feed.
    """
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)

    available = []
    for name in watched:
        pattern = re.compile(re.escape(name), re.IGNORECASE)
        for match in pattern.finditer(text):
            snippet = text[match.start() : match.start() + 300]
            has_contact_only = "contact for availability" in snippet.lower()
            has_available = (
                "apply now" in snippet.lower()
                or "availability for " + name.lower() in snippet.lower()
            )
            if has_available and not has_contact_only:
                available.append(name)
                break
    return available


def load_seen() -> set[str]:
    if not STATE_FILE.exists():
        return set()
    try:
        return set(json.loads(STATE_FILE.read_text()))
    except Exception:
        return set()


def save_seen(seen: set[str]) -> None:
    STATE_FILE.write_text(json.dumps(sorted(seen), indent=2))


def send_push(title: str, message: str, click_url: str) -> None:
    if not NTFY_TOPIC:
        raise ValueError("NTFY_TOPIC is empty.")
    req = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        method="POST",
        headers={
            "Title": title,
            "Click": click_url,
            "Priority": "high",
            "Tags": "house,bell",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        print(f"Push sent ({resp.status}): {title}")


def main() -> None:
    print(f"Checking {FLOORPLAN_URL} for {len(WATCHED_LAYOUTS)} layouts...")
    html = fetch_html(FLOORPLAN_URL)
    available = find_available_layouts(html, WATCHED_LAYOUTS)
    seen = load_seen()

    newly_available = [name for name in available if name not in seen]

    if newly_available:
        body = (
            f"Newly available at RVR (Secaucus, NJ): "
            f"{', '.join(newly_available)}. Tap to open floor plans."
        )
        send_push("RoomDrop: New Room Available!", body, FLOORPLAN_URL)
    else:
        print("No newly available watched layouts right now.")

    # Save current state so resolved/removed units can alert again later
    save_seen(set(available))


if __name__ == "__main__":
    main()
"""
RoomDrop Background Checker
Reads watched apartments, floor-plan URLs, layout names, and notifyMode from
watchlist.json (updated automatically by the RoomDrop web app's "Save Plan"
button) and sends real push notifications to your phone via ntfy.sh.

Uses only Python's built-in standard library (no pip install needed).
"""

import json
import os
import re
import urllib.request
from pathlib import Path

NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "roomdrop-rvr-alerts")
APP_URL = os.environ.get("APP_URL", "https://niupoyao-gg.github.io/Roomdrop/")
WATCHLIST_FILE = Path("watchlist.json")
STATE_FILE = Path("seen.json")

DEFAULT_TARGETS = [
    {
        "apartment": "RVR",
        "location": "Secaucus, NJ",
        "url": "https://map.liveatrvr.com/floorplans",
        "layouts": [
            "Residence G1A",
            "Residence A1",
            "Residence A2",
        ],
    }
]


def load_config() -> tuple[list[dict], str]:
    """Returns (targets, notify_mode). notify_mode is 'new_only' or 'every_check'."""
    if not WATCHLIST_FILE.exists():
        print("watchlist.json not found — using default RVR target.")
        return DEFAULT_TARGETS, "new_only"
    try:
        data = json.loads(WATCHLIST_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return DEFAULT_TARGETS, "new_only"
        notify_mode = data.get("notifyMode", "new_only")
        if notify_mode not in ("new_only", "every_check"):
            notify_mode = "new_only"
        targets = data.get("targets")
        if isinstance(targets, list) and len(targets) > 0:
            valid = [
                t for t in targets
                if isinstance(t, dict) and t.get("url") and t.get("layouts")
            ]
            return valid, notify_mode
        print("watchlist.json has no active targets — nothing to check.")
        return [], notify_mode
    except Exception as exc:
        print(f"Failed to read watchlist.json ({exc}) — using default target.")
        return DEFAULT_TARGETS, "new_only"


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
    """
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)

    available = []
    for name in watched:
        pattern = re.compile(re.escape(name), re.IGNORECASE)
        for match in pattern.finditer(text):
            snippet = text[match.start() : match.start() + 300].lower()
            has_contact_only = "contact for availability" in snippet
            has_available = (
                "apply now" in snippet
                or f"availability for {name.lower()}" in snippet
            )
            if has_available and not has_contact_only:
                available.append(name)
                break
    return available


def load_seen() -> set[str]:
    if not STATE_FILE.exists():
        return set()
    try:
        return set(json.loads(STATE_FILE.read_text(encoding="utf-8")))
    except Exception:
        return set()


def save_seen(seen: set[str]) -> None:
    STATE_FILE.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")


def send_push(title: str, message: str, listing_url: str = "") -> None:
    if not NTFY_TOPIC:
        raise ValueError("NTFY_TOPIC is empty.")
    headers = {
        "Title": title,
        "Click": APP_URL,
        "Priority": "high",
        "Tags": "house,bell",
    }
    if listing_url and listing_url.startswith("http"):
        headers["Actions"] = f"view, Open Listing, {listing_url}"
    req = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        method="POST",
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        print(f"Push sent ({resp.status}): {title}")


def main() -> None:
    targets, notify_mode = load_config()
    if not targets:
        return

    seen = load_seen()
    current_available: set[str] = set()
    any_new_sent = False
    checked_apts = 0
    checked_layouts = 0
    first_url = "https://map.liveatrvr.com/floorplans"

    for target in targets:
        apt = target.get("apartment", "Apartment")
        loc = target.get("location", "")
        url = target.get("url", "")
        layouts = [str(x) for x in target.get("layouts", []) if str(x).strip()]
        if not url.startswith("http") or not layouts:
            continue

        if checked_apts == 0:
            first_url = url
        checked_apts += 1
        checked_layouts += len(layouts)

        print(f"Checking {apt} ({url}) for {len(layouts)} layout(s)...")
        try:
            html = fetch_html(url)
        except Exception as exc:
            print(f"Skipping {apt} — fetch error: {exc}")
            continue

        available = find_available_layouts(html, layouts)
        newly_available = []
        for name in available:
            key = f"{apt}::{name}"
            current_available.add(key)
            if key not in seen:
                newly_available.append(name)

        if newly_available:
            place = f" ({loc})" if loc else ""
            body = (
                f"Newly available at {apt}{place}: "
                f"{', '.join(newly_available)}. Tap to open floor plans."
            )
            send_push("RoomDrop: New Room Available!", body, url)
            any_new_sent = True
        else:
            print(f"No newly available watched layouts at {apt}.")

    if notify_mode == "every_check" and not any_new_sent and checked_apts > 0:
        send_push(
            "RoomDrop Check Complete",
            (
                f"Checked {checked_apts} apartment(s) ({checked_layouts} layout(s)): "
                "no newly available rooms right now."
            ),
            first_url,
        )

    save_seen(current_available)

mm
if __name__ == "__main__":
    main()    main()

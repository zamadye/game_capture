#!/usr/bin/env python3
"""
live_capture.py — Live game capture + real-time analysis
Intercept network requests dan tampilkan pattern analysis setiap N spin.

Usage:
  python live_capture.py --url "https://game-url.com"
  python live_capture.py --url "https://game-url.com" --live-update 5
"""

import argparse
import json
import time
import datetime
import os
import sys
import threading

OUTPUT_DIR = "./output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── CONFIG ──────────────────────────────
SPIN_SELECTOR = "#spin-btn"
IS_CANVAS_GAME = False
CANVAS_SPIN_X = 640
CANVAS_SPIN_Y = 500
SPIN_INTERVAL = 2
# ────────────────────────────────────────

# Shared state untuk live update
state = {
    "spins": [],
    "network": [],
    "running": True
}


def analyze_live(spins: list, network: list) -> dict:
    total = len(spins)
    if total == 0:
        return {}
    wins = sum(1 for s in spins if s["result"] == "win")
    losses = sum(1 for s in spins if s["result"] == "loss")

    # Hot spin positions
    spin_map = {}
    for s in spins:
        n = s["spin_num"]
        spin_map.setdefault(n, {"total": 0, "wins": 0})
        spin_map[n]["total"] += 1
        if s["result"] == "win":
            spin_map[n]["wins"] += 1

    hot = sorted(spin_map, key=lambda x: spin_map[x]["wins"] / spin_map[x]["total"], reverse=True)[:3]

    # RNG detection
    rng = "server-side" if any(
        any(kw in str(r.get("payload", "")).lower() for kw in ["result", "outcome", "win", "prize"])
        for r in network
    ) else "client-side (suspected)"

    return {
        "total": total, "wins": wins, "losses": losses,
        "win_rate": round(wins / total * 100, 1),
        "hot_spins": hot,
        "rng": rng,
        "last_5": [s["result"] for s in spins[-5:]]
    }


def print_live(stats: dict, spin_num: int):
    os.system("clear")
    print("=" * 50)
    print(f"  LIVE GAME ANALYZER  |  Spin #{spin_num}")
    print("=" * 50)
    if not stats:
        print("  Menunggu data...")
        return
    bar_w = int(stats["win_rate"] / 2)
    bar = "█" * bar_w + "░" * (50 - bar_w)
    print(f"  Win Rate : {stats['win_rate']}%")
    print(f"  [{bar}]")
    print(f"  Wins: {stats['wins']}  Losses: {stats['losses']}  Total: {stats['total']}")
    print(f"  RNG Type : {stats['rng']}")
    if stats["hot_spins"]:
        print(f"  Hot Spins: #{', #'.join(map(str, stats['hot_spins']))}")
    last = stats["last_5"]
    icons = ["✅" if r == "win" else "❌" if r == "loss" else "❓" for r in last]
    print(f"  Last 5   : {' '.join(icons)}")
    print("=" * 50)
    print("  [Ctrl+C to stop and save report]")


def live_updater(interval: int):
    """Thread: print live stats setiap N spin"""
    last_count = 0
    while state["running"]:
        current = len(state["spins"])
        if current != last_count and current % interval == 0:
            stats = analyze_live(state["spins"], state["network"])
            print_live(stats, current)
            last_count = current
        time.sleep(0.5)


def run(url: str, live_interval: int, headless: bool):
    from playwright.sync_api import sync_playwright

    # Start live updater thread
    t = threading.Thread(target=live_updater, args=(live_interval,), daemon=True)
    t.start()

    spin_counter = [0]

    def handle_response(response):
        if response.request.resource_type in ["xhr", "fetch"]:
            try:
                body = response.json()
                entry = {
                    "timestamp": datetime.datetime.now().isoformat(),
                    "url": response.url,
                    "status": response.status,
                    "payload": body
                }
                state["network"].append(entry)
                # Auto-detect result dari network response
                payload_str = str(body).lower()
                if any(kw in payload_str for kw in ["win", "prize", "bonus", "jackpot"]):
                    outcome = "win"
                elif any(kw in payload_str for kw in ["loss", "lose", "fail"]):
                    outcome = "loss"
                else:
                    outcome = None
                if outcome and spin_counter[0] > 0:
                    # Update last spin result jika belum di-set
                    if state["spins"] and state["spins"][-1]["result"] == "unknown":
                        state["spins"][-1]["result"] = outcome
                        state["spins"][-1]["source"] = "network"
            except:
                pass

    def extract_dom_result(page) -> str:
        selectors = [
            ".win-amount", ".result-text", "#win-display",
            "[data-result]", ".outcome", ".prize-display", ".win-label"
        ]
        for sel in selectors:
            try:
                el = page.locator(sel)
                if el.is_visible():
                    text = el.inner_text().lower()
                    if any(w in text for w in ["win", "prize", "bonus", "jackpot", "+"]):
                        return "win"
                    return "loss"
            except:
                continue
        return "unknown"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context(
            record_har_path=f"{OUTPUT_DIR}/game_session.har",
            record_har_url_filter="**"
        )
        page = context.new_page()
        page.on("response", handle_response)

        print(f"Opening: {url}")
        page.goto(url)
        time.sleep(3)
        print(f"Game loaded. Starting live capture (update every {live_interval} spins)...")
        print("Press Ctrl+C to stop.\n")

        try:
            while True:
                spin_counter[0] += 1
                n = spin_counter[0]

                # Click spin
                if IS_CANVAS_GAME:
                    page.mouse.click(CANVAS_SPIN_X, CANVAS_SPIN_Y)
                else:
                    try:
                        btn = page.locator(SPIN_SELECTOR)
                        btn.wait_for(state="visible", timeout=5000)
                        btn.click()
                    except Exception as e:
                        print(f"Spin #{n} click failed: {e}")

                time.sleep(SPIN_INTERVAL)

                # Extract result
                result = extract_dom_result(page)
                state["spins"].append({
                    "spin_num": n,
                    "time": datetime.datetime.now().isoformat(),
                    "result": result,
                    "source": "dom"
                })

        except KeyboardInterrupt:
            print("\n\nStopping capture...")
            state["running"] = False

        finally:
            context.close()
            browser.close()

    # Save output
    raw_log = {
        "captured_at": datetime.datetime.now().isoformat(),
        "spins": state["spins"],
        "network_requests": state["network"]
    }
    with open(f"{OUTPUT_DIR}/live_raw_log.json", "w") as f:
        json.dump(raw_log, f, indent=2)

    # Final stats
    stats = analyze_live(state["spins"], state["network"])
    print_live(stats, len(state["spins"]))
    print(f"\nSaved: {OUTPUT_DIR}/live_raw_log.json")
    print(f"HAR  : {OUTPUT_DIR}/game_session.har")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Live Game Capture + Analyzer")
    parser.add_argument("--url", required=True, help="URL game target")
    parser.add_argument("--live-update", type=int, default=5, help="Update display setiap N spin (default: 5)")
    parser.add_argument("--headless", action="store_true", help="Run browser headless")
    args = parser.parse_args()
    run(args.url, args.live_update, args.headless)

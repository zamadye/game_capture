#!/usr/bin/env python3
"""
run_pipeline.py — Web Game Pattern Analyzer
Full end-to-end pipeline: browser launch → capture → analyze → report

Usage:
  python run_pipeline.py --url "https://game-url.com" --sessions 3 --spins 20
"""

import argparse
import json
import time
import datetime
import os

OUTPUT_DIR = "./output"

# ─────────────────────────────────────────
# CONFIG — Edit ini sesuai game target
# ─────────────────────────────────────────
SPIN_SELECTOR = "#spin-btn"       # Ganti dengan selector tombol spin game
IS_CANVAS_GAME = False            # Set True jika game berbasis canvas
CANVAS_SPIN_X = 640               # Jika canvas game, koordinat X tombol spin
CANVAS_SPIN_Y = 500               # Jika canvas game, koordinat Y tombol spin
SPIN_INTERVAL = 2                 # Detik tunggu antara spin
# ─────────────────────────────────────────


def detect_browser_tool():
    try:
        from playwright.sync_api import sync_playwright
        return "playwright"
    except ImportError:
        pass
    try:
        import selenium
        return "selenium"
    except ImportError:
        pass
    return None


def spin_action_playwright(page):
    """Click spin button — customize sesuai game"""
    if IS_CANVAS_GAME:
        page.mouse.click(CANVAS_SPIN_X, CANVAS_SPIN_Y)
    else:
        try:
            btn = page.locator(SPIN_SELECTOR)
            btn.wait_for(state="visible", timeout=5000)
            btn.click()
        except Exception as e:
            print(f"⚠️  Spin failed: {e}")


def extract_result_playwright(page) -> dict:
    """Extract win/loss result dari DOM — customize sesuai game"""
    result_selectors = [
        ".win-amount", ".result-text", "#win-display",
        "[data-result]", ".outcome", ".prize-display", ".win-label"
    ]
    for sel in result_selectors:
        try:
            el = page.locator(sel)
            if el.is_visible():
                text = el.inner_text()
                outcome = "win" if any(
                    w in text.lower() for w in ["win", "prize", "bonus", "+", "congratulations", "jackpot"]
                ) else "loss"
                return {"outcome": outcome, "text": text}
        except:
            continue
    return {"outcome": "unknown", "text": ""}


def run_playwright(url: str, sessions: int, spins: int):
    from playwright.sync_api import sync_playwright

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    network_requests = []

    def handle_response(response):
        if response.request.resource_type in ["xhr", "fetch"]:
            try:
                body = response.json()
                network_requests.append({
                    "timestamp": datetime.datetime.now().isoformat(),
                    "url": response.url,
                    "method": response.request.method,
                    "status": response.status,
                    "payload": body
                })
            except:
                pass

    all_sessions = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            record_har_path=f"{OUTPUT_DIR}/game_session.har",
            record_har_url_filter="**"
        )
        page = context.new_page()
        page.on("response", handle_response)
        page.goto(url)

        print(f"🎮 Game loaded: {url}")
        print(f"📋 Config: {sessions} sessions × {spins} spins")
        time.sleep(3)  # tunggu game load

        for session_num in range(1, sessions + 1):
            print(f"\n▶️  Session {session_num}/{sessions}")

            if session_num > 1:
                page.reload()
                time.sleep(3)

            session_log = {
                "session_id": session_num,
                "session_start": datetime.datetime.now().isoformat(),
                "spins": []
            }

            for spin_num in range(1, spins + 1):
                print(f"  Spin {spin_num}/{spins}...", end=" ")
                spin_action_playwright(page)
                time.sleep(SPIN_INTERVAL)

                result = extract_result_playwright(page)
                emoji = "✅" if result["outcome"] == "win" else "❌" if result["outcome"] == "loss" else "❓"
                print(f"{emoji} {result['outcome']}")

                session_log["spins"].append({
                    "spin_number": spin_num,
                    "spin_time": datetime.datetime.now().isoformat(),
                    "result": result
                })

            session_log["session_end"] = datetime.datetime.now().isoformat()
            wins = len([s for s in session_log["spins"] if s["result"]["outcome"] == "win"])
            print(f"  ✅ Session {session_num} done — {wins}/{spins} wins ({round(wins/spins*100,1)}%)")
            all_sessions.append(session_log)

        context.close()
        browser.close()

    # Export raw log
    raw_log = {
        "captured_at": datetime.datetime.now().isoformat(),
        "config": {"url": url, "sessions": sessions, "spins_per_session": spins},
        "sessions": all_sessions,
        "network_requests": network_requests
    }

    with open(f"{OUTPUT_DIR}/raw_log.json", "w") as f:
        json.dump(raw_log, f, indent=2)

    with open(f"{OUTPUT_DIR}/network_requests.json", "w") as f:
        json.dump(network_requests, f, indent=2)

    print(f"\n📁 Raw logs saved to {OUTPUT_DIR}/")
    return f"{OUTPUT_DIR}/raw_log.json"


def analyze(raw_log_path: str) -> dict:
    with open(raw_log_path) as f:
        data = json.load(f)

    sessions = data["sessions"]
    all_spins = []
    for s in sessions:
        for spin in s["spins"]:
            all_spins.append({
                "session": s["session_id"],
                "spin": spin["spin_number"],
                "time": spin["spin_time"],
                "result": spin.get("result", {}).get("outcome", "unknown")
            })

    total = len(all_spins)
    wins = len([s for s in all_spins if s["result"] == "win"])

    session_stats = {}
    for spin in all_spins:
        sid = spin["session"]
        if sid not in session_stats:
            session_stats[sid] = {"total": 0, "wins": 0}
        session_stats[sid]["total"] += 1
        if spin["result"] == "win":
            session_stats[sid]["wins"] += 1
    for sid in session_stats:
        s = session_stats[sid]
        s["win_rate"] = round(s["wins"] / s["total"] * 100, 1)

    spin_win_map = {}
    for spin in all_spins:
        n = spin["spin"]
        if n not in spin_win_map:
            spin_win_map[n] = {"total": 0, "wins": 0}
        spin_win_map[n]["total"] += 1
        if spin["result"] == "win":
            spin_win_map[n]["wins"] += 1

    hot_spins = sorted(
        [k for k in spin_win_map if spin_win_map[k]["total"] > 0],
        key=lambda x: spin_win_map[x]["wins"] / spin_win_map[x]["total"],
        reverse=True
    )[:5]

    early_wins = len([s for s in all_spins if s["spin"] <= 5 and s["result"] == "win"])
    late_wins = len([s for s in all_spins if s["spin"] > 15 and s["result"] == "win"])
    total_early = len([s for s in all_spins if s["spin"] <= 5])
    total_late = len([s for s in all_spins if s["spin"] > 15])
    warmup = (early_wins / total_early > late_wins / total_late) if total_early > 0 and total_late > 0 else False

    net_requests = data.get("network_requests", [])
    result_in_response = any(
        any(kw in str(r.get("payload", "")).lower() for kw in ["result", "outcome", "win", "prize"])
        for r in net_requests
    )
    rng_type = "server-side" if result_in_response else "client-side (suspected)"

    confidence = "low" if total < 30 else "medium" if total < 100 else "high"

    return {
        "total_spins": total,
        "total_wins": wins,
        "overall_win_rate": round(wins / total * 100, 1) if total > 0 else 0,
        "session_stats": session_stats,
        "hot_spin_positions": hot_spins,
        "warmup_pattern_detected": warmup,
        "rng_type": rng_type,
        "data_confidence": confidence
    }


def generate_recommendations(analysis: dict) -> list:
    recs = []
    if analysis["warmup_pattern_detected"]:
        recs.append("⚡ Warm-up pattern terdeteksi — fokus di 5 spin pertama tiap sesi baru")
    if analysis["overall_win_rate"] < 15:
        recs.append("📉 Win rate sangat rendah — tambah jumlah sesi untuk data lebih valid")
    elif analysis["overall_win_rate"] > 40:
        recs.append("📈 Win rate tinggi — kemungkinan game ini punya RTP baik atau data masih sedikit")
    if analysis["rng_type"] == "client-side (suspected)":
        recs.append("🔍 RNG kemungkinan client-side — buka DevTools Sources, search 'Math.random' atau 'seed'")
    if analysis["data_confidence"] == "low":
        recs.append("⚠️  Data masih sedikit — rekam minimal 100 spin untuk pola yang reliable")
    hot = analysis.get("hot_spin_positions", [])
    if hot:
        recs.append(f"🎯 Spin ke-{', '.join(map(str, hot[:3]))} secara historis paling sering win")
    session_rates = [v["win_rate"] for v in analysis["session_stats"].values()]
    if len(session_rates) > 1 and max(session_rates) - min(session_rates) > 15:
        recs.append("📊 Win rate antar sesi bervariasi signifikan — pattern sesi perlu lebih banyak data")
    return recs


def export_report(analysis: dict):
    recs = generate_recommendations(analysis)
    report = f"""# 🎮 Web Game Pattern Analysis Report

**Generated:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}  
**Data Confidence:** `{analysis['data_confidence']}`

---

## Overview

| Metric | Value |
|--------|-------|
| Total Spins | {analysis['total_spins']} |
| Total Wins | {analysis['total_wins']} |
| Overall Win Rate | {analysis['overall_win_rate']}% |
| RNG Type | {analysis['rng_type']} |
| Warmup Pattern | {'Detected ✅' if analysis['warmup_pattern_detected'] else 'Not Detected ❌'} |

---

## Session Breakdown

| Session | Total Spins | Wins | Win Rate |
|---------|------------|------|----------|
"""
    for sid, stats in analysis["session_stats"].items():
        report += f"| Session {sid} | {stats['total']} | {stats['wins']} | {stats['win_rate']}% |\n"

    report += f"""
---

## Hot Spin Positions

Spin ke-N yang paling sering menghasilkan win berdasarkan data:

**→ {', '.join(['Spin #' + str(x) for x in analysis['hot_spin_positions']]) if analysis['hot_spin_positions'] else 'Data tidak cukup'}**

---

## Recommendations

"""
    for rec in recs:
        report += f"- {rec}\n"

    report += """
---

## Next Steps

1. Jika confidence `low` → tambah sesi recording
2. Jika RNG `client-side` → inspect JavaScript di DevTools Sources tab
3. Cross-reference hot spin positions dengan waktu mulai sesi
4. Buka `raw_log.json` di spreadsheet untuk pivot table analysis

---
*Generated by web-game-pattern-analyzer*
"""

    with open(f"{OUTPUT_DIR}/pattern_report.md", "w") as f:
        f.write(report)
    print(f"📄 Report saved: {OUTPUT_DIR}/pattern_report.md")


def print_summary(analysis: dict):
    recs = generate_recommendations(analysis)
    print("\n" + "="*50)
    print("📊 PATTERN SUMMARY")
    print("="*50)
    print(f"Total Spins      : {analysis['total_spins']}")
    print(f"Overall Win Rate : {analysis['overall_win_rate']}%")
    print(f"RNG Type         : {analysis['rng_type']}")
    print(f"Data Confidence  : {analysis['data_confidence']}")
    print(f"Warmup Pattern   : {'DETECTED ✅' if analysis['warmup_pattern_detected'] else 'NOT DETECTED ❌'}")
    print("\nSESSION BREAKDOWN:")
    for sid, s in analysis["session_stats"].items():
        bar = "█" * int(s["win_rate"] / 5)
        print(f"  Session {sid}: {s['win_rate']}% win  {bar}")
    if analysis["hot_spin_positions"]:
        print(f"\nHOT SPIN POSITIONS: {', '.join(['#'+str(x) for x in analysis['hot_spin_positions']])}")
    print("\nREKOMENDASI:")
    for rec in recs:
        print(f"  {rec}")
    print("="*50)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Web Game Pattern Analyzer")
    parser.add_argument("--url", required=True, help="URL game target")
    parser.add_argument("--sessions", type=int, default=3, help="Jumlah sesi (default: 3)")
    parser.add_argument("--spins", type=int, default=20, help="Spin per sesi (default: 20)")
    parser.add_argument("--analyze-only", help="Skip capture, langsung analyze dari file ini")
    args = parser.parse_args()

    if args.analyze_only:
        print(f"📂 Analyzing existing log: {args.analyze_only}")
        raw_log_path = args.analyze_only
    else:
        tool = detect_browser_tool()
        if not tool:
            print("⚠️  Tidak ada browser tool terdeteksi.")
            print("→ Install Playwright: pip install playwright && playwright install chromium")
            print("→ Atau gunakan manual capture guide di references/manual-capture-guide.md")
            exit(1)
        print(f"🔧 Browser tool: {tool}")
        raw_log_path = run_playwright(args.url, args.sessions, args.spins)

    analysis = analyze(raw_log_path)
    print_summary(analysis)
    export_report(analysis)
    print(f"\n✅ Done! Output files di: {OUTPUT_DIR}/")

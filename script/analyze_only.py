#!/usr/bin/env python3
"""
analyze_only.py — Skip capture, langsung analyze dari existing log file

Usage:
  python analyze_only.py raw_log.json
  python analyze_only.py network_requests.json --type network
  python analyze_only.py manual_log.csv --type csv
"""

import sys
import json
import csv
import datetime

OUTPUT_DIR = "./output"


def load_raw_log(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def load_csv_log(path: str) -> dict:
    """Convert manual CSV log ke format raw_log"""
    sessions = {}
    with open(path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            sid = int(row.get("session_id", 1))
            if sid not in sessions:
                sessions[sid] = {
                    "session_id": sid,
                    "session_start": row.get("timestamp", ""),
                    "spins": []
                }
            sessions[sid]["spins"].append({
                "spin_number": int(row.get("spin_number", len(sessions[sid]["spins"]) + 1)),
                "spin_time": row.get("timestamp", ""),
                "result": {
                    "outcome": row.get("outcome", "unknown"),
                    "text": row.get("notes", "")
                }
            })

    return {
        "captured_at": datetime.datetime.now().isoformat(),
        "sessions": list(sessions.values()),
        "network_requests": []
    }


def analyze(data: dict) -> dict:
    sessions = data["sessions"]
    all_spins = []
    for s in sessions:
        for spin in s["spins"]:
            all_spins.append({
                "session": s["session_id"],
                "spin": spin["spin_number"],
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

    total_early = len([s for s in all_spins if s["spin"] <= 5])
    early_wins = len([s for s in all_spins if s["spin"] <= 5 and s["result"] == "win"])
    total_late = len([s for s in all_spins if s["spin"] > 15])
    late_wins = len([s for s in all_spins if s["spin"] > 15 and s["result"] == "win"])
    warmup = (early_wins / total_early > late_wins / total_late) if total_early > 0 and total_late > 0 else False

    net_requests = data.get("network_requests", [])
    result_in_response = any(
        any(kw in str(r.get("payload", "")).lower() for kw in ["result", "outcome", "win", "prize"])
        for r in net_requests
    )
    rng_type = "server-side" if result_in_response else "client-side (suspected)" if net_requests else "unknown (no network data)"

    return {
        "total_spins": total,
        "total_wins": wins,
        "overall_win_rate": round(wins / total * 100, 1) if total > 0 else 0,
        "session_stats": session_stats,
        "hot_spin_positions": hot_spins,
        "warmup_pattern_detected": warmup,
        "rng_type": rng_type,
        "data_confidence": "low" if total < 30 else "medium" if total < 100 else "high"
    }


def print_summary(analysis: dict):
    print("\n" + "="*50)
    print("📊 PATTERN ANALYSIS RESULT")
    print("="*50)
    print(f"Total Spins      : {analysis['total_spins']}")
    print(f"Total Wins       : {analysis['total_wins']}")
    print(f"Overall Win Rate : {analysis['overall_win_rate']}%")
    print(f"RNG Type         : {analysis['rng_type']}")
    print(f"Data Confidence  : {analysis['data_confidence']}")
    print(f"Warmup Pattern   : {'DETECTED ✅' if analysis['warmup_pattern_detected'] else 'NOT DETECTED ❌'}")
    print("\nSESSION BREAKDOWN:")
    for sid, s in analysis["session_stats"].items():
        bar = "█" * max(1, int(s["win_rate"] / 5))
        print(f"  Sesi {sid}: {s['win_rate']:5.1f}% win  {bar}")
    if analysis["hot_spin_positions"]:
        print(f"\nHOT POSITIONS: Spin ke-{', '.join(map(str, analysis['hot_spin_positions']))}")
    print("="*50)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python analyze_only.py <raw_log.json or manual_log.csv>")
        sys.exit(1)

    path = sys.argv[1]
    file_type = sys.argv[3] if len(sys.argv) > 3 else "json"

    if path.endswith(".csv"):
        data = load_csv_log(path)
    else:
        data = load_raw_log(path)

    analysis = analyze(data)
    print_summary(analysis)
    print(f"\n📁 Full data loaded from: {path}")

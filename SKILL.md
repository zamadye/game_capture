---
name: web-game-pattern-analyzer
description: >
  Autonomous browser-based skill for analyzing free web game apps (especially semi-slot or RNG-based games)
  to detect win/loss patterns across sessions and time. Use this skill whenever the user wants to:
  capture HTTP network requests from a web game, log spin/round results automatically, detect win patterns
  by time or session, or generate a pattern analysis report with recommendations. Triggers on phrases like
  "analyze game pattern", "capture game requests", "detect win pattern", "slot game analysis",
  "record game sessions", "find pattern in web game", or any request to study game behavior systematically.
  This skill automates the full pipeline: browser launch → session recording → raw log export → pattern analysis → report.
compatibility:
  browser_tools:
    preferred: playwright
    alternatives: [puppeteer, browser-use, selenium]
    note: >
      If no browser tool is available, output a manual capture guide using Chrome DevTools
      and instruct user to provide HAR file for analysis only.
  output_formats: [raw_log_json, markdown_report, pattern_summary]
  target_game_type: free-to-play, non-monetary, browser-based
---

# Web Game Pattern Analyzer

Autonomous pipeline untuk capture, log, dan analisis pola kemenangan di free web game apps.
Tool ini tidak untuk real-money gambling — hanya untuk games edukasi, fun, dan riset pola RNG.

---

## Pipeline Overview

```
[1. SETUP] → [2. BROWSER LAUNCH] → [3. SESSION RECORD] → [4. RAW LOG] → [5. ANALYSIS] → [6. REPORT]
```

Setiap tahap menghasilkan output yang bisa digunakan mandiri atau dilanjutkan ke tahap berikutnya.

---

## STEP 1 — Environment Detection & Setup

Sebelum mulai, deteksi browser tool yang tersedia:

```python
# Priority check order:
# 1. Playwright (recommended — HAR capture native)
# 2. Puppeteer (via Node.js)
# 3. Browser Use (agent-style)
# 4. Selenium (fallback)
# 5. Manual mode (no browser tool — guide user)
```

**Jika tidak ada browser tool:**
→ Lanjut ke `references/manual-capture-guide.md`
→ Minta user provide HAR file atau JSON log manual
→ Skip ke STEP 4

**Config yang perlu dikonfirmasi ke user sebelum mulai:**
- URL game target
- Jumlah sesi yang ingin direkam (default: 3 sesi)
- Jumlah round/spin per sesi (default: 20 spin)
- Interval antar spin dalam detik (default: 2 detik — untuk hindari rate limit)

---

## STEP 2 — Browser Launch & Network Interception

### Playwright (Recommended)

```python
from playwright.sync_api import sync_playwright
import json, time, datetime

def launch_with_capture(url: str):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # headless=True untuk background
        context = browser.new_context(
            record_har_path="./output/game_session.har",
            record_har_url_filter="**"  # capture semua request
        )
        page = context.new_page()

        # Intercept XHR/Fetch untuk extract real-time
        requests_log = []

        def handle_response(response):
            if response.request.resource_type in ["xhr", "fetch"]:
                try:
                    body = response.json()
                    requests_log.append({
                        "timestamp": datetime.datetime.now().isoformat(),
                        "url": response.url,
                        "method": response.request.method,
                        "status": response.status,
                        "payload": body
                    })
                except:
                    pass  # skip non-JSON responses

        page.on("response", handle_response)
        page.goto(url)

        return page, context, requests_log
```

### Puppeteer (Node.js Alternative)

```javascript
const puppeteer = require('puppeteer');

async function launchWithCapture(url) {
  const browser = await puppeteer.launch({ headless: false });
  const page = await browser.newPage();
  const requestsLog = [];

  await page.setRequestInterception(true);
  page.on('request', req => req.continue());
  page.on('response', async (res) => {
    if (['xhr', 'fetch'].includes(res.request().resourceType())) {
      try {
        const body = await res.json();
        requestsLog.push({
          timestamp: new Date().toISOString(),
          url: res.url(),
          status: res.status(),
          payload: body
        });
      } catch {}
    }
  });

  await page.goto(url);
  return { page, browser, requestsLog };
}
```

---

## STEP 3 — Session Recording Loop

Jalankan N sesi × M spin. Setiap sesi dicatat secara terpisah.

```python
def record_sessions(page, spin_action_fn, sessions=3, spins_per_session=20, interval=2):
    """
    spin_action_fn: fungsi yang click tombol spin/play di game
    Harus di-customize per game target (lihat references/game-selectors.md)
    """
    all_sessions = []

    for session_num in range(1, sessions + 1):
        session_log = {
            "session_id": session_num,
            "session_start": datetime.datetime.now().isoformat(),
            "spins": []
        }

        # Optional: refresh page untuk reset session state
        if session_num > 1:
            page.reload()
            time.sleep(3)

        for spin_num in range(1, spins_per_session + 1):
            spin_start = time.time()

            # Trigger spin
            spin_action_fn(page)
            time.sleep(interval)  # tunggu animasi selesai

            spin_log = {
                "spin_number": spin_num,
                "spin_time": datetime.datetime.now().isoformat(),
                "elapsed_seconds": round(time.time() - spin_start, 2),
                "result": None  # akan diisi oleh result_extractor
            }

            session_log["spins"].append(spin_log)

        session_log["session_end"] = datetime.datetime.now().isoformat()
        all_sessions.append(session_log)
        print(f"✅ Session {session_num} selesai — {spins_per_session} spins recorded")

    return all_sessions
```

**Cara define `spin_action_fn` untuk game target:**
→ Baca `references/game-selectors.md` untuk panduan identifikasi selector tombol

---

## STEP 4 — Raw Log Export

Semua data disimpan dalam 3 format:

### 4a. Raw JSON Log (untuk proses manual)
```python
def export_raw_log(sessions_data, network_requests, output_dir="./output"):
    import os
    os.makedirs(output_dir, exist_ok=True)

    # Full raw log
    with open(f"{output_dir}/raw_log.json", "w") as f:
        json.dump({
            "captured_at": datetime.datetime.now().isoformat(),
            "sessions": sessions_data,
            "network_requests": network_requests
        }, f, indent=2)

    # Network requests only (untuk analisis RNG client/server)
    with open(f"{output_dir}/network_requests.json", "w") as f:
        json.dump(network_requests, f, indent=2)

    print(f"📁 Raw log saved to {output_dir}/")
```

### 4b. HAR File Export (Playwright)
```python
# Playwright auto-save HAR saat context ditutup
context.close()
# File tersimpan di path yang didefinisikan saat launch
```

### Schema raw_log.json
```json
{
  "captured_at": "ISO8601",
  "sessions": [
    {
      "session_id": 1,
      "session_start": "ISO8601",
      "session_end": "ISO8601",
      "spins": [
        {
          "spin_number": 1,
          "spin_time": "ISO8601",
          "elapsed_seconds": 2.1,
          "result": {
            "outcome": "win|loss|bonus",
            "value": null,
            "raw_response": {}
          }
        }
      ]
    }
  ],
  "network_requests": []
}
```

---

## STEP 5 — Pattern Analysis

Setelah raw log tersedia, jalankan analisis ini:

```python
def analyze_patterns(raw_log_path: str) -> dict:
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

    # --- Analysis 1: Win Rate per Session ---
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

    # --- Analysis 2: Win Distribution by Spin Number ---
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

    # --- Analysis 3: Session Warm-Up Detection ---
    early_wins = [s for s in all_spins if s["spin"] <= 5 and s["result"] == "win"]
    late_wins = [s for s in all_spins if s["spin"] > 15 and s["result"] == "win"]
    total_early = len([s for s in all_spins if s["spin"] <= 5])
    total_late = len([s for s in all_spins if s["spin"] > 15])

    warmup_detected = (
        (len(early_wins) / total_early) > (len(late_wins) / total_late)
        if total_early > 0 and total_late > 0 else False
    )

    # --- Analysis 4: RNG Type Detection (from network) ---
    net_requests = data.get("network_requests", [])
    result_in_response = any(
        "result" in str(r.get("payload", "")).lower() or
        "outcome" in str(r.get("payload", "")).lower() or
        "win" in str(r.get("payload", "")).lower()
        for r in net_requests
    )

    rng_type = "server-side" if result_in_response else "client-side (suspected)"

    return {
        "total_spins": len(all_spins),
        "overall_win_rate": round(
            len([s for s in all_spins if s["result"] == "win"]) / len(all_spins) * 100, 1
        ) if all_spins else 0,
        "session_stats": session_stats,
        "hot_spin_positions": hot_spins,
        "warmup_pattern_detected": warmup_detected,
        "rng_type": rng_type,
        "data_confidence": "low" if len(all_spins) < 30 else "medium" if len(all_spins) < 100 else "high"
    }
```

---

## STEP 6 — Report Generation

Generate 3 output sekaligus:

### 6a. Pattern Summary (untuk quick read)
```
📊 PATTERN SUMMARY
==================
Total Spins Analyzed : {total_spins}
Overall Win Rate     : {overall_win_rate}%
Data Confidence      : {data_confidence}
RNG Type Detected    : {rng_type}

SESSION BREAKDOWN:
  Sesi 1 → Win Rate: X% ({wins}/{total})
  Sesi 2 → Win Rate: X% ({wins}/{total})
  Sesi 3 → Win Rate: X% ({wins}/{total})

HOT SPIN POSITIONS (spin ke-N paling sering menang):
  → Spin #5, #12, #17 (berdasarkan data)

WARMUP PATTERN: {"TERDETEKSI ✅" if warmup_detected else "TIDAK TERDETEKSI ❌"}
  (Apakah awal sesi lebih sering menang)

REKOMENDASI:
  [auto-generated dari analysis — lihat STEP 6b]
```

### 6b. Rekomendasi Logic
```python
def generate_recommendations(analysis: dict) -> list:
    recs = []

    if analysis["warmup_pattern_detected"]:
        recs.append("⚡ Warm-up pattern terdeteksi — coba fokus di 5 spin pertama setiap sesi baru")

    if analysis["overall_win_rate"] < 20:
        recs.append("📉 Win rate sangat rendah — tambah jumlah sesi untuk data lebih valid")

    if analysis["rng_type"] == "client-side (suspected)":
        recs.append("🔍 RNG kemungkinan client-side — cek JavaScript game untuk seed logic")

    if analysis["data_confidence"] == "low":
        recs.append("⚠️ Data masih sedikit — rekam minimal 100 spin untuk pola yang reliable")

    hot = analysis.get("hot_spin_positions", [])
    if hot:
        recs.append(f"🎯 Spin ke-{', '.join(map(str, hot[:3]))} paling sering menghasilkan win")

    return recs
```

### 6c. Markdown Report Export
```python
def export_markdown_report(analysis: dict, output_dir="./output"):
    recs = generate_recommendations(analysis)
    report = f"""# 🎮 Web Game Pattern Analysis Report

**Generated:** {datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}
**Data Confidence:** `{analysis['data_confidence']}`

---

## Overview

| Metric | Value |
|--------|-------|
| Total Spins | {analysis['total_spins']} |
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

Spin positions dengan win rate tertinggi:
**{', '.join(['Spin #' + str(x) for x in analysis['hot_spin_positions']])}**

---

## Recommendations

"""
    for rec in recs:
        report += f"- {rec}\n"

    report += """
---

## Next Steps

1. Tambah sesi jika confidence masih `low`
2. Jika RNG client-side → buka DevTools Sources dan search `Math.random`
3. Cross-reference hot spin positions dengan waktu (jam berapa sesi dimulai)
4. Export `raw_log.json` untuk analisis lebih dalam dengan spreadsheet

---
*Generated by web-game-pattern-analyzer skill*
"""

    with open(f"{output_dir}/pattern_report.md", "w") as f:
        f.write(report)

    print(f"📄 Report saved to {output_dir}/pattern_report.md")
```

---

## Output Files Summary

| File | Format | Isi |
|------|--------|-----|
| `raw_log.json` | JSON | Semua data mentah per spin |
| `network_requests.json` | JSON | Semua HTTP request/response |
| `game_session.har` | HAR | Full browser network archive |
| `pattern_report.md` | Markdown | Laporan lengkap + rekomendasi |

---

## Quick Start Checklist

- [ ] Tentukan URL game target
- [ ] Pilih browser tool (Playwright recommended)
- [ ] Identifikasi selector tombol spin (lihat `references/game-selectors.md`)
- [ ] Set jumlah sesi & spin
- [ ] Jalankan pipeline STEP 1–6
- [ ] Review `pattern_report.md`
- [ ] Jika perlu deeper: buka `raw_log.json` di spreadsheet

---

## Reference Files

- `references/game-selectors.md` — Cara identifikasi selector tombol spin di berbagai game
- `references/manual-capture-guide.md` — Panduan capture manual jika tidak ada browser tool
- `scripts/run_pipeline.py` — Script lengkap end-to-end (copy & customize)
- `scripts/analyze_only.py` — Jika sudah punya raw_log.json, langsung ke analisis

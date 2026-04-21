#!/usr/bin/env python3
"""
agent_play.py — Auto login + pilih game slot demo + record semua spin
Usage:
  python agent_play.py --user USERNAME --pass PASSWORD --spins 50
  python agent_play.py --user USERNAME --pass PASSWORD --spins 50 --headless
"""

import argparse
import json
import time
import datetime
import os
import sys

OUTPUT_DIR = "./output"
os.makedirs(OUTPUT_DIR, exist_ok=True)


def run(username: str, password: str, total_spins: int, headless: bool):
    from playwright.sync_api import sync_playwright

    network_log = []
    spin_log = []
    spin_counter = [0]

    def handle_response(response):
        if response.request.resource_type in ["xhr", "fetch"]:
            try:
                body = response.json()
                entry = {
                    "t": datetime.datetime.now().isoformat(),
                    "url": response.url,
                    "status": response.status,
                    "payload": body
                }
                network_log.append(entry)
                # Print jika ada keyword win/result
                payload_str = str(body).lower()
                if any(k in payload_str for k in ["win", "result", "outcome", "prize", "balance"]):
                    print(f"  [NET] {response.url.split('/')[-1]} → {str(body)[:120]}")
            except:
                pass

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        context = browser.new_context(
            record_har_path=f"{OUTPUT_DIR}/session.har",
            record_har_url_filter="**",
            viewport={"width": 1280, "height": 720}
        )
        page = context.new_page()
        page.on("response", handle_response)

        # ── STEP 1: Buka site ──────────────────────────
        print("[1] Membuka site...")
        page.goto("https://vip28.sigacor88.ink/", timeout=20000)
        page.wait_for_load_state("networkidle", timeout=10000)

        # Tutup popup welcome
        try:
            page.locator("#popup_modal button").first.click(timeout=3000)
            page.wait_for_timeout(1000)
            print("    Popup closed")
        except:
            pass

        # ── STEP 2: Login ──────────────────────────────
        print("[2] Login...")
        page.locator("a.login-button, button.login-button, a:has-text('MASUK')").first.click(timeout=5000)
        page.wait_for_timeout(1500)

        page.locator("input[name='Username']").fill(username)
        page.locator("input[name='Password'], #password_input").fill(password)
        page.screenshot(path=f"{OUTPUT_DIR}/before_login.png")

        page.locator("#login_submit_button").click(timeout=5000)
        page.wait_for_timeout(3000)

        # Cek captcha muncul atau tidak
        captcha_visible = False
        try:
            cap = page.locator("img[src*='captcha'], canvas[id*='captcha'], input[name*='captcha'], input[placeholder*='captcha' i]")
            if cap.count() > 0:
                captcha_visible = True
                page.screenshot(path=f"{OUTPUT_DIR}/captcha.png")
                print("    ⚠️  Captcha terdeteksi! Screenshot disimpan di output/captcha.png")
                print("    Masukkan captcha secara manual:")
                cap_val = input("    Captcha value: ").strip()
                cap.first.fill(cap_val)
                page.locator("input[type='submit'], button[type='submit']").click(timeout=5000)
                page.wait_for_timeout(3000)
        except:
            pass

        page.wait_for_timeout(4000)
        page.screenshot(path=f"{OUTPUT_DIR}/after_login.png")

        # Cek login berhasil
        current_url = page.url
        page_content = page.content().lower()
        if "loggedin" in current_url.lower() or "logout" in page_content or "saldo" in page_content:
            print("    ✅ Login berhasil!")
        else:
            print("    ❌ Login gagal — cek output/after_login.png")
            browser.close()
            return

        # ── STEP 3: Pilih game slot demo ───────────────
        print("[3] Mencari game slot demo...")
        page.goto("https://vip28.sigacor88.ink/", timeout=15000)
        page.wait_for_load_state("networkidle", timeout=10000)

        # Klik menu SLOTS
        try:
            page.locator("a:has-text('SLOTS'), a[href*='slot']").first.click(timeout=5000)
            page.wait_for_timeout(2000)
            print("    Masuk halaman slots")
        except:
            print("    Langsung cari game dari homepage")

        # Cari tombol DEMO pada game pertama yang tersedia
        demo_found = False
        try:
            # Coba hover game pertama untuk munculkan tombol demo
            games = page.locator(".game-item, .game-card, [class*='game']").all()
            print(f"    Ditemukan {len(games)} game elements")

            for game in games[:10]:
                try:
                    game.hover(timeout=2000)
                    page.wait_for_timeout(500)
                    demo_btn = page.locator("a:has-text('Demo'), button:has-text('Demo'), a:has-text('DEMO')").first
                    if demo_btn.is_visible():
                        game_name = game.get_attribute("data-name") or game.inner_text()[:30]
                        print(f"    Game: {game_name.strip()}")
                        demo_btn.click(timeout=5000)
                        demo_found = True
                        break
                except:
                    continue
        except Exception as e:
            print(f"    Game search error: {e}")

        if not demo_found:
            print("    ⚠️  Demo button tidak ditemukan otomatis")
            page.screenshot(path=f"{OUTPUT_DIR}/slots_page.png")
            print("    Screenshot disimpan di output/slots_page.png")
            print("    Masukkan URL game demo secara manual (atau Enter untuk skip):")
            demo_url = input("    Demo URL: ").strip()
            if demo_url:
                page.goto(demo_url, timeout=15000)
            else:
                browser.close()
                return

        page.wait_for_timeout(3000)
        page.screenshot(path=f"{OUTPUT_DIR}/game_loaded.png")
        print(f"    Game URL: {page.url}")

        # ── STEP 4: Detect spin button ─────────────────
        print("[4] Mendeteksi tombol spin...")
        spin_selectors = [
            "button.spin", "button.play", "#spin-btn", "#play-button",
            "[data-action='spin']", "[data-role='spin']", ".btn-spin",
            ".spin-button", "button:has-text('SPIN')", "button:has-text('Spin')"
        ]

        spin_btn = None
        for sel in spin_selectors:
            try:
                el = page.locator(sel).first
                if el.is_visible():
                    spin_btn = sel
                    print(f"    Spin button: {sel}")
                    break
            except:
                continue

        # Cek apakah game dalam iframe
        if not spin_btn:
            print("    Cek iframe...")
            frames = page.frames
            print(f"    Frames: {len(frames)}")
            for frame in frames[1:]:
                for sel in spin_selectors:
                    try:
                        el = frame.locator(sel).first
                        if el.is_visible():
                            print(f"    Spin button di iframe: {sel} | frame: {frame.url}")
                            spin_btn = f"IFRAME:{sel}"
                            break
                    except:
                        continue
                if spin_btn:
                    break

        if not spin_btn:
            print("    ⚠️  Spin button tidak terdeteksi otomatis")
            print("    Kemungkinan game berbasis canvas")
            page.screenshot(path=f"{OUTPUT_DIR}/game_screen.png")
            print("    Screenshot: output/game_screen.png")
            browser.close()
            return

        # ── STEP 5: Play & Record ──────────────────────
        print(f"\n[5] Mulai recording {total_spins} spins...\n")

        def do_spin(frame=None):
            target = frame if frame else page
            sel = spin_btn.replace("IFRAME:", "")
            try:
                btn = target.locator(sel).first
                btn.wait_for(state="visible", timeout=5000)
                btn.click()
            except Exception as e:
                print(f"  Spin error: {e}")

        def get_result(frame=None) -> str:
            target = frame if frame else page
            result_sels = [
                ".win-amount", ".result-text", "#win-display",
                "[data-result]", ".outcome", ".prize-display",
                ".win-label", ".total-win", "[class*='win']"
            ]
            for sel in result_sels:
                try:
                    el = target.locator(sel).first
                    if el.is_visible():
                        text = el.inner_text().strip()
                        if text and text != "0":
                            return "win"
                        return "loss"
                except:
                    continue
            return "unknown"

        active_frame = None
        if spin_btn.startswith("IFRAME:"):
            active_frame = page.frames[1] if len(page.frames) > 1 else None

        session_start = datetime.datetime.now().isoformat()
        wins = 0

        for n in range(1, total_spins + 1):
            do_spin(active_frame)
            time.sleep(2.5)

            result = get_result(active_frame)
            if result == "win":
                wins += 1

            spin_log.append({
                "spin": n,
                "time": datetime.datetime.now().isoformat(),
                "result": result
            })

            win_rate = round(wins / n * 100, 1)
            icon = "✅" if result == "win" else "❌" if result == "loss" else "❓"
            print(f"  Spin {n:3d}/{total_spins} {icon}  |  Win Rate: {win_rate}%  |  Wins: {wins}")

        # ── STEP 6: Save & Report ──────────────────────
        context.close()
        browser.close()

        raw_log = {
            "captured_at": datetime.datetime.now().isoformat(),
            "session_start": session_start,
            "total_spins": total_spins,
            "total_wins": wins,
            "win_rate": round(wins / total_spins * 100, 1),
            "spins": spin_log,
            "network_requests": network_log
        }

        with open(f"{OUTPUT_DIR}/raw_log.json", "w") as f:
            json.dump(raw_log, f, indent=2)

        print(f"\n{'='*45}")
        print(f"  SELESAI")
        print(f"  Total Spins : {total_spins}")
        print(f"  Total Wins  : {wins}")
        print(f"  Win Rate    : {raw_log['win_rate']}%")
        print(f"  Output      : {OUTPUT_DIR}/raw_log.json")
        print(f"{'='*45}")
        print(f"\nJalankan analisis: ./run.sh analyze {OUTPUT_DIR}/raw_log.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", required=True, help="Username")
    parser.add_argument("--pass", dest="password", required=True, help="Password")
    parser.add_argument("--spins", type=int, default=50, help="Jumlah spin (default: 50)")
    parser.add_argument("--headless", action="store_true", default=True, help="Headless mode (default: True)")
    args = parser.parse_args()

    run(args.user, args.password, args.spins, args.headless)

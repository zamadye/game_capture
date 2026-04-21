# Game Selectors Reference

Panduan identifikasi selector tombol spin/play di berbagai tipe web game.

---

## Cara Identifikasi Selector

### Method 1 — Chrome DevTools Inspector
1. Buka game di browser
2. Klik kanan tombol spin/play → **Inspect**
3. Lihat HTML element: cari `id`, `class`, atau `data-*` attribute
4. Copy selector yang paling spesifik

### Method 2 — Console Snippet
```javascript
// Paste di Console DevTools, lalu klik tombol spin
// Ini akan log element yang di-click
document.addEventListener('click', (e) => {
  console.log('Clicked:', e.target, e.target.className, e.target.id);
}, { once: true });
```

### Method 3 — Playwright Auto-Detect
```python
# Record mode — Playwright akan suggest selector otomatis
# Jalankan: playwright codegen <URL>
# Lalu click tombol spin — selector akan muncul di terminal
```

---

## Common Selector Patterns per Game Type

### Slot-Style Games
```python
# Coba urutan ini sampai ketemu:
SPIN_SELECTORS = [
    "button.spin",
    "button.play",
    "#spin-btn",
    "#play-button",
    "[data-action='spin']",
    "[data-role='spin']",
    ".btn-spin",
    ".spin-button",
    "canvas",  # canvas-based games — perlu coordinate click
]

# Untuk canvas games:
page.mouse.click(x=640, y=500)  # adjust coordinate via DevTools
```

### Canvas-Based Games (Unity/Phaser)
```python
# Canvas games tidak punya DOM button
# Identifikasi koordinat tombol dengan screenshot

screenshot = page.screenshot()
# Analyze screenshot untuk temukan posisi tombol spin
# Lalu gunakan:
page.mouse.click(x=CENTER_X, y=CENTER_Y)
```

### iframe-Based Games
```python
# Game mungkin di dalam iframe
frame = page.frame_locator("iframe").first
spin_btn = frame.locator("button.spin")
spin_btn.click()
```

---

## Template spin_action_fn

```python
# Template yang bisa di-customize:

def make_spin_fn(selector: str, is_canvas: bool = False, canvas_x: int = None, canvas_y: int = None):
    """Factory function untuk buat spin action sesuai game"""
    
    if is_canvas:
        def spin(page):
            page.mouse.click(canvas_x, canvas_y)
        return spin
    
    def spin(page):
        try:
            btn = page.locator(selector)
            btn.wait_for(state="visible", timeout=5000)
            btn.click()
        except Exception as e:
            print(f"⚠️ Spin click failed: {e}")
    
    return spin

# Contoh penggunaan:
spin_fn = make_spin_fn("#spin-btn")
# atau untuk canvas:
spin_fn = make_spin_fn("", is_canvas=True, canvas_x=640, canvas_y=500)
```

---

## Result Extraction

Setelah spin, coba extract result dari DOM:

```python
def extract_result(page) -> dict:
    """Coba berbagai cara extract win/loss dari game"""
    
    # Method 1: Cek elemen result text
    result_selectors = [
        ".win-amount", ".result-text", "#win-display",
        "[data-result]", ".outcome", ".prize-display"
    ]
    
    for sel in result_selectors:
        try:
            el = page.locator(sel)
            if el.is_visible():
                text = el.inner_text()
                return {
                    "outcome": "win" if any(w in text.lower() for w in ["win", "prize", "bonus", "+", "congratulations"]) else "loss",
                    "text": text
                }
        except:
            continue
    
    # Method 2: Visual change detection (screenshot diff)
    # Implement jika DOM tidak ada result indicator
    
    return {"outcome": "unknown", "text": ""}
```

# Manual Capture Guide

Gunakan panduan ini jika tidak ada browser automation tool tersedia.
Output: HAR file atau JSON log manual yang bisa langsung dianalisis di STEP 5.

---

## Option A — Chrome DevTools HAR Export (Paling Mudah)

### Setup
1. Buka game di Chrome
2. Tekan `F12` → tab **Network**
3. Centang **Preserve log** (penting!)
4. Centang **Disable cache**
5. Filter: klik **XHR** atau **Fetch** untuk fokus ke API request

### Recording
1. Mulai main game (spin/play)
2. Mainkan minimal 20 spin per sesi
3. Ulangi untuk 3 sesi (refresh page antara sesi)

### Export
1. Klik kanan di kolom request mana saja
2. Pilih **Save all as HAR with content**
3. Simpan file `.har`

### Provide ke Skill
Upload HAR file → skip ke STEP 5 (analyze_har.py bisa baca format ini)

---

## Option B — Manual Spin Log (Spreadsheet)

Jika mau tracking manual per spin:

### Template CSV
```csv
session_id,spin_number,timestamp,outcome,notes
1,1,2025-01-15 10:00:00,loss,
1,2,2025-01-15 10:00:03,win,small win
1,3,2025-01-15 10:00:06,loss,
```

**outcome values:** `win` / `loss` / `bonus` / `jackpot`

Simpan sebagai `manual_log.csv` lalu provide ke skill untuk dianalisis.

---

## Option C — Browser Console Interceptor

Paste script ini di Console DevTools sebelum mulai main:

```javascript
// Auto-capture semua XHR/Fetch response
window._gameLog = [];

const origFetch = window.fetch;
window.fetch = async function(...args) {
  const res = await origFetch(...args);
  const clone = res.clone();
  try {
    const data = await clone.json();
    window._gameLog.push({
      timestamp: new Date().toISOString(),
      url: args[0],
      response: data
    });
  } catch {}
  return res;
};

// Intercept XHR
const origOpen = XMLHttpRequest.prototype.open;
const origSend = XMLHttpRequest.prototype.send;
XMLHttpRequest.prototype.open = function(method, url) {
  this._url = url;
  return origOpen.apply(this, arguments);
};
XMLHttpRequest.prototype.send = function() {
  this.addEventListener('load', function() {
    try {
      window._gameLog.push({
        timestamp: new Date().toISOString(),
        url: this._url,
        response: JSON.parse(this.responseText)
      });
    } catch {}
  });
  return origSend.apply(this, arguments);
};

console.log('✅ Game interceptor active. Mainkan game, lalu jalankan: copy(JSON.stringify(window._gameLog))');
```

### Export Log
Setelah selesai main, di Console jalankan:
```javascript
copy(JSON.stringify(window._gameLog, null, 2))
```
Paste ke file `network_requests.json` → provide ke skill untuk dianalisis.

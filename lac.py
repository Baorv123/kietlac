import glob
import json
import os
import subprocess
import time
import requests

WEBHOOK_URL = "https://discord.com/api/webhooks/1585579887719096400/TnIq2RfhxmxvdOmfllDLcJKF9EANSSp4v1yemSZyS46KyltSMfqBF5lW13A3Gz65YhtU"
BRAND_NAME = "Gia Bảo"
PROFILE_NAME = "Kaitou"
INTERVAL_SEC = 10
START_TIME = time.time()
TEMP_SCREENSHOT = os.path.expanduser("~/screen_now.png")


def get_ram() -> str:
    try:
        mem = {}
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                parts = line.split(":")
                if len(parts) == 2:
                    mem[parts[0].strip()] = int(parts[1].strip().split()[0])
        total_gb = mem.get("MemTotal", 0) / (1024 * 1024)
        avail_gb = mem.get("MemAvailable", 0) / (1024 * 1024)
        used_gb = max(0.0, total_gb - avail_gb)
        pct = (used_gb / total_gb * 100.0) if total_gb > 0 else 0.0
        return f"{used_gb:.2f}/{total_gb:.2f}GB ({pct:.1f}%)"
    except Exception:
        return "N/A"


def get_disk() -> str:
    try:
        st = os.statvfs("/data/data/com.termux/files/home")
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        used = max(0, total - free)
        pct = (used / total * 100.0) if total > 0 else 0.0
        return f"{pct:.1f}%"
    except Exception:
        return "N/A"


def get_cpu() -> str:
    try:
        def snap():
            with open("/proc/stat", encoding="utf-8") as f:
                vals = [int(x) for x in f.readline().split()[1:]]
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            return idle, sum(vals)

        i1, t1 = snap()
        time.sleep(0.25)
        i2, t2 = snap()
        dt = max(1, t2 - t1)
        di = max(0, i2 - i1)
        used_pct = min(100.0, max(0.0, (dt - di) / dt * 100.0))
        return f"{used_pct:.1f}%"
    except Exception:
        return "0.0%"


def get_battery() -> str:
    for path in ["/sys/class/power_supply/battery/capacity", "/sys/class/power_supply/bms/capacity"]:
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    return f"Cloud / AC ({f.read().strip()}%)"
            except Exception:
                pass
    return "Cloud / AC"


def get_uptime() -> str:
    sec = int(time.time() - START_TIME)
    h, m = sec // 3600, (sec % 3600) // 60
    return f"{h}h {m}m" if h > 0 else f"{m}m"


def capture_or_find_image() -> str | None:
    # 1. Thử chụp màn hình trực tiếp bằng screencap (không root)
    try:
        if os.path.exists(TEMP_SCREENSHOT):
            os.remove(TEMP_SCREENSHOT)
        subprocess.run(["screencap", "-p", TEMP_SCREENSHOT], timeout=5, check=False)
        if os.path.exists(TEMP_SCREENSHOT) and os.path.getsize(TEMP_SCREENSHOT) > 1024:
            return TEMP_SCREENSHOT
    except Exception:
        pass

    # 2. Nếu có root (su), thử chụp qua su
    try:
        subprocess.run(["su", "-c", f"screencap -p {TEMP_SCREENSHOT} && chmod 666 {TEMP_SCREENSHOT}"], timeout=5, check=False)
        if os.path.exists(TEMP_SCREENSHOT) and os.path.getsize(TEMP_SCREENSHOT) > 1024:
            return TEMP_SCREENSHOT
    except Exception:
        pass

    # 3. Fallback: lấy ảnh mới nhất trong bộ nhớ máy
    patterns = [
        "/sdcard/Pictures/Screenshots/*.*",
        "/sdcard/DCIM/Screenshots/*.*",
        "/sdcard/Pictures/**/*.*",
        "/sdcard/DCIM/**/*.*",
    ]
    files = []
    for p in patterns:
        for f in glob.glob(p, recursive=True):
            if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) and os.path.isfile(f):
                files.append(f)
    if not files:
        return None
    files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
    return files[0]


def send_once(img_path: str | None) -> None:
    title = f"{BRAND_NAME} — {PROFILE_NAME}"
    payload = {
        "username": BRAND_NAME,
        "embeds": [
            {
                "title": title,
                "color": 3447003,
                "fields": [
                    {"name": "💻 CPU", "value": f"```\n{get_cpu()}\n```", "inline": False},
                    {"name": "🧠 RAM", "value": f"```\n{get_ram()}\n```", "inline": False},
                    {"name": "💾 Disk", "value": f"```\n{get_disk()}\n```", "inline": False},
                    {"name": "🔋 Pin", "value": f"```\n{get_battery()}\n```", "inline": False},
                    {"name": "⏱️ Uptime", "value": f"```\n{get_uptime()}\n```", "inline": False},
                ],
                "footer": {"text": f"{BRAND_NAME} • {PROFILE_NAME}"},
            }
        ],
    }

    fh = None
    files = None
    try:
        if img_path and os.path.isfile(img_path):
            filename = os.path.basename(img_path)
            mime = "image/png" if filename.lower().endswith(".png") else "image/jpeg"
            payload["embeds"][0]["image"] = {"url": f"attachment://{filename}"}
            fh = open(img_path, "rb")
            files = {"file": (filename, fh, mime)}

        resp = requests.post(
            WEBHOOK_URL,
            data={"payload_json": json.dumps(payload)},
            files=files,
            timeout=20,
        )
        print(f"[{time.strftime('%H:%M:%S')}] {title} -> HTTP {resp.status_code} | Ảnh: {img_path or 'Không có ảnh'}")
    except Exception as exc:
        print(f"[{time.strftime('%H:%M:%S')}] Lỗi gửi: {exc}")
    finally:
        if fh:
            fh.close()


def main() -> None:
    print(f"=== {BRAND_NAME} — {PROFILE_NAME} (Auto chụp & gửi {INTERVAL_SEC}s/lần) ===")
    while True:
        loop_start = time.monotonic()
        send_once(capture_or_find_image())
        elapsed = time.monotonic() - loop_start
        time.sleep(max(0.0, INTERVAL_SEC - elapsed))


if __name__ == "__main__":
    main()

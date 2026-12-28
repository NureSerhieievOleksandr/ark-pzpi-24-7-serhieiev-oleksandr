import argparse
import json
import random
import time
import urllib.error
import urllib.request
from pathlib import Path

CONFIG_PATH = Path("iot_config.json")
BUFFER_PATH = Path("iot_buffer.json")


def load_config() -> dict:
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {
        "server_url": "http://127.0.0.1:8000",
        "module_id": 1,
        "interval_sec": 1.0,
        "samples": 8,
        "temp_alarm_c": 35.0,
    }


def load_buffer() -> list[dict]:
    if BUFFER_PATH.exists():
        return json.loads(BUFFER_PATH.read_text(encoding="utf-8"))
    return []


def save_buffer(items: list[dict]) -> None:
    BUFFER_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


def local_filter_temp(values: list[float]) -> float:
    """Локальна фільтрація температури на IoT-пристрої (ковзне середнє)."""
    return round(sum(values) / len(values), 2) if values else 0.0


def send_packet(server_url: str, payload: dict) -> bool:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{server_url}/api/telemetry",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            print(f"[IoT] Sent -> HTTP {resp.status} | {payload}")
            return True
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"[OFFLINE] Server unavailable ({exc}). Buffering packet.")
        return False


def flush_buffer(server_url: str) -> None:
    buf = load_buffer()
    if not buf:
        return
    print(f"[BUFFER] Trying to flush {len(buf)} buffered packet(s)...")
    remaining = []
    for item in buf:
        if not send_packet(server_url, item):
            remaining.append(item)
    save_buffer(remaining)


def main() -> None:
    cfg = load_config()
    parser = argparse.ArgumentParser(description="IoT client simulator for Micro DC")
    parser.add_argument("--module-id", type=int, default=cfg["module_id"])
    parser.add_argument("--interval", type=float, default=cfg["interval_sec"])
    parser.add_argument("--samples", type=int, default=cfg["samples"])
    parser.add_argument("--temp-alarm", type=float, default=cfg["temp_alarm_c"])
    args = parser.parse_args()

    print(
        f"[CONFIG] server={cfg['server_url']} | module_id={args.module_id} | "
        f"interval={args.interval}s | temp_alarm={args.temp_alarm}°C"
    )
    flush_buffer(cfg["server_url"])

    temp_window: list[float] = []
    for _ in range(args.samples):
        temp = round(random.uniform(22.0, 37.0), 1)
        hum = round(random.uniform(35.0, 68.0), 1)
        door_open = random.random() < 0.15
        current_a = round(random.uniform(2.0, 9.5), 2)

        temp_window.append(temp)
        if len(temp_window) > 3:
            temp_window.pop(0)

        avg_t = local_filter_temp(temp_window)
        if avg_t > args.temp_alarm:
            print(f"[ALERT] Local temp threshold exceeded: {avg_t} °C > {args.temp_alarm} °C")

        payload = {
            "module_id": args.module_id,
            "temperature_c": temp,
            "humidity_pct": hum,
            "door_open": door_open,
            "current_a": current_a,
        }

        if not send_packet(cfg["server_url"], payload):
            buf = load_buffer()
            buf.append(payload)
            save_buffer(buf)

        time.sleep(args.interval)


if __name__ == "__main__":
    main()

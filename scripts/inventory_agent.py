#!/usr/bin/env python
"""
Автономный агент инвентаризации установленного ПО для АИС «SoftCycle».
Пример запуска:
    python scripts/inventory_agent.py --simulate --url http://localhost:8000/api/v1/inventory/report/
"""
import argparse
import json
import os
import platform
import socket
import urllib.request


def build_simulation_payload() -> dict:
    return {
        "inventory_number": "INV-AGENT-707",
        "hostname": "WS-DEV-AGENT01",
        "ip_address": "192.168.10.77",
        "os_name": "Astra Linux Special Edition 1.7",
        "installed_software": [
            {"name": "Astra Linux Special Edition", "version": "1.7"},
            {"name": "МойОфис Стандартный", "version": "2.6"},
            {"name": "Shadow IT Unlicensed App", "version": "4.2"},
        ],
    }


def build_local_payload() -> dict:
    hostname = socket.gethostname()
    try:
        ip_addr = socket.gethostbyname(hostname)
    except OSError:
        ip_addr = "127.0.0.1"

    return {
        "inventory_number": f"INV-{hostname.upper()}",
        "hostname": hostname,
        "ip_address": ip_addr,
        "os_name": f"{platform.system()} {platform.release()}",
        "installed_software": [
            {"name": "Python Runtime", "version": platform.python_version()},
            {"name": "МойОфис Стандартный", "version": "2.6"},
        ],
    }


def main():
    parser = argparse.ArgumentParser(description="Агент инвентаризации ПО АИС SoftCycle")
    parser.add_argument(
        "--url",
        default=os.environ.get("SOFTCYCLE_API_URL", "http://localhost:8000/api/v1/inventory/report/"),
        help="URL эндпоинта приема телеметрии",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("INVENTORY_API_TOKEN", "secret-inventory-agent-token-2026"),
        help="Секретный X-API-Token",
    )
    parser.add_argument(
        "--simulate",
        action="store_true",
        help="Отправить демонстрационный пакет с тестовой рабочей станции",
    )
    args = parser.parse_args()

    payload = build_simulation_payload() if args.simulate else build_local_payload()
    data_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(
        args.url,
        data=data_bytes,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "X-API-Token": args.token,
        },
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=10) as resp:
        body = resp.read().decode("utf-8")
        print(f"[OK] HTTP {resp.status}: {body}")


if __name__ == "__main__":
    main()
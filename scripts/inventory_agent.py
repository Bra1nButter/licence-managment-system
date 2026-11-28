#!/usr/bin/env python
"""
Автономный агент инвентаризации установленного ПО для АИС «SoftCycle».
Пример запуска:
    python scripts/inventory_agent.py --simulate --url http://localhost:8000/api/v1/inventory/report/
"""
import argparse
import importlib.metadata
import json
import os
import platform
import socket
import sys
import urllib.error
import urllib.request


def build_simulation_payload(full_snapshot: bool = False) -> dict:
    return {
        "inventory_number": "INV-AGENT-707",
        "hostname": "WS-DEV-AGENT01",
        "ip_address": "192.168.10.77",
        "os_name": "Astra Linux Special Edition 1.7",
        "full_snapshot": full_snapshot,
        "installed_software": [
            {"name": "Astra Linux Special Edition", "version": "1.7"},
            {"name": "МойОфис Стандартный", "version": "2.6"},
            {"name": "Shadow IT Unlicensed App", "version": "4.2"},
        ],
    }


def _collect_python_packages(limit: int = 10) -> list[dict]:
    packages = []
    try:
        for dist in sorted(importlib.metadata.distributions(), key=lambda d: (d.metadata.get("Name") or "").lower()):
            name = dist.metadata.get("Name")
            version = dist.version or "1.0"
            if name:
                packages.append({"name": name, "version": version})
            if len(packages) >= limit:
                break
    except Exception:
        pass
    return packages


def build_local_payload(full_snapshot: bool = False) -> dict:
    hostname = socket.gethostname()
    try:
        ip_addr = socket.gethostbyname(hostname)
    except OSError:
        ip_addr = "127.0.0.1"

    installed = [
        {"name": f"{platform.system()} OS", "version": platform.release() or "1.0"},
        {"name": "Python Runtime", "version": platform.python_version()},
    ]
    installed.extend(_collect_python_packages(limit=8))

    return {
        "inventory_number": f"INV-{hostname.upper()}",
        "hostname": hostname,
        "ip_address": ip_addr,
        "os_name": f"{platform.system()} {platform.release()}",
        "full_snapshot": full_snapshot,
        "installed_software": installed,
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
    parser.add_argument(
        "--full-snapshot",
        action="store_true",
        help="Отправить полный снимок (деактивировать отсутствующее на ПК ПО)",
    )
    args = parser.parse_args()

    payload = (
        build_simulation_payload(full_snapshot=args.full_snapshot)
        if args.simulate
        else build_local_payload(full_snapshot=args.full_snapshot)
    )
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

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8")
            print(f"[OK] HTTP {resp.status}: {body}")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        print(f"[ERROR] HTTP {exc.code} при обращении к {args.url}: {err_body}", file=sys.stderr)
        sys.exit(1)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"[ERROR] Сетевая ошибка при обращении к {args.url}: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
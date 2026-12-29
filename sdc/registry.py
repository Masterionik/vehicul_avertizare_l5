"""Simple JSON registry for connected devices."""

from __future__ import annotations

import json
import os
import re
import socket
import threading
from functools import wraps
from mcd import ownership
from pathlib import Path
from typing import Any

from mcd import config as mcd_config

from .profile import ProjectProfile


def _is_likely_hardware_serial_port(device: str, description: str = "", hwid: str = "") -> bool:
    """Keep only real USB serial devices and ignore Linux system console ports."""
    value = (device or "").lower()
    info = f"{description or ''} {hwid or ''}".lower()
    allowed_prefixes = (
        "/dev/ttyacm",
        "/dev/ttyusb",
        "/dev/tty.usb",
        "/dev/cu.usb",
        "/dev/rfcomm",
    )
    blocked_prefixes = (
        "/dev/ttys",
        "/dev/ttys",
        "/dev/ttyama",
        "/dev/tty0",
        "/dev/tty1",
        "/dev/tty2",
        "/dev/tty3",
        "/dev/tty4",
        "/dev/tty5",
        "/dev/tty6",
    )
    if any(value.startswith(prefix) for prefix in blocked_prefixes):
        return False
    if any(value.startswith(prefix) for prefix in allowed_prefixes):
        return True
    if any(keyword in info for keyword in ("meshtastic", "heltec", "zigbee", "xbee", "wireless stick", "usb serial")):
        return True
    return False


_EXTRA_MESH_HINTS = ("meshtastic", "esp32", "wireless stick")
_FTDI_VIDS = {"0x0403", "1027"}


def classify_port(device: str, description: str = "", hwid: str = "", by_id: str = "", vid=None) -> str:
    """Classify a serial port as "xbee", "meshtastic" or "unknown" from vendor/product strings."""
    text = " ".join(part for part in (by_id, description, hwid) if part)
    kind = mcd_config.classify_serial_id(text)
    if kind == "unknown" and any(h in text.lower() for h in _EXTRA_MESH_HINTS):
        kind = "meshtastic"
    if kind == "unknown" and "zigbee" in text.lower():
        kind = "xbee"
    if kind == "unknown" and str(vid or "").lower() in _FTDI_VIDS:
        kind = "xbee"          # FTDI bridge: the XBee USB adapter
    return kind


def _by_id_names() -> dict[str, str]:
    """Map the real device path to its /dev/serial/by-id name."""
    return {item["realpath"]: item["path"] for item in mcd_config.list_serial_devices()}


def scan_serial_ports() -> list[dict[str, Any]]:
    """Return serial port metadata for USB devices discovered on the host."""
    try:
        import serial.tools.list_ports as list_ports
    except Exception:
        return []

    discovered: list[dict[str, Any]] = []
    by_id = _by_id_names()
    for port in list_ports.comports():
        if isinstance(port, dict):
            info = port
        else:
            info = {
                "device": getattr(port, "device", ""),
                "description": getattr(port, "description", "") or "",
                "hwid": getattr(port, "hwid", "") or "",
                "vid": getattr(port, "vid", None),
                "pid": getattr(port, "pid", None),
            }

        device = str(info.get("device") or "").strip()
        if not device:
            continue

        description = str(info.get("description") or "").strip()
        hwid = str(info.get("hwid") or "").strip()
        if not _is_likely_hardware_serial_port(device, description, hwid):
            continue

        paired = (info.get("vid") or "", info.get("pid") or "")
        label = description or device
        if not label or str(label).lower() in {"n/a", "na", "unknown"}:
            label = device
        if not label and hwid:
            label = hwid

        discovered.append({
            "device": device,
            "label": label,
            "description": description,
            "hwid": hwid,
            "vid": paired[0],
            "pid": paired[1],
            "by_id": by_id.get(os.path.realpath(device), ""),
        })
    return discovered


def serialized(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self._mutex:
            return method(self, *args, **kwargs)
    return call


class DeviceRegistry:
    """Manage and persist a small list of configured devices."""

    def __init__(self, path: str | Path | None = None):
        self._mutex = threading.RLock()
        if path is None:
            project_root = Path(__file__).resolve().parent.parent
            self.path = project_root / "data" / "devices.json"
        else:
            self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._save([])
        self._active_links: dict[str, Any] = {}
        self._project_profile = ProjectProfile()

    def _load(self) -> list[dict[str, Any]]:
        try:
            content = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        if not content.strip():
            return []
        data = json.loads(content)
        return data if isinstance(data, list) else []

    def _save(self, devices: list[dict[str, Any]]) -> None:
        self.path.write_text(json.dumps(devices, indent=2), encoding="utf-8")

    @serialized
    def list_devices(self) -> list[dict[str, Any]]:
        records = self._load()
        for device in records:
            link = self._active_links.get(device["id"])
            if link:
                device["link"] = link.info()
                device["state"] = "SIMULATED" if link.simulated else link.state()
            elif device["state"] == "connected" and device["transport"] != "sim":
                device["state"] = "disconnected"
        return records

    def get_device(self, device_id: str) -> dict[str, Any] | None:
        for device in self._load():
            if device.get("id") == device_id:
                return device
        return None

    @serialized
    def add_device(self, device: dict[str, Any]) -> dict[str, Any]:
        devices = self._load()
        record = dict(device)
        record.setdefault("id", f"d{len(devices) + 1}")
        record.setdefault("transport", "sim")
        record.setdefault("role", "Simulated vehicle")
        record.setdefault("state", "connected")
        if any(d["id"] == record["id"] for d in devices):
            self.remove_device(record["id"])
            devices = self._load()
        devices.append(record)
        self._save(devices)
        return record

    @serialized
    def remove_device(self, device_id: str) -> bool:
        devices = self._load()
        filtered = [d for d in devices if d.get("id") != device_id]
        if len(filtered) == len(devices):
            return False
        link = self._active_links.pop(device_id, None)
        if link:
            link.disconnect()
        self._save(filtered)
        return True

    def _save_device(self, updated: dict[str, Any]) -> dict[str, Any]:
        devices = self._load()
        for idx, item in enumerate(devices):
            if item.get("id") == updated.get("id"):
                devices[idx] = updated
                self._save(devices)
                return updated
        devices.append(updated)
        self._save(devices)
        return updated

    def _parse_tcp_endpoint(self, device: dict[str, Any]) -> tuple[str, int]:
        raw = str(device.get("address") or "").strip()
        if not raw:
            raise ValueError("TCP address is missing")

        if ":" in raw:
            host, port_text = raw.rsplit(":", 1)
            host = host.strip()
            port = int(port_text.strip() or "4403")
        else:
            host = raw
            port = int(device.get("port") or 4403)

        if not host:
            raise ValueError("Invalid TCP host")
        return host, port

    def _serial_probe(self, device: dict[str, Any]) -> None:
        port = str(device.get("port") or device.get("address") or "").strip()
        if not port:
            raise ValueError("Serial port is missing")
        try:
            import serial
        except Exception as exc:
            raise RuntimeError("pyserial is not installed") from exc
        # Open+close validates that the serial port exists and is not busy.
        with ownership.acquire(port), serial.Serial(port=port, exclusive=True, baudrate=115200, timeout=1):
            pass

    def _tcp_probe(self, device: dict[str, Any]) -> None:
        host, port = self._parse_tcp_endpoint(device)
        with socket.create_connection((host, port), timeout=2):
            return

    def _build_link(self, device: dict[str, Any]):
        transport = str(device.get("transport") or "sim").strip().lower()
        address = str(device.get("by_id") or device.get("address") or device.get("port") or "").strip()
        if transport in {"sim", "simulated"}:
            return None
        if transport in {"serial", "usb", "meshtastic", "lora"} and (address.startswith("/dev/") or "tty" in address.lower()):
            from .meshtastic_link import MeshtasticLink
            return MeshtasticLink(port=address, name=str(device.get("id") or "serial"))
        if transport in {"tcp", "wifi", "meshtastic", "lora"}:
            from .meshtastic_link import MeshtasticLink
            host, port = self._parse_tcp_endpoint(device)
            return MeshtasticLink(host=host, portnum=port, name=str(device.get("id") or "tcp"))
        return None

    def _resolve_node_id(self, device: dict[str, Any]) -> str:
        node = str(device.get("node_id") or "").strip()
        if node:
            return node
        role = str(device.get("role") or "").lower()
        if "v2" in role:
            return "V2"
        if "v3" in role:
            return "V3"
        return str(device.get("id") or "pi")

    def _test_payload(self, device: dict[str, Any]) -> str:
        label = str(device.get("label") or device.get("id") or "XIAO")
        node = self._resolve_node_id(device)
        return f"TEST-MESH {label} {node} meshtastic_ok"

    def profile_preview(self, device_id: str) -> dict[str, Any]:
        device = self.get_device(device_id)
        if device is None:
            raise KeyError("device not found")
        current = {
            "region": str(device.get("region") or "UNKNOWN"),
            "preset": str(device.get("preset") or "UNKNOWN"),
            "channel_name": str(device.get("channel_name") or "UNKNOWN"),
        }
        target = self._project_profile.as_dict()
        diff = self._project_profile.diff(current)
        return {
            "device_id": device_id,
            "target": target,
            "current": current,
            "diff": diff,
            "compatible": not bool(diff),
        }

    def apply_profile(self, device_id: str) -> dict[str, Any]:
        device = self.get_device(device_id)
        if device is None:
            raise KeyError("device not found")
        target = self._project_profile.as_dict()
        device["region"] = target["region"]
        device["preset"] = target["preset"]
        device["channel_name"] = target["channel_name"]
        device["last_action"] = "apply-profile"
        device["last_message"] = "Profile applied: EU_868 / LONG_FAST / VEH"
        if device.get("state") != "error":
            device["state"] = "connected"
        self._save_device(device)
        return {
            "device": device,
            "result": {
                "ok": True,
                "message": device["last_message"],
                "target": target,
            },
        }

    def probe_device(self, device: dict[str, Any]) -> dict[str, Any]:
        transport = str(device.get("transport") or "sim").strip().lower()
        if transport in {"sim", "simulated"}:
            return {"ok": True, "message": "Simulated device: OK"}
        if mcd_config.forces_simulation():
            return {"ok": False, "message": "SIMULATED: physical probes blocked"}
        try:
            if transport in {"serial", "usb"}:
                self._serial_probe(device)
                return {"ok": True, "message": "Serial port reachable"}
            if transport in {"tcp", "wifi", "meshtastic", "lora"}:
                self._tcp_probe(device)
                return {"ok": True, "message": "TCP connection active"}
            return {"ok": False, "message": f"Unknown transport: {transport}"}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

    @serialized
    def close(self):
        for link in self._active_links.values():
            link.disconnect()
        self._active_links.clear()

    @serialized
    def connect_device(self, device_id: str) -> dict[str, Any]:
        device = self.get_device(device_id)
        if device is None:
            raise KeyError("device not found")
        if device.get("transport") == "serial" and device.get("type") != "meshtastic":
            return {"device": device, "result": {"ok": False, "message": "Unidentified Meshtastic port"}}
        link = self._active_links.get(device_id) or self._build_link(device)
        if link is None:
            result = self.probe_device(device)
        else:
            opened = link.connect(background=True)
            if link.state() == "connecting":
                self._active_links[device_id] = link
                result = {"ok": True, "message": "Connection pending"}
            elif opened or link.is_connected():
                self._active_links[device_id] = link
                result = {"ok": True, "message": "SIMULATED connection" if link.simulated else "Meshtastic connection active"}
            else:
                link.disconnect()
                result = {"ok": False, "message": link.info().get("error") or "connection failed"}
        device["last_action"] = "connect"
        device["last_message"] = result["message"]
        device["state"] = (link.state() if link else "connected") if result["ok"] else "error"
        self._save_device(device)
        return {"device": device, "result": result}

    @serialized
    def disconnect_device(self, device_id: str) -> dict[str, Any]:
        device = self.get_device(device_id)
        if device is None:
            raise KeyError("device not found")
        link = self._active_links.pop(device_id, None)
        if link is not None:
            try:
                link.disconnect()
            except Exception:
                pass
        device["state"] = "disconnected"
        device["last_action"] = "disconnect"
        device["last_message"] = "Device disconnected"
        self._save_device(device)
        return {"device": device, "result": {"ok": True, "message": device["last_message"]}}

    @serialized
    def send_test(self, device_id: str) -> dict[str, Any]:
        device = self.get_device(device_id)
        if device is None:
            raise KeyError("device not found")

        node_id = self._resolve_node_id(device)
        test_text = self._test_payload(device)
        link = self._active_links.get(device_id) or self._build_link(device)
        if link is not None and not link.simulated:
            return {"device": device, "result": {"ok": False, "message": "Use the verified pair RF diagnostic"}}
        if link is not None:
            transport_name = str(device.get("transport") or "serial").strip().lower()
            try:
                if not link.is_connected():
                    link.connect(timeout=14)
                sent = link.send_text(node_id, test_text)
                status_ok = sent > 0
                if status_ok:
                    message = ("SIMULATED " if link.simulated else "") + f"Local test sent to {node_id} through {transport_name}: {sent} bytes (Meshtastic)."
                else:
                    message = f"Test failed through {transport_name}: no payload was confirmed."
                result = {"ok": status_ok, "message": message}

            except Exception as exc:  # pragma: no cover - hardware/network volatility
                result = {"ok": False, "message": f"Test failed through {transport_name}: {exc}"}
            finally:
                if device_id not in self._active_links:
                    link.disconnect()
        else:
            result = self.probe_device(device)
            if result["ok"]:
                result["message"] = f"Simulated test for {node_id}: payload validated (no radio used)."

        device["last_action"] = "send-test"
        device["last_test"] = "ok" if result["ok"] else "failed"
        device["last_message"] = result["message"]
        if result["ok"]:
            device["state"] = "connected"
        self._save_device(device)
        return {"device": device, "result": result, "preview": {"node": node_id, "payload": test_text}}

    @serialized
    def scan(self) -> list[dict[str, Any]]:
        devices = self._load()
        by_address = {
            str(item.get("address") or item.get("port") or "").strip(): item
            for item in devices
            if (item.get("address") or item.get("port"))
        }
        ports = scan_serial_ports()
        if ports:
            detected = []
            seen: set[str] = set()
            for port in ports:
                device = str(port.get("device") or "").strip()
                if not device or device in seen:
                    continue
                description = str(port.get("description") or "").strip()
                hwid = str(port.get("hwid") or "").strip()
                if not _is_likely_hardware_serial_port(device, description, hwid):
                    continue
                seen.add(device)
                kind = classify_port(device, description, hwid, str(port.get("by_id") or ""), port.get("vid"))
                role = {"meshtastic": "Meshtastic (LoRa)", "xbee": "Zigbee (XBee)"}.get(kind, "Unknown USB serial")
                label = port.get("label") or description or device
                if not label or str(label).lower() in {"n/a", "na", "unknown"}:
                    label = device
                existing = by_address.get(device)
                record = {
                    "id": (existing or {}).get("id") or (re.sub(r"[^a-zA-Z0-9]+", "-", device).strip("-") or f"dev-{len(detected)+1}"),
                    "label": label,
                    "type": {"xbee": "zigbee"}.get(kind, kind),
                    "transport": "serial",
                    "address": device,
                    "port": device,
                    "role": role,
                    "state": (existing or {}).get("state") or "discovered",
                    "description": description,
                    "hwid": hwid,
                    "by_id": str(port.get("by_id") or ""),
                    "region": (existing or {}).get("region") or "UNKNOWN",
                    "preset": (existing or {}).get("preset") or "UNKNOWN",
                    "channel_name": (existing or {}).get("channel_name") or "UNKNOWN",
                    "last_message": (existing or {}).get("last_message") or "",
                }
                detected.append(record)
            if detected:
                ids = {item["id"] for item in detected}
                saved = [item for item in devices if item["id"] not in ids]
                self._save(detected + saved)
                return detected
        return []

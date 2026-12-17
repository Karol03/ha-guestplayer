from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from ipaddress import ip_address

import http_sfv

_HEADER_MAX = 1024
_MODEL_MAX = 64
_VERSION = re.compile(r"[0-9]+(?:\.[0-9]+)*")
_USER_AGENT_PRODUCT = re.compile(r"[A-Za-z][A-Za-z0-9_.+-]*/[0-9]+(?:\.[0-9]+)+(?=\s|\(|$)")
_ADDRESS_WITH_PORT_OR_BRACKETS = re.compile(r"\[([^\[\]]+)\](?::[0-9]+)?|([^:]+):[0-9]+")

_SYSTEMS = {
    "android": "Android", "chrome os": "ChromeOS", "chromium os": "ChromeOS",
    "ios": "iOS", "ipados": "iPadOS", "linux": "Linux", "macos": "macOS", "windows": "Windows",
}
_BRANDS = {
    "android webview": "Android WebView", "brave": "Brave",
    "google chrome": "Chrome", "microsoft edge": "Edge",
    "opera": "Opera", "opera gx": "Opera GX", "samsung internet": "Samsung Internet",
    "vivaldi": "Vivaldi", "chromium": "Chromium",
}
_UA_BROWSERS = (
    ("Edge", r"\b(?:EdgA?|EdgiOS|Edge)/([\d.]+)"),
    ("Opera", r"\b(?:OPR|OPT)/([\d.]+)"),
    ("Samsung Internet", r"\bSamsungBrowser/([\d.]+)"),
    ("Vivaldi", r"\bVivaldi/([\d.]+)"),
    ("Firefox", r"\b(?:Firefox|FxiOS)/([\d.]+)"),
    ("Android WebView", r"\bAndroid\b[^)]*;\s*wv\).*?\bChrome/([\d.]+)"),
    ("Chrome", r"\b(?:Chrome|CriOS)/([\d.]+)"),
    ("Chromium", r"\bChromium/([\d.]+)"),
)
_UA_SYSTEMS = (
    ("iPadOS", r"\biPad\b[^;)]*;\s*(?:CPU )?OS ([\d_]+)"),
    ("iOS", r"\b(?:CPU iPhone OS|iPhone OS) ([\d_]+)"),
    ("Android", r"\bAndroid(?: ([\d.]+))?"),
    ("ChromeOS", r"\bCrOS \S+ ([\d.]+)"),
    ("Windows", r"\bWindows\b"),
    ("macOS", r"\bMac OS X(?: ([\d_.]+))?"),
    ("Linux", r"\bLinux\b"),
)


@dataclass(frozen=True)
class DeviceSummary:
    model: str | None = None
    system: str | None = None
    system_version: str | None = None
    browser: str | None = None
    browser_version: str | None = None


def _header(headers: Mapping[str, str], key: str) -> str:
    value = headers.get(key, "")
    return value if len(value) <= _HEADER_MAX else ""


def _parse(field: http_sfv.Item | http_sfv.List, value: str) -> bool:
    if not value:
        return False
    try:
        field.parse(value.encode("ascii"))
    except ValueError:
        return False
    return True


def _quoted(headers: Mapping[str, str], key: str) -> str:
    item = http_sfv.Item()
    if _parse(item, _header(headers, key)) and type(item.value) is str:
        return item.value.strip()
    return ""


def _version(value: object) -> str | None:
    if type(value) is str and len(value) <= 32 and _VERSION.fullmatch(value):
        return value
    return None


def _device_model(model: str, ua: str) -> str | None:
    if not model or len(model) > _MODEL_MAX or not model.isprintable():
        return None
    if model == ua.strip() or _USER_AGENT_PRODUCT.match(model):
        return None
    endpoint = _ADDRESS_WITH_PORT_OR_BRACKETS.fullmatch(model)
    address = (endpoint[1] or endpoint[2]) if endpoint else model
    try:
        ip_address(address)
    except ValueError:
        return model
    return None


def _brands(headers: Mapping[str, str], key: str) -> dict[str, str | None]:
    brands = http_sfv.List()
    result: dict[str, str | None] = {}
    if _parse(brands, _header(headers, key)):
        for item in brands:
            if isinstance(item, http_sfv.Item) and type(item.value) is str:
                brand = _BRANDS.get(item.value.casefold())
                if brand:
                    result[brand] = _version(item.params.get("v"))
    return result


def _ua_details(ua: str, patterns: tuple[tuple[str, str], ...]) -> tuple[str | None, str | None]:
    for name, pattern in patterns:
        match = re.search(pattern, ua)
        if match:
            version = (match[1] or "").replace("_", ".") if match.lastindex else ""
            return name, _version(version)
    return None, None


def _browser(headers: Mapping[str, str], ua: str) -> tuple[str | None, str | None]:
    full = _brands(headers, "sec-ch-ua-full-version-list")
    low = _brands(headers, "sec-ch-ua")
    legacy, legacy_version = _ua_details(ua, _UA_BROWSERS)
    if not legacy and " Safari/" in ua:
        legacy, legacy_version = _ua_details(ua, (("Safari", r"\bVersion/([\d.]+)"),))
    if legacy_version and legacy_version.endswith(".0.0.0"):
        legacy_version = legacy_version.split(".", 1)[0]

    specific = (brand for brand in (*full, *low, legacy) if brand not in (None, "Chromium"))
    browser = next(specific, None)
    if not browser and (full or low or legacy):
        browser = "Chromium"
    if not browser:
        return None, None
    return browser, full.get(browser) or low.get(browser) or (legacy_version if browser == legacy else None)


def summarize_device(headers: Mapping[str, str]) -> DeviceSummary:
    ua = _header(headers, "user-agent")
    model = _device_model(_quoted(headers, "sec-ch-ua-model"), ua)
    system = _SYSTEMS.get(_quoted(headers, "sec-ch-ua-platform").casefold())
    legacy_system, legacy_version = _ua_details(ua, _UA_SYSTEMS)
    system_version = _version(_quoted(headers, "sec-ch-ua-platform-version")) if system else None
    system = system or legacy_system
    browser, browser_version = _browser(headers, ua)
    if system == "Windows":
        # The hint is a Windows API contract version, not a release number.
        system_version = None
    elif not system_version and system == legacy_system:
        system_version = legacy_version
        if "Chrome/" in ua and (system, system_version) in {("Android", "10"), ("macOS", "10.15.7")}:
            system_version = None
    if system == "Android" and system_version:
        while system_version.endswith(".0"):
            system_version = system_version[:-2]
    return DeviceSummary(model, system, system_version, browser, browser_version)

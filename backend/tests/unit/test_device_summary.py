import pytest
from app.services.device_summary import summarize_device


def test_full_hints_prefer_specific_browser_and_keep_quoted_model() -> None:
    summary = summarize_device({
        "sec-ch-ua-model": '"Example, Model"',
        "sec-ch-ua-platform": '"Android"',
        "sec-ch-ua-platform-version": '"15.0.0"',
        "sec-ch-ua-full-version-list": '"Chromium";v="131.0", "Not;A Brand";v="99", "Microsoft Edge";v="131.4"',
        "sec-ch-ua": '"Microsoft Edge";v="131"',
    })
    assert (summary.model, summary.system, summary.system_version) == ("Example, Model", "Android", "15")
    assert (summary.browser, summary.browser_version) == ("Edge", "131.4")


@pytest.mark.parametrize("model", [
    "", '""', '"unterminated', "Pixel", '"bad\x07model"', f'"{"a" * 65}"', f'"{"a" * 1024}"',
    '"192.0.2.12"', '"192.0.2.12:443"', '"2001:db8::1"', '"[2001:db8::1]"',
    '"[2001:db8::1]:443"', '"Mozilla/5.0 (X11; Linux x86_64)"',
])
def test_unusable_model_does_not_hide_legacy_safari_details(model) -> None:
    summary = summarize_device({
        "sec-ch-ua-model": model,
        "user-agent": (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) "
            "AppleWebKit/605.1.15 Version/18.2 Mobile/15E148 Safari/604.1"
        ),
    })
    assert summary.model is None
    assert (summary.system, summary.system_version, summary.browser, summary.browser_version) == (
        "iOS", "18.2", "Safari", "18.2",
    )


def test_model_keeps_a_legitimate_slash_suffix() -> None:
    summary = summarize_device({"sec-ch-ua-model": '"SM-S928B/DS"'})
    assert summary.model == "SM-S928B/DS"


def test_bad_full_list_uses_low_entropy_without_inventing_windows_version() -> None:
    summary = summarize_device({
        "sec-ch-ua-platform": '"Windows"',
        "sec-ch-ua-platform-version": '"14.0.0"',
        "sec-ch-ua-full-version-list": '"Google Chrome";v="broken',
        "sec-ch-ua": '"Not:A-Brand";v="99", "Google Chrome";v="131"',
        "user-agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/131.0.0.0 Safari/537.36",
    })
    assert (summary.system, summary.system_version, summary.browser, summary.browser_version) == (
        "Windows", None, "Chrome", "131",
    )


def test_fixed_android_ua_values_do_not_supply_model_or_reduced_version() -> None:
    summary = summarize_device({
        "user-agent": "Mozilla/5.0 (Linux; Android 10; K) Chrome/131.0.0.0 Mobile Safari/537.36"
    })
    assert (summary.model, summary.system, summary.system_version, summary.browser, summary.browser_version) == (
        None, "Android", None, "Chrome", "131",
    )


@pytest.mark.parametrize(
    ("headers", "marker", "browser", "version"),
    [
        ({
            "sec-ch-ua-full-version-list": '"Chromium";v="131.0", "Android WebView";v="131.0.6778.81"',
        }, "", "Android WebView", "131.0.6778.81"),
        ({}, "; wv", "Android WebView", "131.0.6778.80"),
        ({}, "", "Chrome", "131.0.6778.80"),
    ],
)
def test_android_webview_is_distinguished_from_standalone_chrome(headers, marker, browser, version) -> None:
    summary = summarize_device({
        **headers,
        "user-agent": (
            f"Mozilla/5.0 (Linux; Android 15; Pixel 8 Build/AP3A{marker}) "
            "AppleWebKit/537.36 Version/4.0 Chrome/131.0.6778.80 Mobile Safari/537.36"
        ),
    })
    assert (summary.browser, summary.browser_version) == (browser, version)

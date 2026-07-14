"""Skyscannerの検索結果ページをブラウザで取得する。"""

from __future__ import annotations

from dataclasses import dataclass
import subprocess
from urllib.parse import urlparse


ALLOWED_SKYSCANNER_DOMAINS = (
    "skyscanner.com",
    "skyscanner.jp",
    "skyscanner.net",
    "skyscanner.co.th",
)


class FetchError(RuntimeError):
    """検索結果ページを取得できなかった場合のエラー。"""


def validate_skyscanner_url(url: str) -> str:
    """安全なSkyscanner HTTPS URLか検証して正規化する。"""
    url = url.strip()
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower().rstrip(".")

    if parsed.scheme != "https":
        raise ValueError("URLは https:// から始まるものを指定してください。")
    if parsed.username or parsed.password or parsed.port:
        raise ValueError("ユーザー情報やポート番号を含むURLは指定できません。")
    if not any(
        hostname == domain or hostname.endswith(f".{domain}")
        for domain in ALLOWED_SKYSCANNER_DOMAINS
    ):
        raise ValueError("Skyscannerの検索結果URLを指定してください。")
    return url


@dataclass(frozen=True)
class FetchResult:
    html: str
    final_url: str
    title: str


class BraveAppleScriptFetcher:
    """macOSのApple Eventsで、現在のBraveタブのDOMを直接取得する。"""

    def _run_osascript(self, script: str) -> str:
        try:
            result = subprocess.run(
                ["osascript", "-e", script], capture_output=True, text=True, check=True
            )
        except FileNotFoundError as exc:
            raise FetchError("macOSのosascriptが見つかりません。") from exc
        except subprocess.CalledProcessError as exc:
            details = (exc.stderr or exc.stdout or "").strip()
            if "turned off" in details or "Apple Events" in details:
                raise FetchError(
                    "Braveで『表示 → デベロッパー → Apple EventsからのJavaScriptを許可』を"
                    "一度有効にしてから再実行してください。"
                ) from exc
            raise FetchError(f"Braveを操作できません: {details}") from exc
        return result.stdout

    def _validate_html(self, html_source: str, context: str) -> str:
        if not html_source or "<html" not in html_source.lower():
            raise FetchError(f"Braveの{context}からHTMLを取得できませんでした。")
        return html_source

    def fetch_active(self) -> FetchResult:
        url_script = 'tell application "Brave Browser" to get URL of active tab of front window'
        html_script = (
            'tell application "Brave Browser" to execute active tab of front window '
            'javascript "document.documentElement.outerHTML"'
        )
        try:
            active_url = validate_skyscanner_url(self._run_osascript(url_script).strip())
            html_source = self._run_osascript(html_script)
        except ValueError as exc:
            raise FetchError("現在アクティブなタブがSkyscannerではありません。Skyscannerのタブを選択してください。") from exc

        return FetchResult(
            html=self._validate_html(html_source, "アクティブタブ"),
            final_url=active_url,
            title="Brave active tab",
        )

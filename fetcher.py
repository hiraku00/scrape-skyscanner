"""Skyscannerの検索結果ページをブラウザで取得する。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import subprocess
from urllib.parse import urlparse

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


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


class BrowserFetcher:
    """Playwright Chromiumで動的描画後のHTMLを取得する。"""

    ticket_selector = '[class*="FlightsTicket_container"]'

    def __init__(
        self,
        *,
        headless: bool = False,
        timeout_ms: int = 90_000,
        profile_dir: Path | None = None,
    ) -> None:
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.profile_dir = profile_dir or Path(".browser-profile")

    def fetch(self, url: str) -> FetchResult:
        url = validate_skyscanner_url(url)
        self.profile_dir.mkdir(parents=True, exist_ok=True)

        try:
            with sync_playwright() as playwright:
                context = playwright.chromium.launch_persistent_context(
                    str(self.profile_dir),
                    headless=self.headless,
                    viewport={"width": 1440, "height": 1000},
                    locale="ja-JP",
                )
                try:
                    page = context.pages[0] if context.pages else context.new_page()
                    page.set_default_timeout(self.timeout_ms)
                    page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                    self._accept_cookies(page)
                    page.locator(self.ticket_selector).first.wait_for(
                        state="attached", timeout=self.timeout_ms
                    )
                    self._load_visible_results(page)
                    return FetchResult(
                        html=page.content(),
                        final_url=page.url,
                        title=page.title(),
                    )
                finally:
                    context.close()
        except PlaywrightTimeoutError as exc:
            raise FetchError(
                "検索結果の表示を確認できませんでした。ブラウザ上でCAPTCHAや確認画面が"
                "表示されていないか確認し、もう一度実行してください。"
            ) from exc
        except FetchError:
            raise
        except Exception as exc:
            raise FetchError(f"ブラウザでページを取得できませんでした: {exc}") from exc

    def _accept_cookies(self, page) -> None:
        labels = ("すべて同意", "同意する", "Accept all", "Accept")
        for label in labels:
            try:
                button = page.get_by_role("button", name=label, exact=True)
                if button.count() and button.first.is_visible():
                    button.first.click(timeout=2_000)
                    return
            except PlaywrightTimeoutError:
                continue

    def _load_visible_results(self, page) -> None:
        """遅延描画されるカードを、件数が安定するまで読み込む。"""
        previous_count = -1
        stable_rounds = 0
        for _ in range(12):
            count = page.locator(self.ticket_selector).count()
            if count == previous_count:
                stable_rounds += 1
            else:
                stable_rounds = 0
            if stable_rounds >= 2:
                break
            previous_count = count
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(700)


class BraveActiveTabFetcher(BrowserFetcher):
    """リモートデバッグ有効なBraveの現在アクティブなタブを取得する。"""

    def __init__(self, *, cdp_url: str = "http://127.0.0.1:9222", timeout_ms: int = 90_000):
        super().__init__(headless=False, timeout_ms=timeout_ms)
        self.cdp_url = cdp_url

    def _active_tab_url(self) -> str:
        script = (
            'tell application "Brave Browser" to get URL of active tab of front window'
        )
        try:
            result = subprocess.run(
                ["osascript", "-e", script], capture_output=True, text=True, check=True
            )
        except (FileNotFoundError, subprocess.CalledProcessError) as exc:
            raise FetchError("Braveのアクティブタブを確認できません。Braveを起動してください。") from exc
        return validate_skyscanner_url(result.stdout.strip())

    def fetch_active(self) -> FetchResult:
        active_url = self._active_tab_url()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.connect_over_cdp(self.cdp_url)
                pages = [page for context in browser.contexts for page in context.pages]
                page = next((candidate for candidate in pages if candidate.url == active_url), None)
                if page is None:
                    page = next((candidate for candidate in pages if candidate.url.startswith(active_url)), None)
                if page is None:
                    raise FetchError(
                        "BraveにアクティブなSkyscannerタブが見つかりません。"
                        "Braveのリモートデバッグ起動と対象タブを確認してください。"
                    )
                page.set_default_timeout(self.timeout_ms)
                page.locator(self.ticket_selector).first.wait_for(
                    state="attached", timeout=self.timeout_ms
                )
                self._load_visible_results(page)
                return FetchResult(html=page.content(), final_url=page.url, title=page.title())
        except FetchError:
            raise
        except PlaywrightTimeoutError as exc:
            raise FetchError("アクティブなBraveタブに検索結果が表示されていません。") from exc
        except Exception as exc:
            raise FetchError(
                "Braveへ接続できません。Braveを --remote-debugging-port=9222 で起動してください。"
            ) from exc


class BraveAppleScriptFetcher:
    """macOSのApple Eventsで、現在のBraveタブのDOMを直接取得する。"""

    def fetch_active(self) -> FetchResult:
        url_script = 'tell application "Brave Browser" to get URL of active tab of front window'
        html_script = (
            'tell application "Brave Browser" to execute active tab of front window '
            'javascript "document.documentElement.outerHTML"'
        )
        try:
            url_result = subprocess.run(
                ["osascript", "-e", url_script], capture_output=True, text=True, check=True
            )
            active_url = validate_skyscanner_url(url_result.stdout.strip())
            html_result = subprocess.run(
                ["osascript", "-e", html_script], capture_output=True, text=True, check=True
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
            raise FetchError(f"Braveのアクティブタブを取得できません: {details}") from exc
        html_source = html_result.stdout
        if not html_source or "<html" not in html_source.lower():
            raise FetchError("BraveのアクティブタブからHTMLを取得できませんでした。")
        return FetchResult(html=html_source, final_url=active_url, title="Brave active tab")

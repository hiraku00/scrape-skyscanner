#!/usr/bin/env python3
"""
Skyscannerのフライト検索結果をスクレイピングしてMarkdown表で出力するツール
"""

import argparse
import html
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag
from fetcher import BraveAppleScriptFetcher, FetchError


AIRLINE_ALIASES_PATH = Path(__file__).with_name("airline_aliases.json")


def load_airline_aliases(path: Path = AIRLINE_ALIASES_PATH) -> Dict[str, str]:
    """航空会社名の読み替え表を読み込む。"""
    if not path.exists():
        return {}

    try:
        with open(path, "r", encoding="utf-8") as f:
            aliases = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"航空会社名の読み替え表を読み込めません: {exc}", file=sys.stderr)
        return {}

    return {
        str(original): str(alias)
        for original, alias in aliases.items()
        if str(original).strip() and str(alias).strip()
    }


class SkyscannerScraper:
    """Skyscannerのフライト情報をスクレイピング"""

    def __init__(self, html_source: str, airline_aliases: Optional[Dict[str, str]] = None):
        """
        Args:
            html_source: HTMLソースコード
        """
        self.soup = BeautifulSoup(html_source, "html.parser")
        self.flights = []
        self.airline_aliases = airline_aliases if airline_aliases is not None else load_airline_aliases()

    def _clean_text(self, text: str) -> str:
        """テキストをクリーンアップ（改行、余分なスペースを削除）"""
        # 改行を削除し、スペースを正規化
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _normalize_airline(self, airline: str) -> str:
        """読み替え表に従って航空会社名を短くする。"""
        airline = self._clean_text(airline)
        return self.airline_aliases.get(airline, airline)

    def parse(self) -> List[Dict[str, str]]:
        """フライト情報を抽出"""
        self.flights = []

        # フライトチケットのコンテナを取得
        tickets = self.soup.find_all(class_=re.compile(r"FlightsTicket_container"))

        for ticket in tickets:
            flight_data = self._extract_flight_info(ticket)
            if flight_data:
                self.flights.append(flight_data)

        return self.flights

    def _extract_flight_info(self, ticket: Tag) -> Optional[Dict[str, str]]:
        """チケット要素からフライト情報を抽出"""
        try:
            # 価格を抽出
            price = self._extract_price(ticket)

            # 航空会社を抽出
            airlines = self._extract_airlines(ticket)

            # フライト区間を抽出
            legs = self._extract_legs(ticket)

            # URLを抽出
            booking_url = self._extract_booking_url(ticket)

            if not legs:
                return None

            return {
                "airlines": airlines,
                "legs": legs,
                "price": price,
                "booking_url": booking_url,
            }
        except Exception as e:
            print(f"Error extracting flight info: {e}", file=sys.stderr)
            return None

    def _extract_price(self, ticket: Tag) -> str:
        """価格を抽出"""
        try:
            # 価格を含む要素を探す
            price_elem = ticket.find(class_=re.compile(r"Price_ticketStubPrice|Price_mainPriceContainer"))
            if price_elem:
                # 親要素を探して価格を取得
                price_text = price_elem.get_text(strip=True)
                if price_text:
                    return self._clean_text(price_text)

            # より広範に検索
            price_span = ticket.find("span", class_=re.compile(r"bpk-text--heading-3"))
            if price_span:
                return self._clean_text(price_span.get_text(strip=True))

            return ""
        except Exception:
            return ""

    def _extract_booking_url(self, ticket: Tag) -> str:
        """選択ボタンのURLを抽出"""
        try:
            # BookingPanelLink_link クラスを持つリンクを探す
            booking_link = ticket.find("a", class_=re.compile(r"BookingPanelLink_link"))
            if booking_link:
                href = booking_link.get("href", "")
                return href if href else ""
            return ""
        except Exception:
            return ""

    def _extract_airlines(self, ticket: Tag) -> str:
        """航空会社を抽出"""
        try:
            # 航空会社ラベルを探す
            logo_label = ticket.find(class_=re.compile(r"LogoImage_label"))
            if logo_label:
                text = logo_label.get_text(strip=True)
                # 改行やスペースをクリーンアップ
                return self._normalize_airline(text)

            # パートナーシップ情報を探す
            partnership = ticket.find(class_=re.compile(r"TicketBody_partnershipRow"))
            if partnership:
                text = partnership.get_text(strip=True)
                return self._normalize_airline(text)

            return ""
        except Exception:
            return ""

    def _extract_airline_from_container(self, container: Tag) -> str:
        """指定コンテナ内から航空会社名を抽出する。"""
        logo_label = container.find(class_=re.compile(r"LogoImage_label"))
        if logo_label:
            text = logo_label.get_text(strip=True)
            if text:
                return self._normalize_airline(text)

        image = container.find(
            ["img", "svg"],
            attrs={
                "alt": True,
            },
        )
        if image:
            alt = image.get("alt", "")
            if alt:
                return self._normalize_airline(alt)

        labelled = container.find(attrs={"aria-label": True})
        if labelled:
            label = labelled.get("aria-label", "")
            if label and not re.search(r"\d|出発|到着|時刻|経由|直行", label):
                return self._normalize_airline(label)

        return ""

    def _extract_legs(self, ticket: Tag) -> List[Dict[str, str]]:
        """フライト区間情報を抽出"""
        legs = []
        try:
            fallback_airlines = self._extract_airlines(ticket)
            leg_details = ticket.find_all(class_=re.compile(r"LegDetails_container"))

            for leg in leg_details:
                leg_info = {
                    "airline": self._extract_airline_from_container(leg) or fallback_airlines,
                    "departure_time": self._get_leg_time(leg, "depart"),
                    "departure_airport": self._get_leg_airport(leg, "depart"),
                    "arrival_time": self._get_leg_time(leg, "arrival"),
                    "arrival_airport": self._get_leg_airport(leg, "arrival"),
                    "duration": self._get_leg_duration(leg),
                    "stops": self._get_leg_stops(leg),
                }
                legs.append(leg_info)
        except Exception as e:
            print(f"Error extracting legs: {e}", file=sys.stderr)

        return legs

    def _get_leg_time(self, leg: Tag, type_: str) -> str:
        """フライト区間の時刻を抽出"""
        try:
            if type_ == "depart":
                # 出発時刻
                route_partial = leg.find(class_=re.compile(r"RoutePartial_routePartialDepart"))
            else:
                # 到着時刻
                route_partial = leg.find(class_=re.compile(r"RoutePartial_routePartialArrive"))

            if route_partial:
                # bpk-text--subheading を探す（sample.html 用）
                time_elem = route_partial.find(class_=re.compile(r"bpk-text--subheading"))
                if time_elem:
                    return self._clean_text(time_elem.get_text(strip=True))

                # bpk-text--label-1 を探す（sample-extendbutton.html 用）
                time_elem = route_partial.find(class_=re.compile(r"bpk-text--label-1"))
                if time_elem:
                    return self._clean_text(time_elem.get_text(strip=True))

            return ""
        except Exception:
            return ""

    def _get_leg_airport(self, leg: Tag, type_: str) -> str:
        """フライト区間の空港コードを抽出"""
        try:
            if type_ == "depart":
                route_partial = leg.find(class_=re.compile(r"RoutePartial_routePartialDepart"))
            else:
                route_partial = leg.find(class_=re.compile(r"RoutePartial_routePartialArrive"))

            if route_partial:
                airport_elems = route_partial.find_all(class_=re.compile(r"BpkText_bpk-text--body-default"))
                for elem in airport_elems:
                    text = elem.get_text(strip=True)
                    if len(text) == 3 and text.isupper():
                        return text

            return ""
        except Exception:
            return ""

    def _get_leg_duration(self, leg: Tag) -> str:
        """フライト区間の所要時間を抽出"""
        try:
            stops_container = leg.find(class_=re.compile(r"Stops_stopsContainer"))
            if stops_container:
                duration_elem = stops_container.find(
                    class_=re.compile(r"BpkText_bpk-text--caption")
                )
                if duration_elem:
                    return self._clean_text(duration_elem.get_text(strip=True))

            return ""
        except Exception:
            return ""

    def _get_leg_stops(self, leg: Tag) -> str:
        """フライト区間の経由情報を抽出"""
        try:
            # "直行便" or "○回経由" の情報を探す
            stops_container = leg.find(class_=re.compile(r"Stops_stopsContainer"))
            if stops_container:
                # テキストから経由情報を抽出
                text = self._clean_text(stops_container.get_text(strip=True))
                if "直行" in text:
                    return "直行便"
                elif "経由" in text:
                    return text

            return ""
        except Exception:
            return ""

    def _escape_markdown_cell(self, text: str) -> str:
        """Markdownテーブルのセル内で安全に扱うためにエスケープ"""
        if not text:
            return ""
        text = text.replace("|", "\\|")
        text = text.replace("\n", " ")
        text = text.replace("\r", " ")
        return text

    def _booking_markdown_link(self, flight: Dict[str, str]) -> str:
        """予約リンクをMarkdownリンク形式で返す。"""
        booking_url = flight.get("booking_url")
        if not booking_url:
            return ""
        full_url = convert_to_full_url(booking_url)
        safe_url = full_url.replace("|", "%7C")
        return f"[link]({safe_url})"

    def to_markdown_table(self, output_format: str = "stacked") -> str:
        """Markdown形式の表に変換"""
        if output_format == "compact":
            return self.to_compact_markdown_table()
        if output_format == "detailed":
            return self.to_detailed_markdown_table()
        return self.to_stacked_markdown_table()

    def to_stacked_markdown_table(self) -> str:
        """旅程ごとに各区間を縦に並べたMarkdown形式の表に変換"""
        if not self.flights:
            return "No flights found."

        headers = ["No", "価格", "航空会社", "出発地", "出発時刻", "到着地", "到着時刻", "詳細"]
        separator = "|" + "|".join(["---"] * len(headers)) + "|"
        header_row = "|" + "|".join(headers) + "|"

        rows = []
        for flight_index, flight in enumerate(self.flights, start=1):
            legs = flight.get("legs", [])
            for leg_index, leg in enumerate(legs):
                row = [
                    str(flight_index) if leg_index == 0 else "",
                    self._escape_markdown_cell(flight["price"]) if leg_index == 0 else "",
                    self._escape_markdown_cell(leg.get("airline", "")),
                    self._escape_markdown_cell(leg.get("departure_airport", "")),
                    self._escape_markdown_cell(leg.get("departure_time", "")),
                    self._escape_markdown_cell(leg.get("arrival_airport", "")),
                    self._escape_markdown_cell(leg.get("arrival_time", "")),
                    self._booking_markdown_link(flight) if leg_index == 0 else "",
                ]
                rows.append("|" + "|".join(row) + "|")

        table = f"{header_row}\n{separator}\n" + "\n".join(rows)
        return table

    def to_compact_markdown_table(self) -> str:
        """価格と各区間の空港・時刻を横長のMarkdown形式の表に変換"""
        if not self.flights:
            return "No flights found."

        max_legs = max(len(flight.get("legs", [])) for flight in self.flights)
        headers = ["価格"]
        for idx in range(1, max_legs + 1):
            headers.extend([
                f"区{idx}航空会社",
                f"区{idx}出発地",
                f"区{idx}出発時刻",
                f"区{idx}到着地",
                f"区{idx}到着時刻",
            ])
        headers.append("詳細")

        separator = "|" + "|".join(["---"] * len(headers)) + "|"
        header_row = "|" + "|".join(headers) + "|"

        rows = []
        for flight in self.flights:
            row = [self._escape_markdown_cell(flight["price"])]
            for leg in flight.get("legs", []):
                row.extend([
                    self._escape_markdown_cell(leg.get("airline", "")),
                    self._escape_markdown_cell(leg.get("departure_airport", "")),
                    self._escape_markdown_cell(leg.get("departure_time", "")),
                    self._escape_markdown_cell(leg.get("arrival_airport", "")),
                    self._escape_markdown_cell(leg.get("arrival_time", "")),
                ])

            missing_legs = max_legs - len(flight.get("legs", []))
            for _ in range(missing_legs):
                row.extend(["", "", "", "", ""])

            row.append(self._booking_markdown_link(flight))
            rows.append("|" + "|".join(row) + "|")

        table = f"{header_row}\n{separator}\n" + "\n".join(rows)
        return table

    def to_detailed_markdown_table(self) -> str:
        """従来の詳細なMarkdown形式の表に変換"""
        if not self.flights:
            return "No flights found."

        max_legs = max(len(flight.get("legs", [])) for flight in self.flights)
        headers = []
        for idx in range(1, max_legs + 1):
            headers.extend([
                f"区間{idx}航空会社",
                f"区間{idx}出発時刻",
                f"区間{idx}出発地",
                f"区間{idx}到着地",
                f"区間{idx}到着時刻",
                f"区間{idx}所要時間",
                f"区間{idx}経由",
            ])
        headers.extend(["価格", "詳細"])

        separator = "|" + "|".join(["---"] * len(headers)) + "|"
        header_row = "|" + "|".join(headers) + "|"

        rows = []
        for flight in self.flights:
            row = []
            for leg in flight.get("legs", []):
                row.extend([
                    self._escape_markdown_cell(leg.get("airline", "")),
                    self._escape_markdown_cell(leg.get("departure_time", "")),
                    self._escape_markdown_cell(leg.get("departure_airport", "")),
                    self._escape_markdown_cell(leg.get("arrival_airport", "")),
                    self._escape_markdown_cell(leg.get("arrival_time", "")),
                    self._escape_markdown_cell(leg.get("duration", "")),
                    self._escape_markdown_cell(leg.get("stops", "")),
                ])

            # 足りない区間は空欄で埋める
            missing_legs = max_legs - len(flight.get("legs", []))
            for _ in range(missing_legs):
                row.extend(["", "", "", "", "", "", ""])

            row.extend([
                self._escape_markdown_cell(flight["price"]),
                self._booking_markdown_link(flight),
            ])
            rows.append("|" + "|".join(row) + "|")

        table = f"{header_row}\n{separator}\n" + "\n".join(rows)
        return table


def copy_to_clipboard(text: str) -> bool:
    """テキストをクリップボードにコピー"""
    try:
        # macOS
        process = subprocess.Popen(["pbcopy"], stdin=subprocess.PIPE)
        process.communicate(text.encode("utf-8"))
        return process.returncode == 0
    except (FileNotFoundError, OSError):
        try:
            # Linux (xclip)
            process = subprocess.Popen(["xclip", "-selection", "clipboard"], stdin=subprocess.PIPE)
            process.communicate(text.encode("utf-8"))
            return process.returncode == 0
        except (FileNotFoundError, OSError):
            try:
                # Windows (clip)
                process = subprocess.Popen(["clip"], stdin=subprocess.PIPE)
                process.communicate(text.encode("utf-8"))
                return process.returncode == 0
            except (FileNotFoundError, OSError):
                return False


def generate_output_filename() -> str:
    """タイムスタンプベースのファイル名を生成"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    return str(output_dir / f"skyscanner_{timestamp}.md")


def convert_to_full_url(relative_url: str) -> str:
    """相対パスを完全なURLに変換"""
    if not relative_url:
        return ""

    # すでに完全なURLの場合はそのまま返す
    if relative_url.startswith("http://") or relative_url.startswith("https://"):
        return relative_url

    # 相対パスの場合はベースURLを追加
    base_url = "https://www.skyscanner.jp"
    return f"{base_url}{relative_url}"


def _format_skyscanner_code(code: str) -> str:
    """Skyscannerの場所コードを表示用の3文字コードに寄せる。"""
    normalized = code.strip().upper()
    if len(normalized) == 4 and normalized[-1] in {"A", "T"}:
        return normalized[:3]
    return normalized


def _format_trip_date(raw_date: str) -> str:
    """URL内の日付を 8/9(日) 形式に変換する。"""
    if re.fullmatch(r"\d{6}", raw_date):
        date = datetime.strptime(raw_date, "%y%m%d")
    else:
        date = datetime.strptime(raw_date, "%Y-%m-%d")
    weekdays = ["月", "火", "水", "木", "金", "土", "日"]
    return f"{date.month}/{date.day}({weekdays[date.weekday()]})"


def _format_trip_line(raw_date: str, origin: str, destination: str) -> str:
    return (
        f"{_format_trip_date(raw_date)} : "
        f"{_format_skyscanner_code(origin)} -> {_format_skyscanner_code(destination)}"
    )


def _extract_trip_lines_from_url(source_url: str) -> List[str]:
    """Skyscanner URLから旅程行を抽出する。"""
    parsed = urlparse(source_url)
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2 or parts[0] != "transport":
        return []

    try:
        if parts[1] == "flights" and len(parts) >= 5:
            origin, destination, outbound_date = parts[2], parts[3], parts[4]
            lines = [_format_trip_line(outbound_date, origin, destination)]
            if len(parts) >= 6:
                lines.append(_format_trip_line(parts[5], destination, origin))
            return lines

        if parts[1] == "d":
            trip_parts = parts[2:]
            lines = []
            for index in range(0, len(trip_parts) - 2, 3):
                origin, trip_date, destination = trip_parts[index:index + 3]
                lines.append(_format_trip_line(trip_date, origin, destination))
            return lines
    except ValueError:
        return []

    return []


def build_source_markdown_header(source_url: Optional[str]) -> str:
    """抽出元URLとURL由来の旅程をMarkdownヘッダーにする。"""
    if not source_url:
        return ""

    trip_lines = _extract_trip_lines_from_url(source_url)
    safe_url = source_url.replace("|", "%7C")
    lines = []
    if trip_lines:
        lines.append(f"# {trip_lines[0]}")
        lines.extend(trip_lines[1:])
    lines.append(f"[URL]({safe_url})")
    return "\n".join(lines)


def load_html_from_file(filepath: str) -> str:
    """HTMLをファイルから読み込む"""
    path = Path(filepath)
    if not path.exists():
        print(f"File not found: {filepath}", file=sys.stderr)
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def load_html_from_clipboard() -> str:
    """クリップボードからHTMLを読み込む"""
    try:
        result = subprocess.run(
            ["pbpaste"],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout
    except FileNotFoundError:
        print("pbpaste command not found (macOS only)", file=sys.stderr)
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"Error reading from clipboard: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Skyscannerのフライト検索結果をスクレイピングしてMarkdown表で出力"
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="HTMLソースファイル（指定しない場合はBraveのアクティブタブから読み込み）",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="出力ファイル（指定しない場合は自動生成）",
    )
    parser.add_argument(
        "--format",
        choices=["stacked", "compact", "detailed"],
        default="stacked",
        help="出力形式（stacked: 旅程ごとに区間を縦並び、compact: 区間を横並び、detailed: 従来の詳細形式）",
    )
    parser.add_argument(
        "--detailed",
        action="store_true",
        help="従来の詳細形式で出力（--format detailed と同じ）",
    )
    parser.add_argument(
        "--brave-active",
        action="store_true",
        help="現在アクティブなBraveタブのHTMLを取得（デフォルト動作）",
    )
    parser.add_argument(
        "--clipboard",
        action="store_true",
        help="従来どおりクリップボードからHTMLを読み込む",
    )

    args = parser.parse_args()

    # HTMLソースを読み込む
    fetch_modes = [bool(args.brave_active), bool(args.clipboard), bool(args.source)]
    if sum(fetch_modes) > 1:
        parser.error("--brave-active, --clipboard, source は同時に指定できません")

    source_url = None
    if args.source:
        print(f"Loading HTML from file: {args.source}", file=sys.stderr)
        html_source = load_html_from_file(args.source)
    elif args.clipboard:
        print("Loading HTML from clipboard...", file=sys.stderr)
        html_source = load_html_from_clipboard()
    else:
        print("現在アクティブなBraveタブからHTMLを取得しています...", file=sys.stderr)
        try:
            result = BraveAppleScriptFetcher().fetch_active()
            html_source = result.html
            source_url = result.final_url
            print(f"取得URL: {result.final_url}", file=sys.stderr)
        except FetchError as exc:
            print(str(exc), file=sys.stderr)
            sys.exit(1)

    # スクレイピング実行
    scraper = SkyscannerScraper(html_source)
    flights = scraper.parse()

    print(f"Found {len(flights)} flights", file=sys.stderr)

    if len(flights) == 0:
        print("フライト情報が見つかりません", file=sys.stderr)
        sys.exit(1)

    # Markdown表を生成
    output_format = "detailed" if args.detailed else args.format
    markdown = scraper.to_markdown_table(output_format)
    source_header = build_source_markdown_header(source_url)
    if source_header:
        markdown = f"{source_header}\n\n{markdown}"

    # 出力ファイル名を決定
    output_file = args.output or generate_output_filename()

    # ファイルに出力
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(markdown)

    print(f"Output written to {output_file}", file=sys.stderr)

    # クリップボードにコピー
    if copy_to_clipboard(markdown):
        print("✓ Markdown表をクリップボードにコピーしました", file=sys.stderr)
    else:
        print("⚠ クリップボードへのコピーに失敗しました", file=sys.stderr)

    # 標準出力にも出力
    print(markdown)


if __name__ == "__main__":
    main()

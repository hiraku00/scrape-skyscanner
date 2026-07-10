#!/usr/bin/env python3
"""URLを貼り付けて使うSkyscanner検索結果ビューア。"""

from __future__ import annotations

import argparse
import csv
import io
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fetcher import BrowserFetcher, BraveActiveTabFetcher, FetchError
from scraper import SkyscannerScraper, convert_to_full_url


HOST = "127.0.0.1"
PORT = 8765


def flights_to_csv(flights: list[dict]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["No", "価格", "航空会社", "区間", "出発地", "出発時刻", "到着地", "到着時刻", "所要時間", "経由"]
    )
    for number, flight in enumerate(flights, start=1):
        for leg_number, leg in enumerate(flight.get("legs", []), start=1):
            writer.writerow(
                [
                    number,
                    flight.get("price", ""),
                    flight.get("airlines", ""),
                    leg_number,
                    leg.get("departure_airport", ""),
                    leg.get("departure_time", ""),
                    leg.get("arrival_airport", ""),
                    leg.get("arrival_time", ""),
                    leg.get("duration", ""),
                    leg.get("stops", ""),
                ]
            )
    return output.getvalue()


def serialize_flights(flights: list[dict]) -> list[dict]:
    serialized = []
    for flight in flights:
        item = dict(flight)
        item["booking_url"] = convert_to_full_url(item.get("booking_url", ""))
        serialized.append(item)
    return serialized


class AppHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            self._send(200, INDEX_HTML, "text/html; charset=utf-8")
        elif self.path == "/health":
            self._send_json(200, {"status": "ok"})
        else:
            self._send_json(404, {"error": "ページが見つかりません。"})

    def do_POST(self) -> None:
        if self.path != "/api/fetch":
            self._send_json(404, {"error": "ページが見つかりません。"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 16_384:
                raise ValueError("リクエストが大きすぎます。")
            payload = json.loads(self.rfile.read(length))
            url = str(payload.get("url", ""))
            active_tab = bool(payload.get("active_tab", True))
            headless = bool(payload.get("headless", False))

            result = BraveActiveTabFetcher().fetch_active() if active_tab else BrowserFetcher(headless=headless).fetch(url)
            scraper = SkyscannerScraper(result.html)
            flights = scraper.parse()
            if not flights:
                raise FetchError(
                    "ページは取得できましたが、フライト情報を抽出できませんでした。"
                    "検索結果が表示されているURLか確認してください。"
                )

            self._send_json(
                200,
                {
                    "count": len(flights),
                    "title": result.title,
                    "final_url": result.final_url,
                    "flights": serialize_flights(flights),
                    "markdown": scraper.to_markdown_table("stacked"),
                    "csv": flights_to_csv(flights),
                },
            )
        except (ValueError, json.JSONDecodeError, FetchError) as exc:
            self._send_json(400, {"error": str(exc)})
        except Exception as exc:
            self._send_json(500, {"error": f"予期しないエラーが発生しました: {exc}"})

    def log_message(self, format: str, *args) -> None:
        print(f"[{self.log_date_time_string()}] {format % args}")

    def _send_json(self, status: int, payload: dict) -> None:
        self._send(
            status,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def _send(self, status: int, body: str | bytes, content_type: str) -> None:
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


INDEX_HTML = r'''<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Flight Lens</title>
  <style>
    :root { --ink:#152536; --muted:#647485; --blue:#0770e3; --sky:#eef7ff; --line:#dce5ec; --red:#b42318; }
    * { box-sizing:border-box; }
    body { margin:0; background:#f4f7f9; color:var(--ink); font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }
    header { background:linear-gradient(135deg,#05203c,#0062cc); color:white; padding:44px 24px 72px; }
    header>div, main { max-width:1100px; margin:auto; }
    h1 { margin:0 0 8px; font-size:32px; letter-spacing:-.03em; }
    header p { margin:0; color:#dceeff; }
    .search { margin:-38px auto 24px; padding:18px; display:grid; grid-template-columns:1fr auto; gap:12px; background:white; border-radius:16px; box-shadow:0 12px 36px #05203c26; }
    input[type=url] { width:100%; padding:14px 16px; border:1px solid #b8c7d3; border-radius:10px; font-size:16px; }
    button { border:0; border-radius:10px; padding:0 24px; background:var(--blue); color:white; font-weight:700; cursor:pointer; }
    button:disabled { opacity:.55; cursor:wait; }
    .options { grid-column:1/-1; color:var(--muted); font-size:14px; }
    .status { min-height:24px; margin:12px 4px 20px; color:var(--muted); }
    .status.error { padding:13px 16px; background:#fff1f0; color:var(--red); border-radius:10px; }
    .toolbar { display:flex; flex-wrap:wrap; align-items:center; gap:10px; margin-bottom:18px; }
    .summary { margin-right:auto; font-size:18px; font-weight:700; }
    select,.secondary { padding:9px 12px; border:1px solid var(--line); border-radius:9px; background:white; color:var(--ink); }
    .secondary { font-weight:600; cursor:pointer; }
    .cards { display:grid; gap:14px; padding-bottom:50px; }
    .card { background:white; border:1px solid var(--line); border-radius:14px; padding:18px 20px; box-shadow:0 2px 8px #05203c0d; }
    .card-head { display:flex; justify-content:space-between; gap:14px; padding-bottom:14px; border-bottom:1px solid var(--line); }
    .airline { font-weight:700; }
    .price { color:#05203c; font-size:22px; font-weight:800; white-space:nowrap; }
    .leg { display:grid; grid-template-columns:90px 1fr 90px; align-items:center; gap:16px; padding:15px 0 4px; }
    .time { font-size:20px; font-weight:750; }
    .airport { color:var(--muted); }
    .route { text-align:center; color:var(--muted); font-size:13px; }
    .route-line { height:2px; background:#c8d5df; position:relative; margin:7px 0; }
    .route-line:after { content:""; position:absolute; right:0; top:-3px; border-left:7px solid #c8d5df; border-top:4px solid transparent; border-bottom:4px solid transparent; }
    .book { display:inline-block; margin-top:14px; color:var(--blue); font-weight:700; text-decoration:none; }
    .hidden { display:none!important; }
    .spinner { display:inline-block; width:16px; height:16px; margin-right:8px; border:2px solid #aac7df; border-top-color:var(--blue); border-radius:50%; animation:spin .8s linear infinite; vertical-align:-3px; }
    @keyframes spin { to { transform:rotate(360deg); } }
    @media(max-width:650px) { header { padding-top:30px; } .search { grid-template-columns:1fr; margin-left:14px; margin-right:14px; } button { min-height:48px; } .leg { grid-template-columns:70px 1fr 70px; gap:8px; } }
  </style>
</head>
<body>
<header><div><h1>Flight Lens</h1><p>Skyscannerの検索結果を、比較しやすい旅程に整理します。</p></div></header>
<main>
  <form id="searchForm" class="search">
    <input id="url" type="url" placeholder="予備: Skyscannerの検索結果URLを貼り付け">
    <button id="submit" type="submit">現在のBraveから取得</button>
    <label class="options"><input id="activeTab" type="checkbox" checked> 現在アクティブなBraveタブを使う（推奨）</label>
    <label class="options"><input id="headless" type="checkbox"> URL方式でブラウザを画面に表示しない</label>
  </form>
  <div id="status" class="status">URLを貼り付けて取得してください。</div>
  <section id="results" class="hidden">
    <div class="toolbar">
      <div id="summary" class="summary"></div>
      <select id="sort"><option value="original">表示順</option><option value="price">価格が安い順</option><option value="time">出発が早い順</option></select>
      <button type="button" class="secondary" id="copy">Markdownをコピー</button>
      <button type="button" class="secondary" id="csv">CSVを保存</button>
    </div>
    <div id="cards" class="cards"></div>
  </section>
</main>
<script>
let data=null;
const esc=s=>String(s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const priceNumber=s=>Number(String(s||'').replace(/[^0-9]/g,''))||Number.MAX_SAFE_INTEGER;
function render(){
  const mode=document.querySelector('#sort').value;
  const items=data.flights.map((f,i)=>({...f,_index:i}));
  if(mode==='price')items.sort((a,b)=>priceNumber(a.price)-priceNumber(b.price));
  if(mode==='time')items.sort((a,b)=>String(a.legs?.[0]?.departure_time||'').localeCompare(String(b.legs?.[0]?.departure_time||'')));
  document.querySelector('#cards').innerHTML=items.map((f,i)=>`<article class="card">
    <div class="card-head"><div><div class="airline">${esc(f.airlines)||'航空会社不明'}</div><small>#${i+1}</small></div><div class="price">${esc(f.price)||'価格不明'}</div></div>
    ${(f.legs||[]).map((l,n)=>`<div class="leg"><div><div class="time">${esc(l.departure_time)}</div><div class="airport">${esc(l.departure_airport)}</div></div><div class="route"><span>${esc(l.duration)}</span><div class="route-line"></div><span>${esc(l.stops)||'経由情報なし'}${f.legs.length>1?'・区間'+(n+1):''}</span></div><div><div class="time">${esc(l.arrival_time)}</div><div class="airport">${esc(l.arrival_airport)}</div></div></div>`).join('')}
    ${f.booking_url?`<a class="book" href="${esc(f.booking_url)}" target="_blank" rel="noopener noreferrer">予約詳細を開く →</a>`:''}
  </article>`).join('');
}
document.querySelector('#searchForm').addEventListener('submit',async e=>{
  e.preventDefault(); const submit=document.querySelector('#submit'),status=document.querySelector('#status');
  submit.disabled=true; document.querySelector('#results').classList.add('hidden'); status.className='status'; status.innerHTML='<span class="spinner"></span>ブラウザを起動して検索結果を読み込んでいます…';
  try{
    const activeTab=document.querySelector('#activeTab').checked;
    if(!activeTab && !document.querySelector('#url').value) throw new Error('URLを入力するか、アクティブタブを選択してください。');
    const response=await fetch('/api/fetch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:document.querySelector('#url').value,active_tab:activeTab,headless:document.querySelector('#headless').checked})});
    const payload=await response.json(); if(!response.ok)throw new Error(payload.error||'取得に失敗しました。'); data=payload;
    status.textContent=`取得完了: ${payload.title||payload.final_url}`; document.querySelector('#summary').textContent=`${payload.count}件の旅程`;
    document.querySelector('#results').classList.remove('hidden'); render();
  }catch(err){status.className='status error';status.textContent=err.message;}finally{submit.disabled=false;}
});
document.querySelector('#sort').addEventListener('change',render);
document.querySelector('#copy').addEventListener('click',async()=>{await navigator.clipboard.writeText(data.markdown);document.querySelector('#copy').textContent='コピーしました';setTimeout(()=>document.querySelector('#copy').textContent='Markdownをコピー',1500);});
document.querySelector('#csv').addEventListener('click',()=>{const blob=new Blob(['\ufeff'+data.csv],{type:'text/csv;charset=utf-8'}),a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='skyscanner-flights.csv';a.click();URL.revokeObjectURL(a.href);});
</script>
</body></html>'''


def main() -> None:
    parser = argparse.ArgumentParser(description="Skyscanner検索結果ビューアを起動")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-open", action="store_true", help="起動時にブラウザを開かない")
    args = parser.parse_args()
    server = ThreadingHTTPServer((HOST, args.port), AppHandler)
    url = f"http://{HOST}:{args.port}"
    print(f"Flight Lensを起動しました: {url}")
    print("終了するには Ctrl+C を押してください。")
    if not args.no_open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n終了しました。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

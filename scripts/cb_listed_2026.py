"""2026 年上市(發行)的 CB:上市第 1 天與第 6 天收盤價。資料來源 data/cb_quotes.json、cb_list.csv、cb_hist.json(元大日K快取)。"""
import csv, json, sys
from pathlib import Path
D = Path(__file__).resolve().parent.parent / "data"
YEAR = "2026"
info = {}
for r in csv.DictReader(open(D / "cb_list.csv", encoding="utf-8-sig")):
    info[r["CB代碼"]] = {"name": r["CB名稱"], "stk": r["標的代碼"], "issue": r["發行日"]}
for r in json.load(open(D / "cb_quotes.json", encoding="utf-8"))["rows"]:
    info[r["code"]] = {"name": r["name"], "stk": r["stk"], "stkName": r.get("stkName", ""), "issue": r["issueDate"]}
HIST = D / "cb_hist.json"
hist_all = json.load(open(HIST, encoding="utf-8"))
hist = hist_all["bars"]
if "--refresh" in sys.argv:  # 重新向元大抓這些 CB 的日K,寫回 cb_hist.json
    from datetime import date, timedelta
    from yuanta_client import YuantaClient
    codes = [c for c, v in info.items() if v["issue"].startswith(YEAR)]
    start = (date.today() - timedelta(days=364)).strftime("%Y/%m/%d")
    end = date.today().strftime("%Y/%m/%d")
    try:
        with YuantaClient(verbose=False) as yc:
            for i, c in enumerate(codes, 1):
                try:
                    got = yc.daily_kline(c, "otc", start, end)
                    if got:  # 抓到空的就保留舊資料
                        hist[c] = got
                except Exception as e:
                    print(f"  {c} 日K 失敗:{e}")
                if i % 30 == 0 or i == len(codes):
                    print(f"  日K 進度 {i * 100 // len(codes)}%({i}/{len(codes)})", flush=True)
    except Exception as e:  # 登入失敗等:改用現有快取產表
        print(f"元大更新失敗,改用現有快取:{e}")
    HIST.write_text(json.dumps(hist_all, ensure_ascii=False), encoding="utf-8")
from datetime import date as _d, datetime as _dt, timedelta as _td
# 14:00 以後(已收盤)納入今天的 K 棒;盤中則排除今天未完成的 K 棒
today_iso = (_d.today() + _td(days=1 if _dt.now().hour >= 14 else 0)).isoformat()
LAST = max((b["date"] for v in hist.values() for b in v if b["date"] < today_iso), default="")  # 最近一個已收盤交易日
# 已不在流通名單、元大查不到日K 的 CB:用先前快取的第 1、6 天收盤補上
FALLBACK = {"54642": {"stkName": "霖宏", "c1": {"date": "2026-05-25", "close": 174.0},
                      "c6": {"date": "2026-06-01", "close": 206.0},
                      "note": "發行公司行使贖回權,11/30 起終止櫃買(10/15 公告);原因:霖宏股價連續30個營業日超過轉換價33.4元一定比例(發行辦法第18條);贖回權行使期間 10/30~11/29,最後轉換期限更正為 12/01;未轉換者以 11/29 為收回基準日,每張按面額10萬元(100%)現金收回;實際發行2.9億元,10/27 餘額5,900萬元,11/20 剩408張(14.07%);第1、6天收盤為先前快取資料"}}
md = lambda d: f"{int(d[5:7])}/{int(d[8:10])}"
out = []
for code, v in info.items():
    if not v["issue"].startswith(YEAR):
        continue
    iso = v["issue"].replace("/", "-")
    bars = [b for b in hist.get(code, []) if iso <= b["date"] < today_iso and b.get("close")]
    c1 = bars[0] if bars else None
    c6 = bars[5] if len(bars) >= 6 else None
    cl = bars[-1] if bars else None  # 截至 LAST 最後一筆有成交的收盤
    notes = []
    fb = FALLBACK.get(code) if not bars else None
    if fb:
        c1, c6 = fb["c1"], fb["c6"]
        v = {**v, "stkName": v.get("stkName") or fb["stkName"]}
        notes.append(fb["note"])
    elif not bars:
        notes.append("查無日K資料")
    else:
        if c1["date"] != iso:
            notes.append(f"發行日 {md(iso)} 無成交,第1天取首筆成交日")
        if not c6:
            notes.append(f"上市未滿6個交易日(目前 {len(bars)} 天)")
        if cl["date"] != LAST:
            notes.append(f"{md(LAST)} 無成交,最新收盤為 {md(cl['date'])} 收盤")
    out.append((v["issue"], [v["stk"], v.get("stkName", ""), code, v["name"],
                c1["date"] if c1 else "", c1["close"] if c1 else "",
                c6["close"] if c6 else "",
                round((c6["close"] / c1["close"] - 1) * 100, 2) if c1 and c6 else "",
                cl["close"] if cl else "",
                round((cl["close"] / c1["close"] - 1) * 100, 2) if c1 and cl else "",
                ";".join(notes)]))
out.sort(key=lambda t: (t[0], t[1][2]))
rows = [t[1] for t in out]
f = D / f"cb_listed_{YEAR}.csv"
with open(f, "w", newline="", encoding="utf-8-sig") as fp:
    w = csv.writer(fp)
    w.writerow(["股票代碼", "股票名稱", "CB代碼", "CB名稱", "第1天日期", "第1天收盤", "第6天收盤", "第1→6天漲跌%",
                f"最新收盤(截至{md(LAST)})", "第1天→最新漲跌%", "備註"])
    w.writerows(rows)
print(len(rows), "檔;有備註:", sum(1 for r in rows if r[-1]), ";最新日期", LAST)

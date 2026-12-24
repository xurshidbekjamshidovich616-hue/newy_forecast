"""Туманлар бўйича 31.12 ва 01.01 прогнози (3 модель медианаси, енгил сўров) → districts_fc.json"""
import datetime, json, statistics as st, time
import requests
from newyear import DAYS

URL = "https://api.open-meteo.com/v1/forecast"
MODELS = ["ecmwf_ifs025", "gfs_seamless", "icon_seamless"]
VARS = ["temperature_2m_max", "temperature_2m_min", "precipitation_sum", "snowfall_sum", "cloud_cover_mean"]
BATCH = 50

def get(params):
    for n in range(5):
        try:
            r = requests.get(URL, params=params, timeout=(10, 60))
            if r.ok:
                j = r.json()
                return j if isinstance(j, list) else [j]
            print(r.status_code, r.text[:150], flush=True)
            if r.status_code == 429 and ("aily" in r.text or "ourly" in r.text):
                raise SystemExit("Лимит тугаган, кейинроқ ишга туширинг")
            time.sleep(65 if r.status_code == 429 else 10)
        except requests.RequestException as e:
            print(e, flush=True)
            time.sleep(10)
    raise SystemExit("Маълумот олинмади")

def values(daily, var, i):
    """Шу кун учун моделлар қийматлари (бўшлари ташлаб кетилади)."""
    return [daily[k][i] for m in MODELS if (k := f"{var}_{m}") in daily and daily[k][i] is not None]

def main():
    with open("districts.json", encoding="utf-8-sig") as f:
        ds = [x["properties"] for x in json.load(f)["features"]]
    days = [str(d) for d in DAYS]
    out = []
    for i in range(0, len(ds), BATCH):
        p = ds[i:i + BATCH]
        base = {"latitude": ",".join(str(x["lat"]) for x in p),
                "longitude": ",".join(str(x["lon"]) for x in p),
                "timezone": "Asia/Tashkent", "forecast_days": 16}
        main_res = get({**base, "daily": ",".join(VARS), "models": ",".join(MODELS)})
        prob_res = get({**base, "daily": "precipitation_probability_max"})
        for props, a, b in zip(p, main_res, prob_res):
            row = {k: props[k] for k in ("name", "region", "lat", "lon")}
            row["days"] = {}
            for day in days:
                if day not in a["daily"]["time"]:
                    continue
                n = a["daily"]["time"].index(day)
                tx, tn, mm, cm, cl = (values(a["daily"], v, n) for v in VARS)
                if not (tx and tn and mm):
                    continue
                prob = b["daily"]["precipitation_probability_max"][b["daily"]["time"].index(day)]
                if prob is None:
                    prob = 100 * sum(v >= 1 for v in mm) / len(mm)
                row["days"][day] = {
                    "tx": round(st.median(tx)), "tn": round(st.median(tn)),
                    "pp": round(prob), "mm": round(st.median(mm), 1),
                    # қор эҳтимоли: қор кўрсатган моделлар улуши (тахминий)
                    "sp": round(100 * sum(v >= 0.1 for v in cm) / len(cm)) if cm else 0,
                    "cm": round(st.median(cm), 1) if cm else 0,
                    "cl": round(st.median(cl)) if cl else 0}
            out.append(row)
        print(min(i + BATCH, len(ds)), "/", len(ds), flush=True)
        time.sleep(5)
    if not any(r["days"] for r in out):
        raise SystemExit("Бўш натижа")
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5))).date()
    with open("districts_fc.json", "w", encoding="utf-8") as f:
        json.dump({"date": str(today), "d": out}, f, ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    main()

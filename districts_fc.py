"""Туманлар бўйича 31.12 ва 01.01 ансамбль прогнози → districts_fc.json"""
import datetime, json, statistics as st, time
import requests
from newyear import URL, MODELS, DAYS, members

VARS = "temperature_2m,precipitation,snowfall,cloud_cover"
BATCH = 20

def get(params):
    errors = waits = 0
    while errors < 4 and waits < 3:
        try:
            r = requests.get(URL, params=params, timeout=(10, 90))
            if r.ok:
                j = r.json()
                return j if isinstance(j, list) else [j]
            print(r.status_code, r.text[:150], flush=True)
            if r.status_code == 429 and "aily" in r.text:
                raise SystemExit("Кунлик лимит тугаган")
            if r.status_code == 429 and "ourly" in r.text:
                waits += 1
                sec = 3660 - int(time.time()) % 3600  # кейинги соат + 1 дақиқа
                print("Соатлик лимит,", sec // 60, "дақиқа кутилади", flush=True)
                time.sleep(sec)
                continue
            errors += 1
            time.sleep(65 if r.status_code == 429 else 5)
        except requests.RequestException as e:
            errors += 1
            print(e, flush=True)
            time.sleep(5)
    raise SystemExit("Маълумот олинмади")

def main():
    with open("districts.json", encoding="utf-8-sig") as f:
        ds = [x["properties"] for x in json.load(f)["features"]]
    acc = [{d: [] for d in DAYS} for _ in ds]
    for model in MODELS:
        for i in range(0, len(ds), BATCH):
            p = ds[i:i + BATCH]
            res = get({"latitude": ",".join(str(x["lat"]) for x in p),
                       "longitude": ",".join(str(x["lon"]) for x in p),
                       "models": model, "hourly": VARS,
                       "timezone": "Asia/Tashkent", "forecast_days": 14})
            for k, loc in enumerate(res):
                for day in DAYS:
                    t, pr, sn, cl = (members(loc["hourly"], v, day) for v in VARS.split(","))
                    if t and pr and sn and cl:
                        acc[i + k][day].append((
                            st.median(map(max, t)), st.median(map(min, t)),
                            sum(sum(r) >= 1 for r in pr) / len(pr), st.median(map(sum, pr)),
                            sum(sum(r) >= 0.5 for r in sn) / len(sn), st.median(map(sum, sn)),
                            st.median(sum(r) / 24 for r in cl)))
            print(model, min(i + BATCH, len(ds)), "/", len(ds), flush=True)
            time.sleep(10)
    out = []
    for props, days in zip(ds, acc):
        row = {"name": props["name"], "region": props["region"], "lat": props["lat"], "lon": props["lon"], "days": {}}
        for day, a in days.items():
            if a:
                tx, tn, pp, mm, sp, cm, cl = (st.mean(c) for c in zip(*a))
                row["days"][day] = {"tx": round(tx), "tn": round(tn), "pp": round(pp * 100),
                                    "mm": round(mm, 1), "sp": round(sp * 100), "cm": round(cm, 1), "cl": round(cl)}
        out.append(row)
    if not any(r["days"] for r in out):
        raise SystemExit("Бўш натижа")
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5))).date()
    with open("districts_fc.json", "w", encoding="utf-8") as f:
        json.dump({"date": str(today), "d": out}, f, ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    main()

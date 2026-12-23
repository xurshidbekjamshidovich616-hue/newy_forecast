"""Вилоят марказлари бўйича 31.12 ва 01.01 ансамбль прогнози → newyear.csv, newyear_history.csv"""
import csv, datetime, os, statistics as st, time
import requests

URL = "https://ensemble-api.open-meteo.com/v1/ensemble"
MODELS = ["ecmwf_ifs025", "gfs_seamless", "icon_seamless"]
DAYS = ["2026-12-31", "2027-01-01"]
VARS = "temperature_2m,precipitation,snowfall,cloud_cover"

CITIES = {
    "Тошкент": (41.31, 69.28), "Нукус": (42.46, 59.60), "Урганч": (41.55, 60.63),
    "Бухоро": (39.77, 64.42), "Навоий": (40.10, 65.38), "Самарқанд": (39.65, 66.96),
    "Қарши": (38.86, 65.79), "Термиз": (37.22, 67.28), "Жиззах": (40.12, 67.84),
    "Гулистон": (40.49, 68.78), "Нурафшон": (41.04, 69.36), "Наманган": (41.00, 71.67),
    "Андижон": (40.78, 72.34), "Фарғона": (40.39, 71.78),
}
FIELDS = ["run_date", "city", "day", "tmax", "tmin", "precip_prob", "precip_mm",
          "snow_prob", "snow_cm", "cloud", "models"]


def members(hourly, var, day):
    """Бир кун учун ҳар бир ансамбль аъзосининг 24 соатлик қатори (тўлиқ бўлмаса олинмайди)."""
    idx = [i for i, t in enumerate(hourly["time"]) if t.startswith(day)]
    out = []
    for key, values in hourly.items():
        if key == var or key.startswith(var + "_member"):
            row = [values[i] for i in idx]
            if len(row) == 24 and None not in row:
                out.append(row)
    return out


def get(params):
    for _ in range(4):
        try:
            r = requests.get(URL, params=params, timeout=(10, 40))
            if r.ok:
                j = r.json()
                return j if isinstance(j, list) else [j]
            print(r.status_code, r.text[:150], flush=True)
            if r.status_code == 429 and ("ourly" in r.text or "aily" in r.text):
                raise SystemExit("Лимит тугаган")
            time.sleep(65 if r.status_code == 429 else 5)
        except requests.RequestException as e:
            print(e, flush=True)
            time.sleep(5)
    raise SystemExit("Маълумот олинмади")


def main():
    names = list(CITIES)
    acc = {(c, d): {} for c in names for d in DAYS}
    for model in MODELS:
        res = get({"latitude": ",".join(str(CITIES[c][0]) for c in names),
                   "longitude": ",".join(str(CITIES[c][1]) for c in names),
                   "models": model, "hourly": VARS,
                   "timezone": "Asia/Tashkent", "forecast_days": 14})
        for city, loc in zip(names, res):
            for day in DAYS:
                t, pr, sn, cl = (members(loc["hourly"], v, day) for v in VARS.split(","))
                if t and pr and sn and cl:
                    acc[city, day][model] = (
                        st.median(map(max, t)), st.median(map(min, t)),
                        sum(sum(r) >= 1 for r in pr) / len(pr), st.median(map(sum, pr)),
                        sum(sum(r) >= 0.5 for r in sn) / len(sn), st.median(map(sum, sn)),
                        st.median(sum(r) / 24 for r in cl))
        print(model, "тайёр", flush=True)
        time.sleep(10)

    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5))).date()
    rows = []
    for (city, day), got in acc.items():
        if not got:
            continue
        tx, tn, pp, mm, sp, cm, cl = (st.mean(c) for c in zip(*got.values()))
        rows.append(dict(zip(FIELDS, [
            str(today), city, day, round(tx), round(tn), round(pp * 100), round(mm, 1),
            round(sp * 100), round(cm, 1), round(cl), "+".join(got)])))
    if not rows:
        raise SystemExit("Бўш натижа")

    new_history = not os.path.exists("newyear_history.csv")
    for path, mode, header in (("newyear.csv", "w", True), ("newyear_history.csv", "a", new_history)):
        with open(path, mode, encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            if header:
                w.writeheader()
            w.writerows(rows)
    print(len(rows), "қатор ёзилди")


if __name__ == "__main__":
    main()

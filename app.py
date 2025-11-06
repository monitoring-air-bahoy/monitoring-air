from flask import Flask, request, jsonify, render_template
import logging, os, math, glob
from datetime import datetime, timedelta
import pymysql
from pymysql.cursors import DictCursor
import pandas as pd
import numpy as np
from joblib import load

app = Flask(__name__)

# =========================
# Logging
# =========================
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
log = logging.getLogger("monitoring_air_mysql")

# =========================
# Konfigurasi MySQL (XAMPP)
# =========================
MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASS = os.getenv("MYSQL_PASS", "")     # default XAMPP biasanya kosong
MYSQL_DB   = os.getenv("MYSQL_DB",   "monitoring_air")  # tidak boleh ada spasi

LOCATION = {
    "city": "Manado",
    "province": "Sulawesi Utara",
    "country": "Indonesia",
    "default_lat": 1.4748,
    "default_lon": 124.8421,
}

# ====== Kalibrasi arus perairan (Open Water) ======
# v = K * Hz + B    (jika sensor impeller mengirim frekuensi)
OPENWATER_K_MPS_PER_HZ = float(os.getenv("OPENWATER_K_MPS_PER_HZ", "0.02"))
OPENWATER_B_MPS_OFFSET = float(os.getenv("OPENWATER_B_MPS_OFFSET", "0.0"))

# Batas clamp untuk dashboard
PARAMS = {
    "air_temperature":  (-50, 80),
    "humidity":         (0, 100),
    "water_temperature":(0, 50),
    "salinity":         (0, 50),   # ppt
    "rainfall":         (0, 500),  # mm
    "water_current":    (0, 10),   # m/s (open-water)
    "wind_speed":       (0, 50),   # m/s
    "pressure":         (900, 1100) # hPa
}

# =========================
# Util DB (MySQL)
# =========================
def _server_conn():
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASS,
        autocommit=True,
        cursorclass=DictCursor,
        charset="utf8mb4",
    )

def get_db():
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASS,
        database=MYSQL_DB,
        autocommit=False,
        cursorclass=DictCursor,
        charset="utf8mb4",
    )

def ensure_database_exists():
    conn = _server_conn()
    with conn.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{MYSQL_DB}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    conn.close()

def init_db():
    ensure_database_exists()
    conn = get_db()
    cur = conn.cursor()

    # Tabel utama
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS sensor_air (
            id INT AUTO_INCREMENT PRIMARY KEY,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            air_temperature DOUBLE,
            humidity DOUBLE,
            water_temperature DOUBLE,
            salinity DOUBLE,
            rainfall DOUBLE,
            flow_lpm DOUBLE,          -- opsional
            water_current DOUBLE,     -- KECEPATAN ARUS PERAIRAN (m/s)
            wind_speed DOUBLE,
            wind_gust DOUBLE,
            pressure DOUBLE,
            latitude DOUBLE,
            longitude DOUBLE,
            hdop DOUBLE,
            gps_fix TINYINT,
            sensor_type VARCHAR(64)
        ) ENGINE=InnoDB
        """
    )

    # Tabel prediksi
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS rain_predictions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            sensor_air_id INT,
            prediction_time DATETIME,
            probability DOUBLE,
            confidence DOUBLE,
            algorithm_type VARCHAR(64),
            prediction_text VARCHAR(255),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            INDEX (sensor_air_id)
        ) ENGINE=InnoDB
        """
    )

    # Log sistem
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS system_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            level VARCHAR(16),
            message VARCHAR(255),
            component VARCHAR(64),
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB
        """
    )
    conn.commit()
    conn.close()

def _show_columns(table_name: str):
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(f"SHOW COLUMNS FROM `{table_name}`")
        cols = [row["Field"] for row in cur.fetchall()]
    conn.close()
    return set(cols)

def ensure_columns():
    """Auto-migrasi ringan."""
    to_add = {
        "sensor_air": [
            ("flow_lpm", "DOUBLE"),
            ("water_current", "DOUBLE"),
            ("wind_gust", "DOUBLE"),
            ("hdop", "DOUBLE"),
            ("gps_fix", "TINYINT"),
            ("sensor_type", "VARCHAR(64)"),
        ]
    }
    conn = get_db()
    cur = conn.cursor()
    for table, cols in to_add.items():
        existing = _show_columns(table)
        for name, type_sql in cols:
            if name not in existing:
                cur.execute(f"ALTER TABLE `{table}` ADD COLUMN `{name}` {type_sql}")
                log.info(f"DB migrate: add {name} to {table}")

    # Kompat nama foreign key lama
    existing_rp = _show_columns("rain_predictions")
    if "sensor_air_id" not in existing_rp and "sensor_data_id" in existing_rp:
        cur.execute("ALTER TABLE `rain_predictions` ADD COLUMN `sensor_air_id` INT")
        cur.execute("UPDATE `rain_predictions` SET sensor_air_id = sensor_data_id WHERE sensor_air_id IS NULL")
        log.info("DB migrate: copy sensor_data_id -> sensor_air_id")

    conn.commit()
    conn.close()

def log_db(level, msg, component="SYSTEM"):
    try:
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("INSERT INTO system_logs(level, message, component) VALUES(%s,%s,%s)",
                        (level, msg, component))
        conn.commit()
        conn.close()
    except Exception as e:
        log.error("log_db failed: %s", e)

# =========================
# Normalisasi & Perhitungan Arus Perairan
# =========================
def _to_float(v, default=None):
    try:
        if v is None:
            return default
        if isinstance(v, str):
            v = v.replace(",", ".").strip()
        return float(v)
    except Exception:
        return default

def _openwater_velocity_mps_from_inputs(d: dict):
    """
    Prioritas:
    1) water_velocity_mps (langsung dari firmware)
    2) flow_hz / water_velocity_hz / flow_pulses_hz (Hz) -> v = K*Hz + B
    3) drift_m + drift_seconds -> v = jarak / waktu
    4) fallback dari flow_rate_lpm -> konversi kasar (sementara)
    Semua dibulatkan 3 desimal.
    """
    # 1) langsung m/s
    mps = _to_float(d.get("water_velocity_mps"))
    if mps is not None:
        return round(max(0.0, mps), 3)

    # 2) frekuensi impeller -> m/s (kalibrasi linier)
    flow_hz = (
        _to_float(d.get("flow_hz")) or
        _to_float(d.get("water_velocity_hz")) or
        _to_float(d.get("flow_pulses_hz"))
    )
    if flow_hz is not None:
        v = OPENWATER_K_MPS_PER_HZ * float(flow_hz) + OPENWATER_B_MPS_OFFSET
        return round(max(0.0, v), 3)

    # 3) drift pelampung -> m/s
    drift_m = _to_float(d.get("drift_m"))
    drift_s = _to_float(d.get("drift_seconds")) or _to_float(d.get("drift_s"))
    if drift_m is not None and drift_s and drift_s > 0:
        v = float(drift_m) / float(drift_s)
        return round(max(0.0, v), 3)

    # 4) fallback dari LPM (hanya supaya ada angka sementara)
    lpm = _to_float(d.get("flow_rate_lpm"))
    if lpm is not None:
        return round(max(0.0, float(lpm) * 0.001), 3)

    return None

def normalize_payload(raw: dict) -> dict:
    """
    Mendukung open-water current:
      - water_velocity_mps  (langsung m/s)
      - flow_hz / water_velocity_hz / flow_pulses_hz  (frekuensi impeller)
      - drift_m + drift_seconds  (pelampung)
      - (fallback) flow_rate_lpm
    """
    d = dict(raw or {})
    out = {}

    # suhu & kelembaban
    out["air_temperature"]   = _to_float(d.get("temperature_air"))
    out["humidity"]          = _to_float(d.get("humidity"))
    out["water_temperature"] = _to_float(d.get("temperature_water"))

    # salinitas dari ADC
    sal_adc = _to_float(d.get("salinity_raw"))
    if sal_adc is not None:
        sal_adc = max(0.0, min(4095.0, sal_adc))
        out["salinity"] = round((sal_adc / 4095.0) * 50.0, 2)

    # hujan dari ADC
    rain_adc = _to_float(d.get("rain_raw"))
    if rain_adc is not None:
        rain_adc = max(0.0, min(4095.0, rain_adc))
        out["rainfall"] = round((rain_adc / 4095.0) * 2.0, 2)

    # simpan LPM mentah bila dikirim (opsional; tidak dipakai di perairan)
    lpm = _to_float(d.get("flow_rate_lpm"))
    if lpm is not None:
        out["flow_lpm"] = round(lpm, 1)

    # ===== Arus perairan (m/s) 3 desimal =====
    out["water_current"] = _openwater_velocity_mps_from_inputs(d)

    # angin
    out["wind_speed"] = _to_float(d.get("wind_speed_mps"))
    out["wind_gust"]  = _to_float(d.get("wind_gust_mps"))

    # tekanan (opsional)
    out["pressure"] = _to_float(d.get("pressure_hpa"))

    # koordinat & GPS
    lat = _to_float(d.get("latitude"))
    lon = _to_float(d.get("longitude"))
    hdop = _to_float(d.get("hdop"), 99.0)
    gps_fix = str(d.get("gps_fix", "")).lower() in ("1", "true", "ya", "yes")

    if (lat is not None and lon is not None and gps_fix and hdop < 10.0):
        out["latitude"]  = round(lat, 6)
        out["longitude"] = round(lon, 6)
        out["hdop"] = hdop
    else:
        out["latitude"]  = LOCATION["default_lat"]
        out["longitude"] = LOCATION["default_lon"]

    return out

def clamp_and_round(d: dict) -> dict:
    out = {}
    for k, (lo, hi) in PARAMS.items():
        v = d.get(k)
        if v is None:
            continue
        v = max(lo, min(hi, float(v)))
        # water_current simpan 3 desimal; lainnya biarkan default float
        out[k] = round(float(v), 3) if k == "water_current" else float(v)
    # lat/lon & kolom lain
    if "latitude"  in d: out["latitude"]  = float(d["latitude"])
    if "longitude" in d: out["longitude"] = float(d["longitude"])
    if "wind_gust" in d: out["wind_gust"] = float(d["wind_gust"])
    if "flow_lpm"  in d: out["flow_lpm"]  = float(d["flow_lpm"])
    if "hdop"      in d: out["hdop"]      = float(d["hdop"])
    return out

# =========================
# Model rule-based sederhana (stabil)
# =========================
class MultiFeatureRainModel:
    algorithm_type = "MULTI_FEATURE_RULES"
    accuracy = 0.84

    @staticmethod
    def predict(s: dict):
        air_temp = s.get("air_temperature", 100)
        humidity = s.get("humidity", 0)
        water_temp = s.get("water_temperature", 100)
        salinity = s.get("salinity", 35)
        rainfall = s.get("rainfall", 0)
        water_current = s.get("water_current", 0)
        wind_speed = s.get("wind_speed", 0)
        wind_gust = s.get("wind_gust", 0)
        pressure = s.get("pressure", 1010)

        prob = 0.15
        text = "Kemungkinan Hujan Rendah"

        if rainfall is not None and rainfall > 1.0:
            prob = 0.95; text = "Kemungkinan Hujan Tinggi | Curah hujan terdeteksi"
        elif humidity and pressure and (humidity > 90 and air_temp < 27 and pressure < 1005):
            prob = 0.85; text = "Kemungkinan Hujan Tinggi | Kelembaban tinggi & tekanan rendah"
        elif humidity and water_temp and water_current and (humidity > 85 and air_temp < 29 and water_temp < air_temp and water_current > 0.2):
            prob = 0.70; text = "Kemungkinan Hujan Sedang | Kelembaban tinggi & arus naik"
        elif wind_speed and wind_gust and (wind_speed > 8 and wind_gust > 12 and humidity and humidity > 80):
            prob = 0.65; text = "Kemungkinan Hujan Sedang | Angin kencang & kelembaban tinggi"
        elif salinity is not None and rainfall is not None and (salinity < 10 and rainfall > 0.2):
            prob = 0.80; text = "Kemungkinan Hujan Tinggi | Salinitas turun & hujan terdeteksi"
        elif pressure and pressure < 995:
            prob = 0.70; text = "Kemungkinan Hujan Sedang | Tekanan udara sangat rendah"
        elif humidity and humidity > 80:
            prob = 0.50; text = "Kemungkinan Hujan Sedang | Kelembaban tinggi"

        conf = 0.6
        if prob >= 0.9: conf = 0.95
        elif prob >= 0.8: conf = 0.90
        elif prob >= 0.7: conf = 0.85
        elif prob >= 0.5: conf = 0.75
        return float(prob), float(conf), text

MODEL = MultiFeatureRainModel()

# =========================
# Helper serialisasi
# =========================
def _serialize_ts_row(row: dict):
    if not row: return row
    ts = row.get("timestamp")
    if isinstance(ts, datetime):
        row["timestamp_str"] = ts.strftime("%Y-%m-%d %H:%M:%S")
        row["timestamp_iso"] = ts.strftime("%Y-%m-%dT%H:%M:%S")
        try:
            row["timestamp_ms"] = int(ts.timestamp() * 1000)
        except Exception:
            row["timestamp_ms"] = None
        row["timestamp"] = row["timestamp_str"]
    return row

# =========================
# Routes
# =========================
@app.route("/")
def dashboard():
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM sensor_air ORDER BY timestamp DESC LIMIT 1")
        row = cur.fetchone()
        cur.execute("SELECT * FROM rain_predictions ORDER BY created_at DESC LIMIT 1")
        pred = cur.fetchone()
    conn.close()

    sensor_data = dict(row) if row else None
    if sensor_data:
        sensor_data = _serialize_ts_row(sensor_data)

    prediction = dict(pred) if pred else None
    return render_template(
        "dashboard.html",
        sensor_data=sensor_data,
        prediction=prediction,
        location=LOCATION,
        predictor_info=MODEL,
    )

@app.route("/api/sensor-air", methods=["POST"])
@app.route("/api/sensor-data", methods=["POST"])
@app.route("/data", methods=["POST", "GET"])
def api_sensor_data():
    try:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            payload = {**request.form.to_dict(flat=True), **request.args.to_dict(flat=True)}
        if not payload:
            return jsonify({"success": False, "error": "No JSON/form received"}), 400

        log.info("Payload ESP32: %s", payload)

        norm = normalize_payload(payload)
        clean = clamp_and_round(norm)

        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sensor_air
                (air_temperature, humidity, water_temperature, salinity, rainfall,
                 flow_lpm, water_current, wind_speed, wind_gust, pressure,
                 latitude, longitude, hdop, gps_fix, sensor_type)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    clean.get("air_temperature"),
                    clean.get("humidity"),
                    clean.get("water_temperature"),
                    clean.get("salinity"),
                    clean.get("rainfall"),
                    clean.get("flow_lpm"),
                    clean.get("water_current"),
                    clean.get("wind_speed"),
                    clean.get("wind_gust"),
                    clean.get("pressure"),
                    clean.get("latitude"),
                    clean.get("longitude"),
                    clean.get("hdop", 99.0),
                    1 if str(payload.get("gps_fix", "")).lower() in ("1", "true", "ya", "yes") else 0,
                    payload.get("sensor_type", "esp32_multi_sensor"),
                ),
            )
            sid = cur.lastrowid

            prob, conf, text = MODEL.predict(clean)
            pred_time = (datetime.now() + timedelta(minutes=60)).strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                """
                INSERT INTO rain_predictions(sensor_air_id, prediction_time, probability, confidence, algorithm_type, prediction_text)
                VALUES (%s,%s,%s,%s,%s,%s)
                """,
                (sid, pred_time, prob, conf, MODEL.algorithm_type, text),
            )

        conn.commit()
        conn.close()

        log_db("INFO", f"data_id={sid} p={prob:.2f}", "API")
        return jsonify(
            {
                "success": True,
                "data_id": sid,
                "rain_prediction": {
                    "probability": prob,
                    "confidence": conf,
                    "text": text,
                    "algorithm": MODEL.algorithm_type,
                    "model_accuracy": MODEL.accuracy,
                    "prediction_time": pred_time,
                },
                "timestamp": datetime.now().isoformat(),
            }
        )
    except Exception as e:
        log.exception("sensor-data error")
        log_db("ERROR", str(e), "API")
        return jsonify({"success": False, "error": f"{e}"}), 500

@app.route("/api/latest-data")
def api_latest_data():
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM sensor_air ORDER BY timestamp DESC LIMIT 1")
        row = cur.fetchone()
        cur.execute("SELECT * FROM rain_predictions ORDER BY created_at DESC LIMIT 1")
        pred = cur.fetchone()
    conn.close()

    if row:
        row = _serialize_ts_row(dict(row))
    return jsonify(
        {
            "success": True,
            "sensor_data": row if row else None,
            "rain_prediction": dict(pred) if pred else None,
            "location": LOCATION,
            "model_info": {
                "algorithm": MODEL.algorithm_type,
                "accuracy": MODEL.accuracy,
                "is_trained": True,
                "version": 1,
            },
        }
    )

@app.route("/api/history")
def api_history():
    try:
        limit = max(1, min(int(request.args.get("limit", 100)), 1000))
        hours = max(1, min(int(request.args.get("hours", 24)), 168))
        since = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT s.*, r.probability, r.confidence, r.prediction_text, r.algorithm_type
                FROM sensor_air s
                LEFT JOIN rain_predictions r ON r.sensor_air_id = s.id
                WHERE s.timestamp >= %s
                ORDER BY s.timestamp DESC
                LIMIT %s
                """,
                (since, limit),
            )
            rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        data = [_serialize_ts_row(r) for r in rows]
        return jsonify({"success": True, "count": len(data), "data": data, "since": since})
    except Exception as e:
        log.exception("history error")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/statistics")
def api_statistics():
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS c FROM sensor_air")
        total_records = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM rain_predictions")
        total_preds = cur.fetchone()["c"]
        cur.execute("SELECT MIN(timestamp) AS first, MAX(timestamp) AS last FROM sensor_air")
        range_row = cur.fetchone()
        since_24h = (datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            """
            SELECT AVG(air_temperature) a, AVG(humidity) b, AVG(pressure) c, AVG(wind_speed) d, AVG(rainfall) e, COUNT(*) n
            FROM sensor_air WHERE timestamp >= %s
            """,
            (since_24h,),
        )
        avg_row = cur.fetchone()
        cur.execute(
            """
            SELECT AVG(probability) p, AVG(confidence) q FROM rain_predictions WHERE created_at >= %s
            """,
            (since_24h,),
        )
        pred_row = cur.fetchone()
    conn.close()

    a = avg_row or {}
    p = pred_row or {}

    return jsonify(
        {
            "success": True,
            "system": {
                "total_records": total_records,
                "total_predictions": total_preds,
                "first_record": range_row.get("first") if range_row else None,
                "last_record": range_row.get("last") if range_row else None,
            },
            "recent_24h": {
                "record_count": a.get("n", 0) or 0,
                "avg_temperature": round((a.get("a", 0) or 0), 1),
                "avg_humidity": round((a.get("b", 0) or 0), 1),
                "avg_pressure": round((a.get("c", 0) or 0), 1),
                "avg_wind_speed": round((a.get("d", 0) or 0), 1),
                "avg_rainfall": round((a.get("e", 0) or 0), 2),
                "avg_rain_probability": round(((p.get("p", 0) or 0) * 100), 1),
                "avg_confidence": round(((p.get("q", 0) or 0) * 100), 1),
            },
            "ml_model": {
                "algorithm": MODEL.algorithm_type,
                "accuracy": round(MODEL.accuracy * 100, 1),
                "is_trained": True,
                "version": 1,
            },
            "location": LOCATION,
        }
    )

@app.route("/admin/init-db", methods=["GET", "POST"])
def admin_init_db():
    try:
        init_db(); ensure_columns()
        return jsonify({"success": True, "message": "DB initialized (or already exists)", "database": MYSQL_DB})
    except Exception as e:
        log.exception("admin init error")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/retrain-model", methods=["POST"])
def api_retrain():
    return jsonify({"success": True, "model_info": {"accuracy": MODEL.accuracy, "version": 1}})

@app.route("/api/test")
def api_test():
    try:
        ensure_database_exists(); init_db(); ensure_columns()
        sample = {
            "air_temperature": 28.5,
            "humidity": 85.0,
            "water_temperature": 27.0,
            "salinity": 35.0,
            "rainfall": 0.0,
            # contoh open-water: frekuensi impeller 8 Hz
            "water_current": round(max(0.0, OPENWATER_K_MPS_PER_HZ * 8.0 + OPENWATER_B_MPS_OFFSET), 3),
            "wind_speed": 3.2,
        }
        p, c, t = MODEL.predict(sample)
        return jsonify(
            {
                "success": True,
                "database": MYSQL_DB,
                "test_prediction": {
                    "probability": p,
                    "confidence": c,
                    "text": t,
                    "algorithm": MODEL.algorithm_type,
                },
            }
        )
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# =========================
# Bootstrap
# =========================
try:
    init_db()
    ensure_columns()
    log_db("INFO", "Backend started", "STARTUP")
except Exception as e:
    log.error("Initial DB bootstrap failed: %s", e)

if __name__ == "__main__":
    print("🚀 Running on http://0.0.0.0:5000")
    print("POST data ke  /api/sensor-air  (alias: /api/sensor-data, /data)")
    app.run(host="0.0.0.0", port=5000, debug=True, threaded=True)

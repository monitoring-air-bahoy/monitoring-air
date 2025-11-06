# 🌊 Microlocal Weather Monitoring System - ESP32 Integration Guide

## 📋 Ringkasan Sistem

Sistem monitoring cuaca mikrolokal dengan Decision Tree Machine Learning yang telah disesuaikan dengan kode ESP32 Anda. Backend Flask menerima data sensor dari ESP32 dan menghasilkan prediksi hujan menggunakan algoritma Decision Tree dengan akurasi 84%.

## 🔧 Konfigurasi ESP32 yang Didukung

### Sensor yang Terintegrasi:
1. **DHT22** - Suhu udara & kelembaban
2. **DS18B20** - Suhu air
3. **Sensor Salinitas** - ADC 0-4095
4. **Sensor Curah Hujan** - ADC 0-4095
5. **Water Flow Sensor** - Pulse counter (LPM)
6. **Anemometer** - Pulse counter (m/s + gust)
7. **GPS Module** - Koordinat + HDOP

### URL Endpoint ESP32:
```cpp
const char* flaskServer = "http://192.168.0.116:5000/data";
```

## 📊 Format Data ESP32 ke Backend

### JSON Payload yang Dikirim ESP32:
```json
{
  "sensor_type": "multi_sensor",
  "temperature_air": 29.8,
  "humidity": 82.5,
  "temperature_water": 27.3,
  "salinity_raw": 2650,
  "rain_raw": 45,
  "flow_rate_lpm": 8.2,
  "wind_speed_mps": 3.4,
  "wind_gust_mps": 5.1,
  "gps_fix": true,
  "latitude": 1.4748,
  "longitude": 124.8421,
  "hdop": 2.1
}
```

### Konversi Otomatis Backend:
- `temperature_air` → `air_temperature` (°C)
- `humidity` → `humidity` (%)
- `temperature_water` → `water_temperature` (°C)
- `salinity_raw` (ADC) → `salinity` (ppt, 0-50)
- `rain_raw` (ADC) → `rainfall` (mm per interval)
- `flow_rate_lpm` → `water_current` (m/s conversion)
- `wind_speed_mps` → `wind_speed` (m/s)
- `wind_gust_mps` → `wind_gust` (m/s)
- GPS koordinat + validasi HDOP

## 🗄️ Database Schema

### Tabel `sensor_data`:
```sql
CREATE TABLE sensor_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    air_temperature REAL,
    humidity REAL,
    water_temperature REAL,
    salinity REAL,
    rainfall REAL,
    water_current REAL,
    wind_speed REAL,
    wind_gust REAL,          -- BARU
    pressure REAL,
    latitude REAL,
    longitude REAL,
    hdop REAL,               -- BARU
    gps_fix BOOLEAN,         -- BARU
    sensor_type TEXT,        -- BARU
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

## 🧠 Decision Tree Machine Learning

### Features yang Digunakan:
1. `air_temperature`
2. `humidity`
3. `water_temperature`
4. `salinity`
5. `water_current`
6. `wind_speed`
7. `pressure`
8. `temp_diff` (calculated)
9. `hour_of_day` (calculated)

### Model Performance:
- **Accuracy**: 84.0%
- **Training Data**: 500 samples synthetic + real data
- **Algorithm**: Decision Tree Classifier
- **Update**: Auto-retrain dengan data baru

## 🌐 API Endpoints

### 1. Data Ingestion (untuk ESP32):
```
POST /data
POST /api/sensor-data
Content-Type: application/json
```

### 2. Dashboard & Monitoring:
```
GET /                    → Dashboard web
GET /api/latest-data     → Data terbaru JSON
GET /api/history         → History data
GET /api/statistics      → Statistik sistem
GET /api/test           → Test sistem
```

### 3. Machine Learning:
```
POST /api/retrain-model  → Retrain Decision Tree
```

## 📱 Dashboard Features

### Real-time Display:
- **Statistics Bar**: Suhu, Kelembaban, Prediksi Hujan, Akurasi Model
- **Sensor Grid**: 9 parameter sensor + wind gust
- **Rain Prediction**: Probabilitas 60 menit kedepan
- **GPS Status**: Koordinat real-time + HDOP
- **System Status**: Backend, DB, ML Model, Sensor Data

### Auto-refresh:
- Setiap 30 detik
- Data freshness indicators
- Real-time GPS status

## ⚙️ Konfigurasi Kalibrasi

### Environment Variables:
```bash
SALINITY_ADC_MAX=4095      # ADC 12-bit ESP32
SALINITY_PPT_MAX=50.0      # Target range ppt
RAIN_ADC_MM_MAX=2.0        # mm per interval at ADC=4095
PIPE_DIAMETER_M=0.0254     # 1 inch default
DEFAULT_PRESSURE=1008.0    # Fallback hPa
```

### GPS Validation:
- GPS fix dalam 15 detik terakhir
- HDOP < 10.0 (backend toleran dari ESP32 < 5.0)
- Coordinate validity check

## 🚀 Status Server

```
🌊 Starting Microlocal Weather Monitoring System (ESP32 Compatible)
🧠 Enhanced with Decision Tree Machine Learning
📍 Location: Manado, Sulawesi Utara
🎯 Rain Prediction: Decision Tree Rain Predictor ML v1.0
📊 Parameters stored: air_temperature, humidity, water_temperature, 
    salinity, rainfall, water_current, wind_speed, pressure
🤖 ML Model accuracy: 84.0%
🚀 Server running on http://0.0.0.0:5000
```

## 📈 Response Example

### Successful Data Ingestion:
```json
{
  "success": true,
  "data_id": 123,
  "rain_prediction": {
    "probability": 0.73,
    "confidence": 0.85,
    "text": "Kemungkinan Hujan Tinggi | Kelembaban tinggi (82.5%)",
    "algorithm": "DECISION_TREE_ML",
    "model_accuracy": 0.84,
    "prediction_time": "2025-09-05T00:49:50.123456"
  },
  "validation_warnings": [
    "Missing parameter: pressure"
  ],
  "timestamp": "2025-09-04T23:49:50.123456"
}
```

## 🔧 Troubleshooting

### Common Issues:

1. **Connection Failed**:
   - Check ESP32 WiFi connection
   - Verify server IP address (192.168.0.116:5000)
   - Ensure Flask server is running

2. **GPS Not Working**:
   - Check GPS module wiring
   - Wait for GPS fix (can take 30s-2min cold start)
   - HDOP should be < 5.0 for good accuracy

3. **Sensor Data Invalid**:
   - Check sensor wiring and power
   - ADC values should be 0-4095
   - Temperature sensors return valid float values

4. **Prediction Accuracy Low**:
   - More training data needed
   - Use retrain endpoint: `POST /api/retrain-model`
   - Check sensor calibration

## 🎯 Next Steps

1. **Deploy ESP32**: Flash kode ke ESP32 dan test koneksi
2. **Calibrate Sensors**: Sesuaikan konstanta ADC berdasarkan sensor real
3. **Monitor Dashboard**: Akses http://192.168.0.116:5000
4. **Collect Data**: Biarkan sistem collect data untuk meningkatkan akurasi ML
5. **Production Deploy**: Gunakan WSGI server untuk production

---

**Status**: ✅ Sistem siap untuk integrasi ESP32
**URL Dashboard**: http://192.168.0.116:5000
**Data Endpoint**: http://192.168.0.116:5000/data

# 🚀 QUICK DEPLOYMENT GUIDE

## Status Saat Ini: ✅ READY TO DEPLOY

Server sudah berjalan di: **http://192.168.0.116:5000**

---

## 🏠 DEPLOYMENT LOKAL (RECOMMENDED)

### 1. Untuk Testing di Jaringan Lokal:

```bash
# Server sudah running, akses dashboard:
http://192.168.0.116:5000

# Update ESP32 code:
const char* flaskServer = "http://192.168.0.116:5000/data";
```

### 2. Untuk Production Local Server:

```bash
# Install Gunicorn
pip install gunicorn

# Run production server
gunicorn --bind 0.0.0.0:5000 --workers 3 app:app

# Atau menggunakan script
python production_start.py
```

---

## ☁️ CLOUD DEPLOYMENT

### Option 1: Heroku (Gratis)

```bash
# Install Heroku CLI, lalu:
heroku create weather-monitoring-your-name
git add .
git commit -m "Deploy weather monitoring"
git push heroku main

# Update ESP32:
const char* flaskServer = "https://weather-monitoring-your-name.herokuapp.com/data";
```

### Option 2: DigitalOcean Droplet ($5/month)

```bash
# 1. Create Ubuntu droplet
# 2. Upload files
# 3. Run:
sudo apt update
sudo apt install python3-pip nginx
pip3 install -r requirements.txt
gunicorn --bind 0.0.0.0:5000 app:app

# Update ESP32:
const char* flaskServer = "http://your-server-ip:5000/data";
```

### Option 3: Docker (Anywhere)

```bash
# Build dan run:
docker-compose up -d

# Check logs:
docker-compose logs -f

# Update ESP32:
const char* flaskServer = "http://docker-host-ip:5000/data";
```

---

## 🔧 ESP32 UPDATE REQUIRED

Ganti IP di ESP32 code:

```cpp
// SEBELUM (development):
const char* flaskServer = "http://192.168.0.116:5000/data";

// SETELAH (production):
const char* flaskServer = "https://your-domain.com/data";
// atau
const char* flaskServer = "http://server-ip:5000/data";
```

---

## 📱 ACCESS POINTS

- **Dashboard**: http://192.168.0.116:5000
- **API Data**: http://192.168.0.116:5000/api/latest-data  
- **ESP32 Endpoint**: http://192.168.0.116:5000/data
- **System Test**: http://192.168.0.116:5000/api/test

---

## ⚡ NEXT STEPS

1. **Test ESP32 Connection**:
   ```bash
   # Test dari PowerShell:
   Invoke-RestMethod -Uri "http://192.168.0.116:5000/data" -Method Post -ContentType "application/json" -Body '{"sensor_type": "multi_sensor", "temperature_air": 29.8, "humidity": 82.5, "temperature_water": 27.3, "salinity_raw": 2650, "rain_raw": 45, "flow_rate_lpm": 8.2, "wind_speed_mps": 3.4, "wind_gust_mps": 5.1, "gps_fix": true, "latitude": 1.4748, "longitude": 124.8421, "hdop": 2.1}'
   ```

2. **Flash ESP32** dengan server IP yang benar

3. **Monitor Dashboard** untuk data real-time

4. **Choose Production Deployment** dari options di atas

---

## 🚨 READY STATUS

✅ Backend Flask running  
✅ Decision Tree ML (84% accuracy)  
✅ Database initialized  
✅ Dashboard responsive  
✅ ESP32 endpoints ready  
✅ Docker configs created  
✅ Heroku configs ready  
✅ Production scripts ready  

**🎯 Sistem siap untuk production deployment!**

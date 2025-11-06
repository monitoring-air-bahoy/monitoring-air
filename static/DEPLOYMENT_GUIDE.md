# 🚀 Panduan Deployment - Sistem Monitoring Cuaca Mikrolokal

## 📋 Opsi Deployment

### 1. 🏠 **Local Network Deployment (Recommended untuk Testing)**

#### Prerequisites:
- Python 3.8+ terinstall
- ESP32 dan komputer dalam jaringan yang sama
- Port 5000 tidak digunakan aplikasi lain

#### Langkah-langkah:

1. **Install Dependencies**
```bash
cd c:\xampp\htdocs\monitoring-air
pip install flask scikit-learn numpy pandas
```

2. **Cek IP Address Komputer**
```bash
# Windows
ipconfig
# Cari IPv4 Address (misal: 192.168.1.100)
```

3. **Run Server**
```bash
python app.py
```

4. **Update ESP32 Code**
```cpp
const char* flaskServer = "http://192.168.1.100:5000/data";
```

5. **Access Dashboard**
- Local: `http://localhost:5000`
- Network: `http://192.168.1.100:5000`

---

### 2. 🌐 **Production Deployment dengan Gunicorn (Linux/Ubuntu)**

#### Setup Server Ubuntu:

1. **Install System Dependencies**
```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv nginx
```

2. **Clone/Upload Project**
```bash
mkdir /opt/weather-monitoring
cd /opt/weather-monitoring
# Upload files or git clone
```

3. **Setup Virtual Environment**
```bash
python3 -m venv venv
source venv/bin/activate
pip install flask gunicorn scikit-learn numpy pandas
```

4. **Install Gunicorn**
```bash
pip install gunicorn
```

5. **Create Gunicorn Service**
```bash
sudo nano /etc/systemd/system/weather-monitoring.service
```

```ini
[Unit]
Description=Weather Monitoring Gunicorn
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/opt/weather-monitoring
Environment="PATH=/opt/weather-monitoring/venv/bin"
ExecStart=/opt/weather-monitoring/venv/bin/gunicorn --workers 3 --bind 0.0.0.0:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```

6. **Start Service**
```bash
sudo systemctl daemon-reload
sudo systemctl start weather-monitoring
sudo systemctl enable weather-monitoring
```

7. **Configure Nginx**
```bash
sudo nano /etc/nginx/sites-available/weather-monitoring
```

```nginx
server {
    listen 80;
    server_name your-domain.com;  # atau IP address

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/weather-monitoring /etc/nginx/sites-enabled
sudo nginx -t
sudo systemctl restart nginx
```

---

### 3. ☁️ **Cloud Deployment**

#### A. **Heroku Deployment**

1. **Install Heroku CLI**
2. **Create Files:**

**requirements.txt**
```
Flask==2.3.3
scikit-learn==1.3.0
numpy==1.24.3
pandas==2.0.3
gunicorn==21.2.0
```

**Procfile**
```
web: gunicorn app:app
```

**runtime.txt**
```
python-3.9.18
```

3. **Deploy Commands**
```bash
heroku create weather-monitoring-app
git add .
git commit -m "Initial deployment"
git push heroku main
heroku open
```

#### B. **DigitalOcean Droplet**

1. **Create Ubuntu 22.04 Droplet**
2. **Follow Production Ubuntu steps above**
3. **Configure Firewall**
```bash
sudo ufw allow 22
sudo ufw allow 80
sudo ufw allow 443
sudo ufw enable
```

#### C. **AWS EC2**

1. **Launch Ubuntu EC2 Instance**
2. **Security Group: Allow ports 22, 80, 443**
3. **Follow Production Ubuntu steps**
4. **Optional: Use AWS RDS for database**

---

### 4. 🐳 **Docker Deployment**

#### Create Dockerfile:
```dockerfile
FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "app:app"]
```

#### Create docker-compose.yml:
```yaml
version: '3.8'
services:
  weather-app:
    build: .
    ports:
      - "5000:5000"
    volumes:
      - ./microlocal_weather.db:/app/microlocal_weather.db
      - ./rain_prediction_model.pkl:/app/rain_prediction_model.pkl
    restart: unless-stopped
    environment:
      - FLASK_ENV=production
```

#### Deploy Commands:
```bash
docker-compose up -d
```

---

## 🔧 **Konfigurasi ESP32 untuk Production**

### Update ESP32 Code:
```cpp
// Development
const char* flaskServer = "http://192.168.1.100:5000/data";

// Production Cloud
const char* flaskServer = "https://your-domain.com/data";

// Production Local Server
const char* flaskServer = "http://server-ip:5000/data";
```

### WiFi Failover (Optional):
```cpp
const char* ssid_primary = "WiFi-Utama";
const char* password_primary = "password123";
const char* ssid_backup = "WiFi-Backup";
const char* password_backup = "backup123";
```

---

## 🔒 **Security & Best Practices**

### 1. **Environment Variables**
```bash
# .env file
FLASK_SECRET_KEY=your-secret-key-here
DATABASE_URL=sqlite:///microlocal_weather.db
```

### 2. **HTTPS Setup (Let's Encrypt)**
```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

### 3. **Firewall Configuration**
```bash
# Ubuntu UFW
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

### 4. **Database Backup**
```bash
# Cron job untuk backup harian
0 2 * * * cp /opt/weather-monitoring/microlocal_weather.db /backup/weather_$(date +\%Y\%m\%d).db
```

---

## 📊 **Monitoring & Maintenance**

### 1. **Log Monitoring**
```bash
# Service logs
sudo journalctl -u weather-monitoring -f

# Nginx logs
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```

### 2. **Health Check Endpoint**
Sudah tersedia di: `GET /api/test`

### 3. **Auto-restart on Failure**
```bash
# Cron job check setiap 5 menit
*/5 * * * * curl -f http://localhost:5000/api/test || sudo systemctl restart weather-monitoring
```

---

## 🚀 **Quick Deployment Commands**

### Local Development:
```bash
cd c:\xampp\htdocs\monitoring-air
python app.py
# Access: http://localhost:5000
```

### Ubuntu Server:
```bash
git clone <your-repo>
cd monitoring-air
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
gunicorn --bind 0.0.0.0:5000 app:app
```

### Docker:
```bash
docker build -t weather-monitoring .
docker run -p 5000:5000 weather-monitoring
```

---

## 🔍 **Troubleshooting**

### Common Issues:

1. **Port 5000 sudah digunakan**
```bash
# Windows
netstat -ano | findstr :5000
# Linux
sudo lsof -i :5000
```

2. **ESP32 tidak bisa connect**
- Check IP address server
- Check firewall settings
- Verify WiFi connection ESP32

3. **Database permission error**
```bash
sudo chown -R www-data:www-data /opt/weather-monitoring/
sudo chmod 664 microlocal_weather.db
```

4. **Memory issues**
```bash
# Increase swap (Ubuntu)
sudo fallocate -l 1G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

---

## 📱 **Access URLs**

- **Dashboard**: `http://your-server:5000/`
- **API JSON**: `http://your-server:5000/api/latest-data`
- **ESP32 Endpoint**: `http://your-server:5000/data`
- **Health Check**: `http://your-server:5000/api/test`

---

## ✅ **Deployment Checklist**

- [ ] Dependencies installed
- [ ] IP address configured
- [ ] ESP32 code updated
- [ ] Server running
- [ ] Dashboard accessible
- [ ] ESP32 sending data
- [ ] ML model trained
- [ ] Backup configured
- [ ] Monitoring setup
- [ ] SSL certificate (production)

---

**Status**: Ready for deployment! 🚀
**Support**: Check logs and health endpoints for issues

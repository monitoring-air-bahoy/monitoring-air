#!/usr/bin/env python3
"""
Production Server Starter for Weather Monitoring System
"""

import os
import subprocess
import sys

def check_dependencies():
    """Check if required packages are installed"""
    required_packages = ['flask', 'gunicorn', 'scikit-learn', 'numpy', 'pandas']
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        print(f"❌ Missing packages: {', '.join(missing_packages)}")
        print("💡 Install with: pip install -r requirements.txt")
        return False
    
    return True

def start_production_server():
    """Start production server with Gunicorn"""
    if not check_dependencies():
        sys.exit(1)
    
    print("🌊 Starting Weather Monitoring System in Production Mode")
    print("🧠 With Decision Tree Machine Learning")
    print("=" * 60)
    
    # Production settings
    workers = 3
    timeout = 120
    bind_address = "0.0.0.0:5000"
    
    cmd = [
        "gunicorn",
        "--bind", bind_address,
        "--workers", str(workers),
        "--timeout", str(timeout),
        "--log-level", "info",
        "--access-logfile", "-",
        "--error-logfile", "-",
        "app:app"
    ]
    
    print(f"🚀 Starting server on {bind_address}")
    print(f"👥 Workers: {workers}")
    print(f"⏱️  Timeout: {timeout}s")
    print("=" * 60)
    print("📱 Dashboard: http://localhost:5000")
    print("🔗 API Test: http://localhost:5000/api/test")
    print("📊 Latest Data: http://localhost:5000/api/latest-data")
    print("=" * 60)
    
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except subprocess.CalledProcessError as e:
        print(f"❌ Server failed to start: {e}")
        sys.exit(1)

if __name__ == "__main__":
    start_production_server()

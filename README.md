# 🛡️ VisionAI Attendance System

A high-performance, real-time AI attendance system built with FastAPI and Computer Vision. VisionAI uses state-of-the-art facial recognition and liveness detection to automate attendance tracking with a premium, responsive dashboard.

---

## 🚀 Key Features

- **⚡ Real-time Dashboard**: Live monitoring of check-ins with instant WebSocket updates.
- **🧠 AI Core**: Powered by FaceNet and OpenCV for high-accuracy facial recognition.
- **🛡️ Anti-Spoofing**: Built-in liveness detection (blink detection) to prevent photo/video spoofing.
- **📋 Student Management**: Easy registration wizard for new students and employees.
- **🕒 Smart Logging**: Automatic punch-in/punch-out logic with a 2-minute cooldown to prevent accidental duplicates.
- **📊 Historical Reports**: Comprehensive logs viewable by date or by individual student.
- **🎨 Premium UI**: Modern glassmorphism design with dark mode and vibrant accents.

---

## 🛠️ Tech Stack

- **Backend**: Python (FastAPI, Uvicorn)
- **Database**: SQLite (SQLAlchemy ORM)
- **Computer Vision**: OpenCV, FaceNet
- **Frontend**: Vanilla JavaScript (ES6+), HTML5, CSS3 (Glassmorphism)
- **Communication**: WebSockets for real-time data streaming

---

## 🚦 Getting Started

### 1. Prerequisites
- Python 3.8+
- Webcam (for Terminal/Kiosk mode)

### 2. Installation
```bash
# Clone the repository
git clone <repository-url>
cd attendance-system

# Install dependencies
pip install -r requirements.txt
```

### 3. Run the Server
```bash
python main.py
```
The server will start on **`http://localhost:8002`**.

---

## 📖 Usage Guide

1. **Dashboard**: Monitor today's attendance, system status, and live activity.
2. **Register**: Add new students by capturing their facial samples via the registration wizard.
3. **Punch Attendance**: Launch the **Kiosk Mode** (Punch Your Attendance) to start the real-time scanning terminal.
4. **View Records**: Click on **Logs** to view all historical data or filter by date.

---

## 📂 Project Structure

```text
├── app/
│   ├── api/          # FastAPI Routes & WebSocket handling
│   ├── core/         # AI Facial Recognition & Liveness logic
│   ├── db/           # Database models and session management
│   ├── static/       # CSS and JavaScript assets
│   └── templates/    # HTML Dashboards
├── data/             # Database and exported reports
├── main.py           # Application Entry Point
└── README.md         # You are here!
```

---

## 🛡️ License
Developed with ❤️ for Advanced Agentic Attendance Tracking.

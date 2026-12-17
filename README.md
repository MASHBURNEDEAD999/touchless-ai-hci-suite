# 🖐️ Multi-Mode Touchless AI HCI Suite

A real-time, software-only Human-Computer Interaction (HCI) system built with **Python, OpenCV, MediaPipe Tasks API, Flask, and PyAutoGUI**. Using only a standard webcam, it tracks 21 3D landmarks across both hands to provide hands-free OS navigation, presentation control, sterile media management, and fullscreen screen annotation—all monitored through a live local web dashboard.

---

## 🚀 Key Features

- **Hybrid Local Web Dashboard (`http://127.0.0.1:5000`):** Streams live MJPEG computer-vision video into a modern dark-mode browser UI with real-time FPS, gesture badges, action feedback, and one-click mode switching while retaining full OS-level control.
- **Asymmetric Dual-Hand Control:** Separates precision continuous tracking (**Right Hand**) from discrete action triggers (**Left Hand**) with cooldown debouncing and EMA landmark smoothing to eliminate cursor jitter.
- **Hands-Free Mode Switching:** Hold the **Peace Sign (`✌️`)** on either hand for **1.2 seconds** (with an on-screen progress bar) to cycle modes without touching the keyboard.

### 🎮 5 Switchable Control Modes

| Mode | Use Case | Right Hand (`R-Hand`) | Left Hand (`L-Hand`) |
| :--- | :--- | :--- | :--- |
| **0: Standby Lock** | Safe talking/demo mode | Visual tracking only | Visual tracking only |
| **1: OS Trackpad & Accessibility** | Hands-free Windows control for motor impairments | **Pointing:** Relative trackpad cursor (with clutching & deadzone) | **Fist:** Left Click<br>**Pinch:** Right Click<br>**Thumbs Up:** Double Click<br>**Open Palm:** Scroll Up/Down |
| **2: Presentation Controller** | Touchless lectures & slide decks | **Open Palm:** Next Slide<br>**Fist:** Previous Slide<br>**Pointing:** Laser cursor | **Pinch:** Zoom In<br>**Fist:** Zoom Out<br>**Thumbs Up:** Blackout Screen (`B`) |
| **3: Sterile Media Studio** | Gloved/messy hands (doctors, labs, kitchens) | **Pinch (High/Low):** System Volume Up/Down | **Open Palm:** Play/Pause<br>**Fist:** Mute/Unmute<br>**Thumbs Up:** Capture Screenshot |
| **4: Screen Air-Canvas Overlay** | Drawing directly over slides & desktop apps | **Pointing:** Draw ink on transparent fullscreen overlay | **Open Palm:** Cycle Brush Colors<br>**Fist:** Clear Screen<br>**Pinch:** Save `annotated_screen.png` |

---

## ⚙️ Quick Setup & Run

1. **Clone the repository:**
   ```bash
   git clone https://github.com
   cd YOUR_REPO_NAME

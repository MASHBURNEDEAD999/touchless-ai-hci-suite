import cv2
import time
import os
import threading
import webbrowser
import pyautogui
import numpy as np
import tkinter as tk
from flask import Flask, render_template, Response, jsonify, request
from tracker import HandTracker
from recognizer import GestureRecognizer
from performance import LandmarkSmoother

# Performance & Safety Settings
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app_flask = Flask(__name__, template_folder=os.path.join(ROOT_DIR, "templates"))

class DesktopOverlayCanvas:
    """Transparent fullscreen canvas for drawing over desktop & slides."""
    def __init__(self, width, height):
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.geometry(f"{width}x{height}+0+0")
        self.root.wm_attributes("-topmost", True)
        self.transparent_color = "#010101"
        self.root.wm_attributes("-transparentcolor", self.transparent_color)

        self.canvas = tk.Canvas(
            self.root, width=width, height=height,
            bg=self.transparent_color, highlightthickness=0
        )
        self.canvas.pack()
        self.visible = False
        self.root.withdraw()

    def show(self):
        if not self.visible:
            self.root.deiconify()
            self.visible = True

    def hide(self):
        if self.visible:
            self.root.withdraw()
            self.visible = False

    def draw_segment(self, x1, y1, x2, y2, color_hex, width=6):
        self.canvas.create_line(
            x1, y1, x2, y2, fill=color_hex, width=width,
            capstyle=tk.ROUND, smooth=True
        )

    def clear(self):
        self.canvas.delete("all")

    def update(self):
        self.root.update_idletasks()
        self.root.update()

class HandTrackingEngine:
    def __init__(self):
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        self.tracker = HandTracker(max_hands=2, detection_con=0.7, track_con=0.7)
        self.smoother = LandmarkSmoother(alpha=0.55)
        self.p_time = 0

        # Start safely in Standby with AI tracking paused until user clicks Ready/Start
        self.tracking_active = False
        self.running = True

        self.prev_cursor_pos = None
        self.trackpad_sensitivity = 2.2

        self.screen_width, self.screen_height = pyautogui.size()
        self.frame_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.frame_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        self.prev_draw_pos = None
        self.hex_colors = ["#FF00FF", "#00FFFF", "#00FF00", "#FFD700"]
        self.color_names = ["Magenta", "Cyan", "Green", "Gold"]
        self.color_idx = 0

        self.modes = [
            "0: STANDBY (LOCKED)",
            "1: OS TRACKPAD & ACCESSIBILITY",
            "2: PRESENTATION CONTROLLER",
            "3: STERILE MEDIA STUDIO",
            "4: SCREEN AIR-CANVAS OVERLAY"
        ]
        self.mode_idx = 0  # Boot directly into Standby Mode

        self.last_action_time = 0
        self.action_cooldown = 0.8
        self.last_action_text = "Camera Ready — Click 'Start Tracking' when set"

        self.mode_hold_start = None
        self.mode_hold_duration = 1.2

        self.lock = threading.Lock()
        self.latest_jpeg = None
        self.fps = 0
        self.left_gesture = "Paused"
        self.right_gesture = "Paused"
        self.clear_requested = False

    def trigger_action(self, label, action_fn, cooldown=None):
        now = time.time()
        cd = cooldown if cooldown is not None else self.action_cooldown
        if now - self.last_action_time >= cd:
            action_fn()
            self.last_action_time = now
            self.last_action_text = label
            return True
        return False

    def run_loop(self):
        overlay = DesktopOverlayCanvas(self.screen_width, self.screen_height)

        while self.cap.isOpened() and self.running:
            success, img = self.cap.read()
            if not success:
                continue

            img = cv2.flip(img, 1)

            left_hand = None
            right_hand = None
            l_gest = "Paused"
            r_gest = "Paused"
            hold_progress = 0.0

            if self.tracking_active:
                img = self.tracker.find_hands(img)
                hands = self.tracker.get_position(img)
                l_gest = "None"
                r_gest = "None"

                for hand in hands:
                    label = hand["label"]
                    hand["lm_list"] = self.smoother.smooth(label, hand["lm_list"])
                    fingers = self.tracker.fingers_up(hand)
                    gesture = GestureRecognizer.recognize(hand, fingers)

                    if label == "Left":
                        left_hand = hand
                        l_gest = gesture
                    elif label == "Right":
                        right_hand = hand
                        r_gest = gesture

                # Hands-Free Mode Switching (Hold Peace Sign for 1.2s)
                if l_gest == "Peace" or r_gest == "Peace":
                    if self.mode_hold_start is None:
                        self.mode_hold_start = time.time()
                    elapsed = time.time() - self.mode_hold_start
                    hold_progress = elapsed / self.mode_hold_duration
                    if elapsed >= self.mode_hold_duration:
                        self.mode_idx = (self.mode_idx + 1) % len(self.modes)
                        self.last_action_text = f"Switched to {self.modes[self.mode_idx]}"
                        self.mode_hold_start = None
                        self.prev_cursor_pos = None
                        self.prev_draw_pos = None
                        hold_progress = 0.0
                else:
                    self.mode_hold_start = None

                if self.clear_requested:
                    overlay.clear()
                    self.clear_requested = False

                if self.mode_idx == 4:
                    overlay.show()
                else:
                    overlay.hide()
                    self.prev_draw_pos = None

                # --- MODE 1: OS TRACKPAD & ACCESSIBILITY ---
                if self.mode_idx == 1:
                    if right_hand and r_gest == "Pointing":
                        idx_tip = right_hand["lm_list"][8]
                        curr_x, curr_y = idx_tip[0], idx_tip[1]
                        if self.prev_cursor_pos is not None:
                            dx = (curr_x - self.prev_cursor_pos[0]) * self.trackpad_sensitivity
                            dy = (curr_y - self.prev_cursor_pos[1]) * self.trackpad_sensitivity
                            if abs(dx) > 2 or abs(dy) > 2:
                                pyautogui.moveRel(dx, dy)
                        self.prev_cursor_pos = (curr_x, curr_y)
                    else:
                        self.prev_cursor_pos = None

                    if left_hand:
                        if l_gest == "Fist":
                            self.trigger_action("Left Click (LMB)", pyautogui.click, 0.6)
                        elif l_gest == "Pinch":
                            self.trigger_action("Right Click (RMB)", pyautogui.rightClick, 0.7)
                        elif l_gest == "Thumbs Up":
                            self.trigger_action("Double Click", pyautogui.doubleClick, 0.8)
                        elif l_gest == "Open Palm":
                            palm_y = left_hand["lm_list"][9][1]
                            if palm_y < self.frame_height * 0.4:
                                pyautogui.scroll(35)
                                self.last_action_text = "Scrolling UP"
                            elif palm_y > self.frame_height * 0.6:
                                pyautogui.scroll(-35)
                                self.last_action_text = "Scrolling DOWN"
                else:
                    self.prev_cursor_pos = None

                # --- MODE 2: PRESENTATION CONTROLLER ---
                if self.mode_idx == 2:
                    if right_hand:
                        if r_gest == "Open Palm":
                            self.trigger_action("Next Slide", lambda: pyautogui.press("right"), 1.0)
                        elif r_gest == "Fist":
                            self.trigger_action("Previous Slide", lambda: pyautogui.press("left"), 1.0)
                        elif r_gest == "Pointing":
                            idx_tip = right_hand["lm_list"][8]
                            sx = np.interp(idx_tip[0], (100, self.frame_width - 100), (0, self.screen_width))
                            sy = np.interp(idx_tip[1], (100, self.frame_height - 100), (0, self.screen_height))
                            pyautogui.moveTo(sx, sy)
                    if left_hand:
                        if l_gest == "Pinch":
                            self.trigger_action("Zoom In", lambda: pyautogui.hotkey("ctrl", "+"), 0.8)
                        elif l_gest == "Fist":
                            self.trigger_action("Zoom Out", lambda: pyautogui.hotkey("ctrl", "-"), 0.8)
                        elif l_gest == "Thumbs Up":
                            self.trigger_action("Screen Blackout Toggle", lambda: pyautogui.press("b"), 1.0)

                # --- MODE 3: STERILE MEDIA STUDIO ---
                elif self.mode_idx == 3:
                    if right_hand and r_gest == "Pinch":
                        pinch_y = right_hand["lm_list"][8][1]
                        if pinch_y < self.frame_height * 0.42:
                            self.trigger_action("Volume UP", lambda: pyautogui.press("volumeup"), 0.15)
                        elif pinch_y > self.frame_height * 0.58:
                            self.trigger_action("Volume DOWN", lambda: pyautogui.press("volumedown"), 0.15)
                    if left_hand:
                        if l_gest == "Open Palm":
                            self.trigger_action("Media Play / Pause", lambda: pyautogui.press("playpause"), 1.0)
                        elif l_gest == "Fist":
                            self.trigger_action("Mute / Unmute", lambda: pyautogui.press("volumemute"), 1.0)
                        elif l_gest == "Thumbs Up":
                            self.trigger_action("Screenshot Captured", lambda: pyautogui.hotkey("win", "printscreen"), 1.5)

                # --- MODE 4: SCREEN AIR-CANVAS OVERLAY ---
                elif self.mode_idx == 4:
                    if right_hand and r_gest == "Pointing":
                        tip = right_hand["lm_list"][8]
                        sx = int(np.interp(tip[0], (140, self.frame_width - 140), (0, self.screen_width)))
                        sy = int(np.interp(tip[1], (100, self.frame_height - 100), (0, self.screen_height)))
                        pyautogui.moveTo(sx, sy)
                        if self.prev_draw_pos is not None:
                            overlay.draw_segment(
                                self.prev_draw_pos[0], self.prev_draw_pos[1],
                                sx, sy, self.hex_colors[self.color_idx], width=6
                            )
                        self.prev_draw_pos = (sx, sy)
                        self.last_action_text = f"Drawing ({self.color_names[self.color_idx]})"
                    else:
                        self.prev_draw_pos = None

                    if left_hand:
                        if l_gest == "Open Palm":
                            def next_color():
                                self.color_idx = (self.color_idx + 1) % len(self.hex_colors)
                            self.trigger_action(f"Color: {self.color_names[(self.color_idx + 1) % len(self.hex_colors)]}", next_color, 0.8)
                        elif l_gest == "Fist":
                            self.trigger_action("Screen Canvas Cleared", overlay.clear, 0.8)
                        elif l_gest == "Pinch":
                            def save_annotated():
                                pyautogui.screenshot("annotated_screen.png")
                            self.trigger_action("Saved annotated_screen.png", save_annotated, 1.5)
            else:
                # Tracking is paused: keep overlay hidden and draw subtle standby watermark on preview
                overlay.hide()
                self.prev_cursor_pos = None
                self.prev_draw_pos = None
                cv2.rectangle(img, (20, 20), (470, 58), (15, 20, 30), -1)
                cv2.putText(img, "PREVIEW ONLY - CLICK 'START TRACKING'", (32, 45),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 215, 255), 2)

            overlay.update()

            if hold_progress > 0:
                bar_w = int(320 * min(hold_progress, 1.0))
                cv2.rectangle(img, (20, 20), (340, 45), (40, 40, 40), -1)
                cv2.rectangle(img, (20, 20), (20 + bar_w, 45), (0, 215, 255), -1)
                cv2.putText(img, "HOLD PEACE TO SWITCH MODE", (28, 38),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)

            c_time = time.time()
            fps = 1 / (c_time - self.p_time) if (c_time - self.p_time) > 0 else 0
            self.p_time = c_time

            _, buffer = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 80])
            with self.lock:
                self.latest_jpeg = buffer.tobytes()
                self.fps = fps
                self.left_gesture = l_gest
                self.right_gesture = r_gest

        overlay.root.destroy()
        self.cap.release()

engine = HandTrackingEngine()

@app_flask.route("/")
def index():
    return render_template("index.html")

@app_flask.route("/video_feed")
def video_feed():
    def generate():
        while engine.running:
            with engine.lock:
                frame = engine.latest_jpeg
            if frame is not None:
                yield (b"--frame\r\n"
                       b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n")
            time.sleep(0.015)
    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app_flask.route("/status")
def status():
    with engine.lock:
        return jsonify({
            "fps": engine.fps,
            "mode_idx": engine.mode_idx,
            "tracking_active": engine.tracking_active,
            "left_gesture": engine.left_gesture,
            "right_gesture": engine.right_gesture,
            "last_action": engine.last_action_text,
            "sensitivity": engine.trackpad_sensitivity
        })

@app_flask.route("/toggle_tracking", methods=["POST"])
def toggle_tracking():
    engine.tracking_active = not engine.tracking_active
    if engine.tracking_active:
        engine.last_action_text = "AI Tracking Started (Select a Mode)"
    else:
        engine.last_action_text = "AI Tracking Paused"
    return ("", 204)

@app_flask.route("/set_mode/<int:idx>", methods=["POST"])
def set_mode(idx):
    if 0 <= idx < len(engine.modes):
        engine.mode_idx = idx
        engine.last_action_text = f"Switched to {engine.modes[idx]}"
    return ("", 204)

@app_flask.route("/set_sensitivity", methods=["POST"])
def set_sensitivity():
    data = request.get_json(silent=True) or {}
    val = float(data.get("value", 2.2))
    engine.trackpad_sensitivity = max(0.8, min(5.0, val))
    engine.last_action_text = f"Trackpad Speed: {engine.trackpad_sensitivity:.1f}x"
    return ("", 204)

@app_flask.route("/clear_canvas", methods=["POST"])
def clear_canvas():
    engine.clear_requested = True
    engine.last_action_text = "Screen Canvas Cleared"
    return ("", 204)

@app_flask.route("/shutdown", methods=["POST"])
def shutdown():
    engine.running = False
    threading.Timer(0.4, lambda: os._exit(0)).start()
    return ("", 204)

if __name__ == "__main__":
    vision_thread = threading.Thread(target=engine.run_loop, daemon=True)
    vision_thread.start()
    
    threading.Timer(1.2, lambda: webbrowser.open("http://127.0.0.1:5000")).start()
    print("Web Dashboard running at http://127.0.0.1:5000")
    app_flask.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)

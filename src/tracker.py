import cv2
import mediapipe as mp
import numpy as np
import os

from mediapipe.tasks import python
from mediapipe.tasks.python import vision

class HandTracker:
    """
    Modern HandTracker using MediaPipe Tasks API with true-mirror handedness correction.
    """
    def __init__(self, model_path='hand_landmarker.task', max_hands=2, detection_con=0.7, track_con=0.7):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        root_dir = os.path.dirname(current_dir)
        full_model_path = os.path.join(root_dir, model_path)
        
        if not os.path.exists(full_model_path):
            raise FileNotFoundError(f"Model file not found at {full_model_path}. Please ensure 'hand_landmarker.task' is in the project root.")

        base_options = python.BaseOptions(model_asset_path=full_model_path)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.IMAGE,
            num_hands=max_hands,
            min_hand_detection_confidence=detection_con,
            min_hand_presence_confidence=detection_con,
            min_tracking_confidence=track_con
        )
        self.detector = vision.HandLandmarker.create_from_options(options)
        self.results = None

    def find_hands(self, img, draw=True):
        """Processes the mirrored image and finds hand landmarks."""
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=img_rgb)
        
        self.results = self.detector.detect(mp_image)
        
        if draw and self.results.hand_landmarks:
            from utils import DrawingHelper
            DrawingHelper.draw_landmarks(img, self.results)
            
        return img

    def get_position(self, img):
        """Extracts landmark positions and corrects Left/Right labels for mirrored video."""
        hands_list = []
        if self.results and self.results.hand_landmarks:
            h, w, _ = img.shape
            for i, hand_lms in enumerate(self.results.hand_landmarks):
                lm_list = []
                for lm in hand_lms:
                    cx, cy = int(lm.x * w), int(lm.y * h)
                    lm_list.append((cx, cy, lm.z))
                
                # Swap label so mirrored webcam matches your actual physical hand
                raw_label = self.results.handedness[i][0].category_name
                true_label = "Right" if raw_label == "Left" else "Left"
                
                hands_list.append({
                    "id": i,
                    "lm_list": lm_list,
                    "label": true_label
                })
        return hands_list

    def fingers_up(self, hand):
        """Determines which fingers are open based on corrected true-mirror handedness."""
        lm_list = hand["lm_list"]
        label = hand["label"]
        fingers = []
        
        # In mirrored view:
        # True Right hand is on the right side of screen -> thumb tip (4) is to the LEFT (smaller x) of joint (3)
        # True Left hand is on the left side of screen -> thumb tip (4) is to the RIGHT (larger x) of joint (3)
        if label == "Right":
            fingers.append(1 if lm_list[4][0] < lm_list[3][0] else 0)
        else:
            fingers.append(1 if lm_list[4][0] > lm_list[3][0] else 0)
        
        # 4 Fingers: Vertical comparison (tip y < PIP joint y means finger is up)
        tip_ids = [8, 12, 16, 20]
        for tip_id in tip_ids:
            fingers.append(1 if lm_list[tip_id][1] < lm_list[tip_id - 2][1] else 0)
                
        return fingers

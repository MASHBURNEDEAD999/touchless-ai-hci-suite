from utils import calculate_distance

class GestureRecognizer:
    """
    Analyzes hand landmarks and finger states to recognize specific gestures.
    """
    
    @staticmethod
    def recognize(hand, fingers):
        lm_list = hand["lm_list"]
        
        # 1. Fist: Check FIRST so curling all fingers never falsely triggers Pinch!
        if fingers == [0, 0, 0, 0, 0]:
            return "Fist"

        # 2. Thumbs Up: Only Thumb extended
        if fingers == [1, 0, 0, 0, 0]:
            return "Thumbs Up"

        # 3. Open Palm: All 5 fingers extended
        if fingers == [1, 1, 1, 1, 1]:
            return "Open Palm"

        # 4. Pinch: Thumb tip (4) and Index tip (8) close together while hand isn't a closed fist
        pinch_dist = calculate_distance(lm_list[4], lm_list[8])
        if pinch_dist < 38 and fingers[2] == 0 and fingers[3] == 0:
            return "Pinch"
            
        # 5. Pointing: Only Index extended
        if fingers == [0, 1, 0, 0, 0]:
            return "Pointing"
            
        # 6. Peace: Index and Middle extended
        if fingers == [0, 1, 1, 0, 0]:
            return "Peace"

        return "Unknown"

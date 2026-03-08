import cv2
import mediapipe as mp
import pygetwindow as gw
import time
import math

# Fungsi menghitung jarak Euclidean
def get_distance(p1, p2):
    return math.sqrt((p1.x - p2.x)**2 + (p1.y - p2.y)**2)

# Fungsi menghitung sudut antara 3 titik (dalam derajat)
def get_angle(a, b, c):
    ang = math.degrees(math.atan2(c.y-b.y, c.x-b.x) - math.atan2(a.y-b.y, a.x-b.x))
    return abs(ang) + 360 if ang < 0 else abs(ang)

# 1. Inisialisasi MediaPipe
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=2, 
    min_detection_confidence=0.7,
    min_tracking_confidence=0.5
)
mp_draw = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)

# 2. Variabel State Machine
current_state = "IDLE"
selected_window = None
locked_hand_label = None 

print("--- Telekinesis System: Professional Logger Active ---")

while cap.isOpened():
    success, img = cap.read()
    if not success: continue

    img = cv2.flip(img, 1)
    results = hands.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

    if results.multi_hand_landmarks:
        target_hand = None
        hand_confidence = 0
        
        # LOGIKA PEMILIHAN TANGAN (STICKY PRIORITY)
        if current_state == "IDLE":
            max_openness = 0
            for i, hand_lms in enumerate(results.multi_hand_landmarks):
                openness = get_distance(hand_lms.landmark[8], hand_lms.landmark[5])
                if openness > max_openness:
                    max_openness = openness
                    target_hand = hand_lms
                    hand_confidence = results.multi_handedness[i].classification[0].score
                    locked_hand_label = results.multi_handedness[i].classification[0].label
        else:
            for i, hand_lms in enumerate(results.multi_hand_landmarks):
                if results.multi_handedness[i].classification[0].label == locked_hand_label:
                    target_hand = hand_lms
                    hand_confidence = results.multi_handedness[i].classification[0].score
                    break

        if target_hand:
            hand_lms = target_hand
            y_wrist = hand_lms.landmark[0].y
            x_wrist = hand_lms.landmark[0].x

            # Hitung Sudut Jari Telunjuk (Landmark 5, 6, 8) untuk Math Log
            index_angle = get_angle(hand_lms.landmark[5], hand_lms.landmark[6], hand_lms.landmark[8])

            # Logika Gestur
            fingers_open = (
                hand_lms.landmark[8].y < hand_lms.landmark[6].y and
                hand_lms.landmark[12].y < hand_lms.landmark[10].y and
                hand_lms.landmark[16].y < hand_lms.landmark[14].y
            )
            fingers_closed = (
                hand_lms.landmark[8].y > hand_lms.landmark[6].y and
                hand_lms.landmark[12].y > hand_lms.landmark[10].y
            )

            gesture_name = "OPEN PALM" if fingers_open else "FIST/CLOSED" if fingers_closed else "UNKNOWN"

            # Tentukan Lokasi Monitor
            if y_wrist > 0.5:
                lokasi = "LAPTOP"
                target_y = 0 
            else:
                lokasi = "TV"
                target_y = -1080 

            # --- LOG TERMINAL (DETAILED TELEMETRY) ---
            print(f"[LOG] Hand: {locked_hand_label} | Side: {'Right' if x_wrist > 0.5 else 'Left'}")
            print(f"      Gesture: {gesture_name} | Position: {lokasi} (Y:{y_wrist:.2f})")
            print(f"      Accuracy: {hand_confidence*100:.1f}% | Index Angle: {index_angle:.1f} deg")
            print(f"      System State: {current_state}")
            if selected_window:
                print(f"      Target App: {selected_window.title[:30]}")
            print("-" * 50)

            # --- LOGIKA SISTEM ---
            if fingers_open and current_state == "IDLE":
                active_win = gw.getActiveWindow()
                if active_win and "Telekinesis" not in active_win.title:
                    selected_window = active_win
                    current_state = "LOCKED"
                    print(">>> ACTION: HAND LOCKED - SYSTEM READY")
                    time.sleep(0.5)

            elif fingers_closed and current_state == "LOCKED":
                current_state = "GRABBED"
                print(">>> ACTION: APP GRABBED - READY TO MOVE")
                time.sleep(0.5)

            elif fingers_open and current_state == "GRABBED":
                if selected_window:
                    try:
                        if selected_window.isMaximized: selected_window.restore()
                        selected_window.moveTo(0, target_y)
                        time.sleep(0.2) 
                        selected_window.maximize()
                        print(f">>> DONE: MOVED TO {lokasi}")
                    except Exception as e:
                        print(f">>> ERROR: {e}")
                
                current_state = "IDLE"
                selected_window = None
                locked_hand_label = None 
                time.sleep(0.5)

            # --- GUI INFO ---
            cv2.rectangle(img, (10, 10), (420, 140), (40, 40, 40), -1)
            color = (0, 255, 0) if current_state == "IDLE" else (0, 165, 255) if current_state == "LOCKED" else (0, 0, 255)
            cv2.putText(img, f"STATUS: {current_state}", (25, 45), 1, 1.5, color, 2)
            cv2.putText(img, f"POSISI: {lokasi} | ACC: {hand_confidence*100:.0f}%", (25, 80), 1, 1.0, (255, 255, 0), 1)
            
            hand_info = f"HAND: {locked_hand_label} | {gesture_name}"
            cv2.putText(img, hand_info, (25, 105), 1, 0.9, (200, 200, 200), 1)
            
            if selected_window:
                name = selected_window.title[:25] + ".."
                cv2.putText(img, f"LOCKED: {name}", (25, 130), 1, 0.9, (255, 255, 255), 1)
                
            mp_draw.draw_landmarks(img, hand_lms, mp_hands.HAND_CONNECTIONS)

    cv2.imshow("Telekinesis Debug", img)
    if cv2.waitKey(1) & 0xFF == ord('q'): break

cap.release()
cv2.destroyAllWindows()
import cv2
import mediapipe as mp
import pygetwindow as gw
import time
import math

# --- FUNGSI UTILITY ---
def get_distance(p1, p2):
    return math.sqrt((p1.x - p2.x)**2 + (p1.y - p2.y)**2)

def get_angle(a, b, c):
    ang = math.degrees(math.atan2(c.y-b.y, c.x-b.x) - math.atan2(a.y-b.y, a.x-b.x))
    return abs(ang) + 360 if ang < 0 else abs(ang)

# --- INISIALISASI ---
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=2, 
    min_detection_confidence=0.8,
    min_tracking_confidence=0.7 
)
mp_draw = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)

# State Machine Variables
current_state = "IDLE"
selected_window = None
locked_hand_label = None 

print("--- FX Ecosystem: Full Logging & Seamless Transfer Active ---")

while cap.isOpened():
    success, img = cap.read()
    if not success: continue

    img = cv2.flip(img, 1)
    results = hands.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

    target_hand = None
    hand_confidence = 0
    
    if results.multi_hand_landmarks:
        valid_hands_data = []
        for i, hand_lms in enumerate(results.multi_hand_landmarks):
            # 1. FILTER AREA: Abaikan area wajah (y < 0.2)
            if hand_lms.landmark[0].y < 0.2: continue
            
            # 2. FILTER GESTUR & ANTI-OBJECT:
            # Mengukur jarak ujung jari telunjuk ke pangkal untuk cek "siap kontrol"
            openness = get_distance(hand_lms.landmark[8], hand_lms.landmark[5])
            middle_is_open = hand_lms.landmark[12].y < hand_lms.landmark[10].y
            
            label = results.multi_handedness[i].classification[0].label
            score = results.multi_handedness[i].classification[0].score
            
            valid_hands_data.append({
                "lms": hand_lms, 
                "label": label, 
                "openness": openness, 
                "is_ready": openness > 0.12 and middle_is_open,
                "score": score
            })

        if valid_hands_data:
            # --- LOGIKA PEMILIHAN TANGAN (SEAMLESS) ---
            if current_state == "IDLE" or current_state == "GRABBED":
                # Cari tangan yang paling "Ready" (Terbuka lebar)
                ready_hands = [h for h in valid_hands_data if h['is_ready']]
                
                if ready_hands:
                    best_hand = max(ready_hands, key=lambda x: x['openness'])
                    target_hand = best_hand['lms']
                    locked_hand_label = best_hand['label']
                    hand_confidence = best_hand['score']
                elif current_state == "GRABBED":
                    # Jika sedang mengepal, cari tangan yang labelnya sama dengan yang nge-lock tadi
                    fist_hand = next((h for h in valid_hands_data if h['label'] == locked_hand_label), None)
                    if not fist_hand:
                        fist_hand = next((h for h in valid_hands_data if h['openness'] < 0.1), None)
                    
                    if fist_hand:
                        target_hand = fist_hand['lms']
                        locked_hand_label = fist_hand['label']
                        hand_confidence = fist_hand['score']
            
            elif current_state == "LOCKED":
                found_locked = next((h for h in valid_hands_data if h['label'] == locked_hand_label), None)
                if found_locked:
                    target_hand = found_locked['lms']
                    hand_confidence = found_locked['score']
                else:
                    current_state = "IDLE"

        if target_hand:
            hand_lms = target_hand
            y_wrist = hand_lms.landmark[0].y
            x_wrist = hand_lms.landmark[0].x

            # Hitung Sudut Jari Telunjuk untuk Log Detail
            index_angle = get_angle(hand_lms.landmark[5], hand_lms.landmark[6], hand_lms.landmark[8])

            # Deteksi Gestur
            fingers_open = (
                hand_lms.landmark[8].y < hand_lms.landmark[6].y and
                hand_lms.landmark[12].y < hand_lms.landmark[10].y
            )
            fingers_closed = (
                hand_lms.landmark[8].y > hand_lms.landmark[6].y and
                hand_lms.landmark[12].y > hand_lms.landmark[10].y
            )

            gesture_name = "OPEN PALM" if fingers_open else "FIST/CLOSED" if fingers_closed else "UNKNOWN"
            lokasi = "LAPTOP" if y_wrist > 0.5 else "TV"
            target_y = 0 if lokasi == "LAPTOP" else -1080 

            # --- LOG TERMINAL LENGKAP (SESUAI PERMINTAAN) ---
            print(f"[LOG] Hand: {locked_hand_label} | Side: {'Right' if x_wrist > 0.5 else 'Left'}")
            print(f"      Gesture: {gesture_name} | Position: {lokasi} (Y:{y_wrist:.2f})")
            print(f"      Accuracy: {hand_confidence*100:.1f}% | Index Angle: {index_angle:.1f} deg")
            print(f"      State: {current_state}")
            print("-" * 50)

            # --- ACTION LOGIC ---
            if fingers_open and current_state == "IDLE":
                active_win = gw.getActiveWindow()
                if active_win and "FX Ecosystem" not in active_win.title:
                    selected_window = active_win
                    current_state = "LOCKED"
                    print(">>> ACTION: HAND LOCKED")
                    time.sleep(0.5)

            elif fingers_closed and current_state == "LOCKED":
                current_state = "GRABBED"
                print(">>> ACTION: APP GRABBED")
                time.sleep(0.5)

            elif fingers_open and current_state == "GRABBED":
                if selected_window:
                    try:
                        if selected_window.isMaximized: selected_window.restore()
                        selected_window.moveTo(0, target_y)
                        time.sleep(0.2) 
                        selected_window.maximize()
                        print(f">>> DONE: MOVED TO {lokasi} BY {locked_hand_label}")
                    except: pass
                
                current_state = "IDLE"
                selected_window = None
                locked_hand_label = None 
                time.sleep(0.5)

            # --- GUI RENDER ---
            cv2.rectangle(img, (10, 10), (450, 150), (40, 40, 40), -1)
            color = (0, 255, 0) if current_state == "IDLE" else (0, 165, 255) if current_state == "LOCKED" else (0, 0, 255)
            cv2.putText(img, f"STATUS: {current_state}", (25, 45), 1, 1.5, color, 2)
            cv2.putText(img, f"POSITION: {lokasi} | ACCURACY: {hand_confidence*100:.0f}%", (25, 80), 1, 1.0, (255, 255, 0), 1)
            
            hand_info = f"HAND: {locked_hand_label} | {gesture_name}"
            cv2.putText(img, hand_info, (25, 105), 1, 0.9, (200, 200, 200), 1)
            
            if selected_window:
                name = selected_window.title[:25] + ".."
                cv2.putText(img, f"LOCKED: {name}", (25, 130), 1, 0.9, (255, 255, 255), 1)
            
            mp_draw.draw_landmarks(img, hand_lms, mp_hands.HAND_CONNECTIONS)

    cv2.imshow("FX Ecosystem", img)
    if cv2.waitKey(1) & 0xFF == ord('q'): break

cap.release()
cv2.destroyAllWindows()
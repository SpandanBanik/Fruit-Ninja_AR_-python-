import cv2
import mediapipe as mp
import numpy as np
import time
import math
import random
import pygame
import os

pygame.mixer.init()
pygame.mixer.set_num_channels(16)

def load_sound(name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name)
    if os.path.exists(path):
        return pygame.mixer.Sound(path)
    return None

slice_sound = load_sound("slice.wav")
miss_sound  = load_sound("miss.wav")

mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.8,
    min_tracking_confidence=0.7
)

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
cap.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

ret, frame = cap.read()
H, W = frame.shape[:2]

FRUITS = [
    {"name": "watermelon", "color": (34, 139, 34),   "split": (0, 80, 0),     "r": 45},
    {"name": "orange",     "color": (0, 140, 255),   "split": (0, 100, 200),  "r": 38},
    {"name": "apple",      "color": (0, 0, 200),     "split": (0, 0, 150),    "r": 35},
    {"name": "lemon",      "color": (0, 220, 220),   "split": (0, 160, 160),  "r": 30},
    {"name": "grape",      "color": (180, 0, 180),   "split": (120, 0, 120),  "r": 28},
]

BOMB_COLOR       = (30, 30, 30)
BOMB_FUSE_COLOR  = (0, 165, 255)

class Fruit:
    def __init__(self):
        cfg        = random.choice(FRUITS)
        self.color = cfg["color"]
        self.split = cfg["split"]
        self.r     = cfg["r"]
        self.x     = random.randint(self.r + 60, W - self.r - 60)
        self.y     = H + self.r
        speed      = random.uniform(14, 20)
        angle      = random.uniform(-0.4, 0.4)
        self.vx    = speed * math.sin(angle)
        self.vy    = -speed
        self.gravity  = 0.45
        self.alive    = True
        self.sliced   = False
        self.slice_t  = 0
        self.rot      = random.uniform(0, 360)
        self.rot_spd  = random.uniform(-4, 4)
        self.h1x = self.h1y = self.h2x = self.h2y = 0
        self.h1vx = self.h1vy = self.h2vx = self.h2vy = 0

    def update(self):
        if self.sliced:
            self.h1x += self.h1vx; self.h1y += self.h1vy; self.h1vy += self.gravity
            self.h2x += self.h2vx; self.h2y += self.h2vy; self.h2vy += self.gravity
            if self.h1y > H + 60 and self.h2y > H + 60:
                self.alive = False
        else:
            self.x  += self.vx
            self.y  += self.vy
            self.vy += self.gravity
            self.rot += self.rot_spd
            if self.y > H + self.r + 10:
                self.alive = False

    def do_slice(self):
        self.sliced  = True
        self.slice_t = time.time()
        self.h1x = self.h2x = self.x
        self.h1y = self.h2y = self.y
        self.h1vx = self.vx - 4;  self.h1vy = self.vy - 3
        self.h2vx = self.vx + 4;  self.h2vy = self.vy - 3

    def draw(self, frame):
        if self.sliced:
            for hx, hy in [(self.h1x, self.h1y), (self.h2x, self.h2y)]:
                hx, hy = int(hx), int(hy)
                cv2.circle(frame, (hx, hy), self.r, self.split, -1)
                cv2.circle(frame, (hx, hy), self.r, (255,255,255), 1)
        else:
            ix, iy = int(self.x), int(self.y)
            cv2.circle(frame, (ix, iy), self.r, self.color, -1)
            cv2.circle(frame, (ix, iy), self.r, (255,255,255), 2)
            sx = ix - self.r//3; sy = iy - self.r//3
            cv2.circle(frame, (sx, sy), self.r//5, (255,255,255), -1)

class Bomb:
    def __init__(self):
        self.x  = random.randint(60, W - 60)
        self.y  = H + 40
        speed   = random.uniform(12, 17)
        angle   = random.uniform(-0.3, 0.3)
        self.vx = speed * math.sin(angle)
        self.vy = -speed
        self.gravity = 0.45
        self.r  = 38
        self.alive = True

    def update(self):
        self.x  += self.vx
        self.y  += self.vy
        self.vy += self.gravity
        if self.y > H + self.r + 10:
            self.alive = False

    def draw(self, frame):
        ix, iy = int(self.x), int(self.y)
        cv2.circle(frame, (ix, iy), self.r, BOMB_COLOR, -1)
        cv2.circle(frame, (ix, iy), self.r, (80,80,80), 2)
        cv2.line(frame, (ix, iy - self.r), (ix + 8, iy - self.r - 16), BOMB_FUSE_COLOR, 3)
        cv2.circle(frame, (ix + 9, iy - self.r - 18), 4, (0, 200, 255), -1)
        cv2.putText(frame, "BOMB", (ix - 22, iy + 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255,255,255), 1)

TRAIL_LEN = 18
trail     = []

def draw_trail(frame):
    for i in range(1, len(trail)):
        alpha = i / len(trail)
        thickness = max(1, int(alpha * 8))
        color = (int(255*alpha), int(255*alpha), 255)
        cv2.line(frame, trail[i-1], trail[i], color, thickness)

def check_slice(obj):
    if len(trail) < 2:
        return False
    for i in range(1, len(trail)):
        p1, p2 = trail[i-1], trail[i]
        dx, dy = p2[0]-p1[0], p2[1]-p1[1]
        if dx == 0 and dy == 0:
            continue
        t = max(0, min(1, ((obj.x-p1[0])*dx + (obj.y-p1[1])*dy) / (dx*dx+dy*dy)))
        cx = p1[0] + t*dx; cy = p1[1] + t*dy
        if math.hypot(obj.x - cx, obj.y - cy) < obj.r + 6:
            return True
    return False

class Splash:
    def __init__(self, x, y, color):
        self.parts = []
        for _ in range(12):
            angle = random.uniform(0, 2*math.pi)
            spd   = random.uniform(3, 9)
            self.parts.append({
                "x": float(x), "y": float(y),
                "vx": math.cos(angle)*spd, "vy": math.sin(angle)*spd,
                "life": 1.0
            })
        self.color = color
        self.alive = True

    def update(self):
        for p in self.parts:
            p["x"] += p["vx"]; p["y"] += p["vy"]
            p["vy"] += 0.3
            p["life"] -= 0.06
        self.parts = [p for p in self.parts if p["life"] > 0]
        if not self.parts:
            self.alive = False

    def draw(self, frame):
        for p in self.parts:
            cv2.circle(frame, (int(p["x"]), int(p["y"])), 4, self.color, -1)

class Popup:
    def __init__(self, x, y, text, color):
        self.x, self.y = x, y
        self.text  = text
        self.color = color
        self.life  = 1.0
        self.alive = True

    def update(self):
        self.y   -= 1.5
        self.life -= 0.03
        if self.life <= 0:
            self.alive = False

    def draw(self, frame):
        alpha = max(0, self.life)
        col   = tuple(int(c * alpha) for c in self.color)
        cv2.putText(frame, self.text, (int(self.x)-20, int(self.y)),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, col, 2)

score        = 0
lives        = 5
level        = 1
fruits       = []
bombs        = []
splashes     = []
popups       = []
game_over    = False
spawn_timer  = 0
spawn_rate   = 90   
frame_count  = 0
combo        = 0
combo_timer  = 0

print("Fruit Ninja | Slash fruits with your index finger | Avoid BOMBS | Q to quit")

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    frame = cv2.flip(frame, 1)
    h, w  = frame.shape[:2]

    overlay = np.zeros_like(frame)
    cv2.addWeighted(frame, 0.75, overlay, 0.25, 0, frame)

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    rgb.flags.writeable = False
    results = hands.process(rgb)
    rgb.flags.writeable = True

    finger_pos = None

    if results.multi_hand_landmarks and not game_over:
        lm  = results.multi_hand_landmarks[0].landmark
        tip = lm[8]
        finger_pos = (int(tip.x * w), int(tip.y * h))
        trail.append(finger_pos)
        if len(trail) > TRAIL_LEN:
            trail.pop(0)

        for fruit in fruits:
            if not fruit.sliced and check_slice(fruit):
                fruit.do_slice()
                score += 1
                combo += 1
                combo_timer = 45
                splashes.append(Splash(fruit.x, fruit.y, fruit.split))
                popups.append(Popup(fruit.x, fruit.y, f"+1", (100, 255, 100)))
                if combo >= 3:
                    bonus = combo - 2
                    score += bonus
                    popups.append(Popup(fruit.x, fruit.y - 40,
                                        f"COMBO x{combo}! +{bonus}", (0, 220, 255)))
                if slice_sound:
                    slice_sound.play()

        for bomb in bombs:
            if check_slice(bomb):
                bomb.alive = False
                lives -= 1
                combo  = 0
                popups.append(Popup(bomb.x, bomb.y, "BOOM! -1 life", (0, 0, 255)))
                if miss_sound:
                    miss_sound.play()
                flash = np.full_like(frame, (0, 0, 180))
                cv2.addWeighted(frame, 0.6, flash, 0.4, 0, frame)
    else:
        trail.clear()

    if not game_over:
        frame_count += 1
        combo_timer  = max(0, combo_timer - 1)
        if combo_timer == 0:
            combo = 0

        spawn_timer += 1
        spawn_rate   = max(30, 90 - level * 8)
        if spawn_timer >= spawn_rate:
            spawn_timer = 0
            count = random.randint(1, min(3, level))
            for _ in range(count):
                fruits.append(Fruit())
            if random.random() < 0.15 + level * 0.03:
                bombs.append(Bomb())

        level = 1 + score // 10

        for fruit in fruits:
            if not fruit.sliced and fruit.y > H + fruit.r + 5 and fruit.alive:
                lives -= 1
                fruit.alive = False
                combo = 0
                popups.append(Popup(fruit.x, H - 60, "MISSED!", (0, 100, 255)))

        if lives <= 0:
            game_over = True

        fruits   = [f for f in fruits  if f.alive]
        bombs    = [b for b in bombs   if b.alive]
        splashes = [s for s in splashes if s.alive]
        popups   = [p for p in popups  if p.alive]

        for f in fruits:   f.update(); f.draw(frame)
        for b in bombs:    b.update(); b.draw(frame)
        for s in splashes: s.update(); s.draw(frame)
        for p in popups:   p.update(); p.draw(frame)

        draw_trail(frame)

        cv2.putText(frame, f"Score: {score}", (10, 45),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
        cv2.putText(frame, f"Level: {level}", (10, 85),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 1)
        for i in range(5):
            color = (0, 60, 255) if i < lives else (60, 60, 60)
            cv2.putText(frame, "O", (w - 50 - i*36, 45),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, color, 2)
        if combo >= 3:
            cv2.putText(frame, f"COMBO x{combo}!", (w//2 - 80, 50),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 220, 255), 2)

    else:
        cv2.rectangle(frame, (w//2-220, h//2-120), (w//2+220, h//2+100), (20,20,20), -1)
        cv2.rectangle(frame, (w//2-220, h//2-120), (w//2+220, h//2+100), (0,200,100), 2)
        cv2.putText(frame, "GAME OVER", (w//2-140, h//2-60),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 80, 255), 3)
        cv2.putText(frame, f"Final Score: {score}", (w//2-110, h//2),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255,255,255), 2)
        cv2.putText(frame, "Press R to restart  |  Q to quit", (w//2-175, h//2+60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (180,180,180), 1)

    cv2.imshow("Fruit Ninja - Hand Edition", frame)

    key = cv2.waitKey(1) & 0xFF
    if key in (ord('q'), ord('Q'), 27):
        break
    if key in (ord('r'), ord('R')) and game_over:
        score = 0; lives = 5; level = 1
        fruits.clear(); bombs.clear(); splashes.clear()
        popups.clear(); trail.clear()
        game_over = False; frame_count = 0

cap.release()
cv2.destroyAllWindows()
hands.close()
pygame.mixer.quit()
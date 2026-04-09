import pygame
import sys
import random
from math import hypot, atan2, cos, sin
from pathlib import Path

# --- Налаштування ---
ASSETS = Path(__file__).parent / "images"

FPS = 60
PLAYER_SPEED = 4.0
BALL_FRICTION = 0.99
BALL_MAX_SPEED = 12
ROUND_TIME = 60
ROUNDS = 2
KICK_COOLDOWN = 0.5
START_DELAY = 2.0

WHITE = (255, 255, 255)
GREEN = (34, 139, 34)

GAME_SETTINGS = {
    "sound": True,
    "pvp": False 
}

def load_image(name, scale=None):
    img = pygame.image.load(str(ASSETS / name)).convert_alpha()
    if scale:
        img = pygame.transform.smoothscale(img, scale)
    return img

def get_field_limits(width, height):
    field_center_y = height / 2
    return {
        "left": width * 0.14,
        "right": width * 0.86,
        "top": height * 0.25,
        "bottom": height * 0.85,
        "goal_top": field_center_y - 105,   
        "goal_bottom": field_center_y + 105 
    }

# --- КЛАС: Анімація снігу ---
class Snow:
    def __init__(self, width, height, num_flakes=150):
        self.width = width
        self.height = height
        self.flakes = []
        for _ in range(num_flakes):
            x = random.randint(0, width)
            y = random.randint(0, height)
            speed = random.uniform(1.0, 3.0)
            size = random.randint(1, 3)
            wind = random.uniform(-0.5, 0.5)
            self.flakes.append([x, y, speed, size, wind])
            
    def update_and_draw(self, screen):
        for flake in self.flakes:
            flake[1] += flake[2] 
            flake[0] += flake[4] 
            
            if flake[1] > self.height:
                flake[1] = -10
                flake[0] = random.randint(0, self.width)
                
            pygame.draw.circle(screen, (255, 255, 255, 200), (int(flake[0]), int(flake[1])), flake[3])


# --- Класи об'єктів ---
class Ball:
    def __init__(self, width, height):
        self.image = load_image("ball.png", (36, 36))
        self.rect = self.image.get_rect(center=(width // 2, height // 2))
        self.x = float(width // 2)
        self.y = float(height // 2)
        self.vx = 0.0
        self.vy = 0.0
        self.width, self.height = width, height
        self.last_kick_time = 0.0
        self.radius = 18
        
        self.shadow = pygame.Surface((30, 10), pygame.SRCALPHA)
        pygame.draw.ellipse(self.shadow, (0, 0, 0, 100), (0, 0, 30, 10))

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vx *= BALL_FRICTION
        self.vy *= BALL_FRICTION

        speed = hypot(self.vx, self.vy)
        if speed > BALL_MAX_SPEED:
            scale = BALL_MAX_SPEED / speed
            self.vx *= scale
            self.vy *= scale

        limits = get_field_limits(self.width, self.height)
        is_in_goal_y = limits["goal_top"] < self.y < limits["goal_bottom"]

        if self.y - self.radius < limits["top"]:
            self.y = limits["top"] + self.radius
            self.vy *= -0.7
        elif self.y + self.radius > limits["bottom"]:
            self.y = limits["bottom"] - self.radius
            self.vy *= -0.7

        if self.x - self.radius < limits["left"]:
            if not is_in_goal_y:
                self.x = limits["left"] + self.radius
                self.vx *= -0.7
            else:
                if self.x < limits["left"] - 40:
                    self.vx = 0
                    self.x = limits["left"] - 40

        elif self.x + self.radius > limits["right"]:
            if not is_in_goal_y:
                self.x = limits["right"] - self.radius
                self.vx *= -0.7
            else:
                if self.x > limits["right"] + 40:
                    self.vx = 0
                    self.x = limits["right"] + 40

        self.rect.centerx = int(self.x)
        self.rect.centery = int(self.y)

    def draw(self, surf):
        surf.blit(self.shadow, (self.rect.centerx - 15, self.rect.bottom - 8))
        surf.blit(self.image, self.rect)

    def kick(self, ox, oy, power=8):
        current_time = pygame.time.get_ticks() / 1000.0
        if current_time - self.last_kick_time > KICK_COOLDOWN:
            angle = atan2(oy - self.y, ox - self.x)
            self.vx, self.vy = cos(angle) * power, sin(angle) * power
            self.last_kick_time = current_time

class Player:
    def __init__(self, x, y, img_name, team_id, role, width, height, control_type=None):
        self.start_x = float(x)
        self.start_y = float(y)
        self.x = self.start_x
        self.y = self.start_y
        
        self.image = load_image(img_name, (48, 48))
        self.rect = self.image.get_rect(center=(int(x), int(y)))
        self.team_id = team_id
        self.role = role
        self.control_type = control_type 
        self.width, self.height = width, height
        self.last_kick_time = 0.0
        self.radius = 20
        self.zone = "upper" if y < height // 2 else "lower"
        
        self.shadow = pygame.Surface((40, 14), pygame.SRCALPHA)
        pygame.draw.ellipse(self.shadow, (0, 0, 0, 120), (0, 0, 40, 14))
        
        # Налаштування витривалості (Спринт)
        self.max_stamina = 100.0
        self.stamina = self.max_stamina
        
        if self.control_type:
            self.speed = PLAYER_SPEED 
            self.kick_power = 12
        else:
            if self.role == "goalkeeper":
                self.speed = 2.5 
            else:
                self.speed = 3.0
            self.kick_power = 10

    def reset_position(self):
        self.x = self.start_x
        self.y = self.start_y
        self.rect.center = (int(self.x), int(self.y))
        self.stamina = self.max_stamina # Відновлюємо сили після голу

    def update(self, keys, ball, paused, elapsed_time):
        if paused: return
        current_time = pygame.time.get_ticks() / 1000.0
        kick_radius = 45 
        dist_to_ball = hypot(self.x - ball.x, self.y - ball.y)
        
        limits = get_field_limits(self.width, self.height)

        if self.control_type:
            dx = dy = 0
            kick_pressed = False
            sprint_pressed = False
            
            if self.control_type == "wasd":
                dx = keys[pygame.K_d] - keys[pygame.K_a]
                dy = keys[pygame.K_s] - keys[pygame.K_w]
                kick_pressed = keys[pygame.K_SPACE]
                sprint_pressed = keys[pygame.K_LSHIFT]
            elif self.control_type == "arrows":
                dx = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
                dy = keys[pygame.K_DOWN] - keys[pygame.K_UP]
                kick_pressed = keys[pygame.K_RETURN] or keys[pygame.K_RCTRL]
                sprint_pressed = keys[pygame.K_RSHIFT]

            # Логіка спринту
            current_speed = self.speed
            is_moving = (dx != 0 or dy != 0)
            
            if sprint_pressed and is_moving and self.stamina > 0:
                current_speed = self.speed * 1.6 # Прискорення на 60%
                self.stamina = max(0.0, self.stamina - 1.0) # Витрата сил
            else:
                self.stamina = min(self.max_stamina, self.stamina + 0.5) # Відновлення

            if is_moving:
                dist = hypot(dx, dy)
                self.x += (current_speed * dx / dist)
                self.y += (current_speed * dy / dist)

            if kick_pressed and dist_to_ball < kick_radius and current_time - self.last_kick_time > KICK_COOLDOWN:
                if dx == 0 and dy == 0:
                    kick_x = limits["right"] if self.team_id == 0 else limits["left"]
                    kick_y = self.height // 2
                else:
                    kick_x = self.x + dx * 200
                    kick_y = self.y + dy * 200
                ball.kick(kick_x, kick_y, power=self.kick_power)
                self.last_kick_time = current_time

        elif elapsed_time >= START_DELAY:
            actual_role = self.role
            
            if actual_role == "goalkeeper":
                target_y = max(limits["goal_top"] + 15, min(ball.y, limits["goal_bottom"] - 15))
                
                if abs(target_y - self.y) > self.speed:
                    self.y += self.speed if target_y > self.y else -self.speed
                else:
                    self.y = target_y

                center_y = self.height / 2
                slant_offset = 40 
                y_ratio = (self.y - center_y) / (limits["goal_bottom"] - center_y)

                if self.team_id == 0: 
                    self.x = self.start_x - (y_ratio * slant_offset)
                else: 
                    self.x = self.start_x + (y_ratio * slant_offset)

            else:
                target_x, target_y = self.start_x, self.start_y
                if actual_role == "defender":
                    is_my_half = (ball.x < self.width // 2 + 100) if self.team_id == 0 else (ball.x > self.width // 2 - 100)
                    is_my_zone = (ball.y < self.height // 2 + 50) if self.zone == "upper" else (ball.y >= self.height // 2 - 50)
                    if is_my_half and is_my_zone:
                        target_x, target_y = ball.x, ball.y 
                elif actual_role == "attacker":
                    target_x, target_y = ball.x + ball.vx * 0.5, ball.y + ball.vy * 0.5 

                dist_to_target = hypot(target_x - self.x, target_y - self.y)
                if dist_to_target > 0:
                    angle = atan2(target_y - self.y, target_x - self.x)
                    move_speed = min(self.speed, dist_to_target)
                    self.x += cos(angle) * move_speed
                    self.y += sin(angle) * move_speed

            if dist_to_ball < kick_radius and current_time - self.last_kick_time > KICK_COOLDOWN and current_time - ball.last_kick_time > 0.2:
                is_near_wall = (ball.x < limits["left"] + 50 or ball.x > limits["right"] - 50 or ball.y < limits["top"] + 50 or ball.y > limits["bottom"] - 50)
                
                if is_near_wall:
                    ball.kick(self.width // 2, self.height // 2, power=10) 
                else:
                    enemy_goal_x = limits["right"] if self.team_id == 0 else limits["left"]
                    ball.kick(enemy_goal_x, self.height // 2, power=self.kick_power)
                    
                self.last_kick_time = current_time

        if dist_to_ball < self.radius + ball.radius:
            angle = atan2(ball.y - self.y, ball.x - self.x)
            overlap = (self.radius + ball.radius) - dist_to_ball
            ball.x += cos(angle) * overlap * 0.5
            ball.y += sin(angle) * overlap * 0.5
            
            if self.role != "goalkeeper": 
                self.x -= cos(angle) * overlap * 0.5
                self.y -= cos(angle) * overlap * 0.5
                
            ball.vx += cos(angle) * 1.5
            ball.vy += sin(angle) * 1.5

        if self.role != "goalkeeper":
            self.x = max(limits["left"] + self.radius, min(self.x, limits["right"] - self.radius))
            self.y = max(limits["top"] + self.radius, min(self.y, limits["bottom"] - self.radius))

        self.rect.centerx = int(self.x)
        self.rect.centery = int(self.y)

    def draw(self, surf):
        surf.blit(self.shadow, (self.rect.centerx - 20, self.rect.bottom - 10))
        surf.blit(self.image, self.rect)
        
        # Малюємо смужку витривалості (ТІЛЬКИ для живих гравців)
        if self.control_type and self.stamina < self.max_stamina:
            bar_w = 40
            bar_h = 6
            bar_x = self.rect.centerx - bar_w // 2
            bar_y = self.rect.top - 12
            
            pygame.draw.rect(surf, (50, 50, 50), (bar_x, bar_y, bar_w, bar_h)) # Фон
            
            # Колір змінюється залежно від кількості сил
            if self.stamina > 50: color = (50, 200, 50)     # Зелений
            elif self.stamina > 20: color = (200, 200, 50)  # Жовтий
            else: color = (200, 50, 50)                     # Червоний
                
            current_w = int((self.stamina / self.max_stamina) * bar_w)
            if current_w > 0:
                pygame.draw.rect(surf, color, (bar_x, bar_y, current_w, bar_h))
                
            pygame.draw.rect(surf, (255, 255, 255), (bar_x, bar_y, bar_w, bar_h), 1) # Рамка


# --- Елементи Інтерфейсу ---
class MenuButton:
    def __init__(self, text, y_pos, action):
        self.text = text
        self.y_pos = y_pos
        self.action = action
        self.font = pygame.font.SysFont("Arial", 45, bold=True)
        self.rect = pygame.Rect(0, 0, 500, 70)
        
    def draw(self, screen, width, is_hover):
        self.rect.center = (width // 2, self.y_pos)
        color = (255, 215, 0) if is_hover else (255, 255, 255)
        bg_color = (40, 60, 40) if is_hover else (20, 40, 20)
        
        pygame.draw.rect(screen, bg_color, self.rect, border_radius=15)
        pygame.draw.rect(screen, color, self.rect, 3, border_radius=15)
        
        txt_surf = self.font.render(self.text, True, color)
        screen.blit(txt_surf, (self.rect.centerx - txt_surf.get_width() // 2, 
                               self.rect.centery - txt_surf.get_height() // 2))

def draw_ui(screen, score_a, score_b, round_num, time_left, width):
    font = pygame.font.SysFont("Arial", 36, bold=True)
    text = font.render(f"Команда А  {score_a} : {score_b}  Команда Б", True, WHITE)
    screen.blit(text, (width // 2 - text.get_width() // 2, 10))
    
    rtext = font.render(f"Раунд {round_num}/{ROUNDS}", True, WHITE)
    screen.blit(rtext, (20, 10))
    
    ttext = font.render(f"Час: {int(time_left)}с", True, WHITE)
    screen.blit(ttext, (width - 150, 10))

def draw_pause(screen, width, height):
    font = pygame.font.SysFont("Arial", 80, bold=True)
    small_font = pygame.font.SysFont("Arial", 40)
    
    overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 150))
    screen.blit(overlay, (0, 0))
    
    text = font.render("ПАУЗА", True, WHITE)
    resume = small_font.render("ESC - Продовжити", True, WHITE)
    to_menu = small_font.render("M - В головне меню", True, WHITE)
    
    screen.blit(text, (width//2 - text.get_width()//2, height//2 - 100))
    screen.blit(resume, (width//2 - resume.get_width()//2, height//2))
    screen.blit(to_menu, (width//2 - to_menu.get_width()//2, height//2 + 60))

def check_goal(ball, width, height):
    limits = get_field_limits(width, height)
    is_in_goal_y = limits["goal_top"] < ball.y < limits["goal_bottom"]
    
    if is_in_goal_y:
        if ball.x < limits["left"] - 10: return 'b'
        if ball.x > limits["right"] + 10: return 'a'
    return None

# --- Екрани меню ---
def main_menu(screen, width, height):
    buttons = [
        MenuButton("ПОЧАТИ ГРУ", height // 2 - 50, "play"),
        MenuButton("НАЛАШТУВАННЯ", height // 2 + 50, "settings"),
        MenuButton("ВИХІД", height // 2 + 150, "quit")
    ]
    title_font = pygame.font.SysFont("Arial", 120, bold=True)
    menu_snow = Snow(width, height, 100)
    
    while True:
        screen.fill((15, 40, 25)) 
        menu_snow.update_and_draw(screen)
        
        title = title_font.render("V-GOAL", True, WHITE)
        title_shadow = title_font.render("V-GOAL", True, (0, 0, 0))
        screen.blit(title_shadow, (width // 2 - title.get_width() // 2 + 5, height // 4 + 5))
        screen.blit(title, (width // 2 - title.get_width() // 2, height // 4))
        
        mx, my = pygame.mouse.get_pos()
        for btn in buttons:
            btn.draw(screen, width, btn.rect.collidepoint(mx, my))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for btn in buttons:
                    if btn.rect.collidepoint(mx, my):
                        if btn.action == "quit": pygame.quit(); sys.exit()
                        return btn.action
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                pygame.quit(); sys.exit()

        pygame.display.flip()
        pygame.time.Clock().tick(30)

def settings_screen(screen, width, height):
    global GAME_SETTINGS
    title_font = pygame.font.SysFont("Arial", 70, bold=True)
    
    while True:
        screen.fill((20, 40, 50)) 
        
        title = title_font.render("НАЛАШТУВАННЯ", True, WHITE)
        screen.blit(title, (width//2 - title.get_width()//2, height//6))

        mode_txt = "Режим: ГРА З ДРУГОМ (PvP)" if GAME_SETTINGS["pvp"] else "Режим: 1 ГРАВЕЦЬ (PvE)"
        snd_txt = "Звук: УВІМК" if GAME_SETTINGS["sound"] else "Звук: ВИМК"
        
        buttons = [
            MenuButton(mode_txt, height // 2 - 40, "toggle_mode"),
            MenuButton(snd_txt, height // 2 + 60, "toggle_sound"),
            MenuButton("НАЗАД", height // 2 + 180, "back")
        ]
        for b in buttons: b.rect.width = 650 

        mx, my = pygame.mouse.get_pos()
        for btn in buttons:
            btn.draw(screen, width, btn.rect.collidepoint(mx, my))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for btn in buttons:
                    if btn.rect.collidepoint(mx, my):
                        if btn.action == "toggle_mode":
                            GAME_SETTINGS["pvp"] = not GAME_SETTINGS["pvp"]
                        elif btn.action == "toggle_sound":
                            GAME_SETTINGS["sound"] = not GAME_SETTINGS["sound"]
                        elif btn.action == "back":
                            return

        pygame.display.flip()
        pygame.time.Clock().tick(30)

def result_screen(screen, score_a, score_b, width, height):
    font_big = pygame.font.SysFont("Arial", 100, bold=True)
    font_small = pygame.font.SysFont("Arial", 40)
    
    if score_a > score_b: res_text, color = "ПЕРЕМОГА КОМАНДИ А!", (50, 200, 50)
    elif score_a < score_b: res_text, color = "ПЕРЕМОГА КОМАНДИ Б!", (200, 50, 50)
    else: res_text, color = "НІЧИЯ!", (200, 200, 50)
    
    while True:
        screen.fill((30, 30, 30))
        t1 = font_big.render(res_text, True, color)
        t2 = font_small.render("Натисни ENTER, щоб зіграти ще раз", True, WHITE)
        t3 = font_small.render("Натисни ESC, щоб вийти", True, WHITE)

        screen.blit(t1, (width//2 - t1.get_width()//2, height//3))
        screen.blit(t2, (width//2 - t2.get_width()//2, height//2 + 50))
        screen.blit(t3, (width//2 - t3.get_width()//2, height//2 + 120))

        for event in pygame.event.get():
            if event.type == pygame.QUIT: pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN: return True
                if event.key == pygame.K_ESCAPE: return False

        pygame.display.flip()
        pygame.time.Clock().tick(30)


# --- ОСНОВНИЙ ЦИКЛ ГРИ ---
def main_game(screen, width, height):
    clock = pygame.time.Clock()
    
    try:
        field = load_image("winter_field.jpg", (width, height))
    except Exception as e:
        field = pygame.Surface((width, height))
        field.fill(GREEN)

    limits = get_field_limits(width, height)
    field_center_y = height / 2

    positions_a = [
        (limits["left"] + 25, field_center_y, "goalkeeper"), 
        (limits["left"] + 200, limits["top"] + 100, "defender"), 
        (limits["left"] + 200, limits["bottom"] - 100, "defender"), 
        (limits["left"] + 350, field_center_y, "attacker")
    ]
    positions_b = [
        (limits["right"] - 25, field_center_y, "goalkeeper"), 
        (limits["right"] - 200, limits["top"] + 100, "defender"), 
        (limits["right"] - 200, limits["bottom"] - 100, "defender"), 
        (limits["right"] - 350, field_center_y, "attacker")
    ]

    is_pvp = GAME_SETTINGS["pvp"]
    
    players = []
    for i, (x, y, role) in enumerate(positions_a):
        ctrl = "wasd" if role == "attacker" else None
        players.append(Player(x, y, f"player_a_{i+1}.png", 0, role, width, height, control_type=ctrl))
    
    for i, (x, y, role) in enumerate(positions_b):
        ctrl = "arrows" if (is_pvp and role == "attacker") else None
        players.append(Player(x, y, f"player_b_{i+1}.png", 1, role, width, height, control_type=ctrl))

    ball = Ball(width, height)
    game_snow = Snow(width, height, 150)
    
    score_a, score_b = 0, 0
    round_num = 1
    round_start_time = pygame.time.get_ticks()
    goal_pause = 0
    paused = False

    while True:
        dt = clock.tick(FPS) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT: pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE: paused = not paused
                if paused and event.key == pygame.K_m: return None, None

        keys = pygame.key.get_pressed()

        if paused:
            screen.blit(field, (0, 0))
            for p in players: p.draw(screen)
            ball.draw(screen)
            game_snow.update_and_draw(screen)
            
            elapsed = (pygame.time.get_ticks() - round_start_time) / 1000.0
            time_left = max(0, ROUND_TIME - elapsed)
            draw_ui(screen, score_a, score_b, round_num, time_left, width)
            draw_pause(screen, width, height)
            pygame.display.flip()
            continue

        elapsed = (pygame.time.get_ticks() - round_start_time) / 1000.0

        if goal_pause > 0:
            goal_pause -= dt
        else:
            for p in players:
                p.update(keys, ball, paused, elapsed)
            ball.update()

            goal = check_goal(ball, width, height)
            if goal:
                if goal == 'a': score_a += 1
                else: score_b += 1
                goal_pause = 1.0
                ball.x, ball.y, ball.vx, ball.vy = float(width//2), float(height//2), 0, 0
                for p in players: p.reset_position()
                round_start_time = pygame.time.get_ticks()

        time_left = max(0, ROUND_TIME - elapsed)
        if time_left <= 0:
            round_num += 1
            if round_num > ROUNDS: return score_a, score_b
            round_start_time = pygame.time.get_ticks()
            ball.x, ball.y, ball.vx, ball.vy = float(width//2), float(height//2), 0, 0
            for p in players: p.reset_position()

        screen.blit(field, (0, 0))
        for p in players: p.draw(screen)
        ball.draw(screen)
        game_snow.update_and_draw(screen)
        
        draw_ui(screen, score_a, score_b, round_num, time_left, width)
        pygame.display.flip()

def main():
    pygame.init()
    info = pygame.display.Info() 
    width, height = info.current_w, info.current_h
    screen = pygame.display.set_mode((width, height), pygame.NOFRAME)  
    pygame.display.set_caption("V-GOAL") 

    while True:
        action = main_menu(screen, width, height)
        
        if action == "settings":
            settings_screen(screen, width, height)
            continue
            
        elif action == "play":
            score_a, score_b = main_game(screen, width, height)
            if score_a is None: continue 
            if not result_screen(screen, score_a, score_b, width, height):
                break

if __name__ == "__main__":
    main()
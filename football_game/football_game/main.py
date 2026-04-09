import pygame
import sys
from math import hypot, atan2, cos, sin
from pathlib import Path

ASSETS = Path(__file__).parent / "images"

FPS = 60
PLAYER_SPEED = 4.0
BOT_SPEED = 3.0
BALL_FRICTION = 0.99
BALL_MAX_SPEED = 12
ROUND_TIME = 60
ROUNDS = 2
KICK_COOLDOWN = 0.5
START_DELAY = 2.0

WHITE = (255,255,255)
GREEN = (34,139,34)

def load_image(name, scale=None):
    img = pygame.image.load(str(ASSETS / name)).convert_alpha()
    if scale:
        img = pygame.transform.smoothscale(img, scale)
    return img

class Ball:
    def __init__(self, width, height):
        self.image = load_image("ball.png", (36,36))
        self.rect = self.image.get_rect(center=(width//2, height//2))
        self.vx = 0.0
        self.vy = 0.0
        self.width = width
        self.height = height
        self.last_kick_time = 0.0

    def update(self):
        self.rect.x += self.vx
        self.rect.y += self.vy
        self.vx *= BALL_FRICTION
        self.vy *= BALL_FRICTION

        speed = (self.vx**2 + self.vy**2)**0.5
        if speed > BALL_MAX_SPEED:
            scale = BALL_MAX_SPEED / speed
            self.vx *= scale
            self.vy *= scale

        # Границы поля (включая боковые)
        if self.rect.left < 40:
            self.rect.left = 40
            self.vx *= -0.6
        if self.rect.right > self.width - 40:
            self.rect.right = self.width - 40
            self.vx *= -0.6
        if self.rect.top < 40:
            self.rect.top = 40
            self.vy *= -0.6
        if self.rect.bottom > self.height - 40:
            self.rect.bottom = self.height - 40
            self.vy *= -0.6

    def draw(self, surf):
        surf.blit(self.image, self.rect)

    def kick(self, ox, oy, power=8):
        current_time = pygame.time.get_ticks() / 1000.0
        if current_time - self.last_kick_time > KICK_COOLDOWN:
            angle = atan2(oy - self.rect.centery, ox - self.rect.centerx)
            self.vx = cos(angle) * power
            self.vy = sin(angle) * power
            self.last_kick_time = current_time


class Player:
    def __init__(self, x, y, img_name, team_id, role, width, height, control=False):
        self.start_x = x
        self.start_y = y
        self.image = load_image(img_name, (48,48))
        self.rect = self.image.get_rect(center=(x,y))
        self.team_id = team_id
        self.role = role
        self.control = control
        self.speed = PLAYER_SPEED if control else BOT_SPEED
        self.width = width
        self.height = height
        self.last_kick_time = 0.0
        self.offset_y = 0
        if role == "defender":
            self.offset_y = -100 if y < height//2 else 100

    def reset_position(self):
        self.rect.center = (self.start_x, self.start_y)

    def update(self, keys, ball, paused, elapsed_time):
        if paused:
            return

        current_time = pygame.time.get_ticks() / 1000.0
        kick_radius = 30
        px, py = self.rect.center
        bx, by = ball.rect.center
        dist_to_ball = hypot(px - bx, py - by)

        if self.control:
            dx = dy = 0
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                dy = -1
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                dy = 1
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                dx = -1
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                dx = 1
            if dx != 0 or dy != 0:
                dist = (dx*dx + dy*dy)**0.5
                self.rect.x += int(self.speed * dx/dist)
                self.rect.y += int(self.speed * dy/dist)

            if keys[pygame.K_SPACE] and dist_to_ball < kick_radius and current_time - self.last_kick_time > KICK_COOLDOWN:
                if dx == 0 and dy == 0:
                    kick_x = self.width if self.team_id == 0 else 0
                    kick_y = self.height // 2
                else:
                    kick_x = px + dx * 200
                    kick_y = py + dy * 200
                ball.kick(kick_x, kick_y, power=12)
                self.last_kick_time = current_time

        else:
            if elapsed_time < START_DELAY:
                return

            if self.role == "goalkeeper":
                # Мягкое движение вдоль ворот
                target_x = self.start_x
                target_y = by
                max_move = 2.5
                dy = target_y - py
                if abs(dy) > max_move:
                    dy = max_move if dy > 0 else -max_move
                self.rect.y += dy
                self.rect.y = max(self.start_y - 100, min(self.rect.y, self.start_y + 100))

            elif self.role == "defender":
                if self.team_id == 0:
                    target_x = min(bx, self.start_x + 300)
                else:
                    target_x = max(bx, self.start_x - 300)
                target_y = by + self.offset_y
                target_y = max(40, min(target_y, self.height - 40))
                dist_to_target = hypot(target_x - px, target_y - py)
                if dist_to_target > 0:
                    angle = atan2(target_y - py, target_x - px)
                    self.rect.x += int(self.speed * cos(angle))
                    self.rect.y += int(self.speed * sin(angle))

            elif self.role == "attacker":
                target_x = bx
                target_y = by
                dist_to_target = hypot(target_x - px, target_y - py)
                if dist_to_target > 0:
                    angle = atan2(target_y - py, target_x - px)
                    self.rect.x += int(self.speed * cos(angle))
                    self.rect.y += int(self.speed * sin(angle))

            if dist_to_ball < kick_radius and current_time - self.last_kick_time > KICK_COOLDOWN and current_time - ball.last_kick_time > 0.2:
                if self.role == "attacker":
                    goalx = self.width - 30 if self.team_id == 0 else 30
                    goaly = self.height // 2
                    ball.kick(goalx, goaly, power=10)
                elif self.role in ("defender", "goalkeeper"):
                    kick_x = self.width // 2 + (300 if self.team_id == 0 else -300)
                    kick_y = self.height // 2
                    ball.kick(kick_x, kick_y, power=8)
                self.last_kick_time = current_time

        # Столкновение с мячом
        if dist_to_ball < 30:
            angle = atan2(by - py, bx - px)
            overlap = 30 - dist_to_ball
            ball.rect.x += cos(angle) * overlap / 2
            ball.rect.y += sin(angle) * overlap / 2
            self.rect.x -= int(cos(angle) * overlap / 2)
            self.rect.y -= int(sin(angle) * overlap / 2)
            ball.vx += cos(angle) * 4
            ball.vy += sin(angle) * 4

        if self.rect.left < 40: self.rect.left = 40
        if self.rect.right > self.width - 40: self.rect.right = self.width - 40
        if self.rect.top < 40: self.rect.top = 40
        if self.rect.bottom > self.height - 40: self.rect.bottom = self.height - 40

    def draw(self, surf):
        surf.blit(self.image, self.rect)


def draw_ui(screen, score_a, score_b, round_num, time_left, width):
    font = pygame.font.Font(None, 36)
    text = font.render(f"Твой счёт {score_a}  Соперник {score_b}", True, WHITE)
    screen.blit(text, (width//2 - text.get_width()//2, 6))
    rtext = font.render(f"Раунд {round_num}/{ROUNDS}", True, WHITE)
    screen.blit(rtext, (10, 6))
    ttext = font.render(f"Осталось {int(time_left)} с", True, WHITE)
    screen.blit(ttext, (width - 200, 6))


def draw_pause(screen, width, height):
    font = pygame.font.Font(None, 72)
    text = font.render("Пауза", True, WHITE)
    screen.blit(text, (width//2 - text.get_width()//2, height//2 - 36))
    small_font = pygame.font.Font(None, 36)
    resume = small_font.render("Нажми P чтобы продолжить", True, WHITE)
    screen.blit(resume, (width//2 - resume.get_width()//2, height//2 + 36))


def check_goal(ball, width, height):
    if ball.rect.left <= 10 and height//2 - 80 < ball.rect.centery < height//2 + 80:
        return 'b'
    if ball.rect.right >= width - 10 and height//2 - 80 < ball.rect.centery < height//2 + 80:
        return 'a'
    return None


def main_game(screen, width, height):
    clock = pygame.time.Clock()
    field = load_image("field.png", (width, height))
    goal_left = load_image("goal_left.png", (40,160))
    goal_right = load_image("goal_right.png", (40,160))

    positions_a = [
        (100, height//2, "goalkeeper"),
        (200, height//3, "defender"),
        (200, height//3*2, "defender"),
        (300, height//2, "attacker"),
    ]
    positions_b = [
        (width-100, height//2, "goalkeeper"),
        (width-200, height//3, "defender"),
        (width-200, height//3*2, "defender"),
        (width-300, height//2, "attacker"),
    ]

    players = []
    for i, (x, y, role) in enumerate(positions_a):
        control = (role == "attacker")
        players.append(Player(x, y, f"player_a_{i+1}.png", 0, role, width, height, control))
    for i, (x, y, role) in enumerate(positions_b):
        players.append(Player(x, y, f"player_b_{i+1}.png", 1, role, width, height))

    ball = Ball(width, height)
    score_a, score_b = 0, 0
    round_num = 1
    round_start_time = pygame.time.get_ticks()
    goal_pause = 0
    paused = False

    def reset_positions():
        ball.rect.center = (width//2, height//2)
        ball.vx = ball.vy = 0
        for p in players:
            p.reset_position()

    running = True
    while running:
        dt = clock.tick(FPS) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_p:
                    paused = not paused

        keys = pygame.key.get_pressed()

        if paused:
            screen.blit(field, (0,0))
            screen.blit(goal_left, (0, height//2 - 80))
            screen.blit(goal_right, (width - 40, height//2 - 80))
            for p in players:
                p.draw(screen)
            ball.draw(screen)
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
                if goal == 'a':
                    score_a += 1
                else:
                    score_b += 1
                reset_positions()
                goal_pause = 1.0
                round_start_time = pygame.time.get_ticks()

        time_left = max(0, ROUND_TIME - elapsed)
        if time_left <= 0:
            round_num += 1
            if round_num > ROUNDS:
                return score_a, score_b
            round_start_time = pygame.time.get_ticks()
            reset_positions()

        screen.blit(field, (0,0))
        screen.blit(goal_left, (0, height//2 - 80))
        screen.blit(goal_right, (width - 40, height//2 - 80))
        for p in players:
            p.draw(screen)
        ball.draw(screen)
        draw_ui(screen, score_a, score_b, round_num, time_left, width)
        pygame.display.flip()


def main_menu(screen, width, height):
    font_big = pygame.font.Font(None, 72)
    font_small = pygame.font.Font(None, 48)
    while True:
        screen.fill(GREEN)
        title = font_big.render("Футбольная игра", True, WHITE)
        start = font_small.render("Нажми ENTER чтобы начать", True, WHITE)
        quit_txt = font_small.render("Нажми ESC чтобы выйти", True, WHITE)

        screen.blit(title, (width//2 - title.get_width()//2, height//2 - 100))
        screen.blit(start, (width//2 - start.get_width()//2, height//2))
        screen.blit(quit_txt, (width//2 - quit_txt.get_width()//2, height//2 + 60))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    return
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()

        pygame.display.flip()
        pygame.time.Clock().tick(30)


def result_screen(screen, score_a, score_b, width, height):
    font_big = pygame.font.Font(None, 72)
    font_small = pygame.font.Font(None, 42)
    result = "Победа!" if score_a > score_b else "Поражение!" if score_a < score_b else "Ничья!"
    while True:
        screen.fill(GREEN)
        text1 = font_big.render(result, True, WHITE)
        text2 = font_small.render("R - сыграть заново", True, WHITE)
        text3 = font_small.render("Q - выйти", True, WHITE)

        screen.blit(text1, (width//2 - text1.get_width()//2, height//2 - 100))
        screen.blit(text2, (width//2 - text2.get_width()//2, height//2))
        screen.blit(text3, (width//2 - text3.get_width()//2, height//2 + 60))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    return True
                if event.key == pygame.K_q:
                    pygame.quit()
                    sys.exit()

        pygame.display.flip()
        pygame.time.Clock().tick(30)


def main():
    pygame.init()
    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    width, height = screen.get_size()
    pygame.display.set_caption("Simple Football")

    while True:
        main_menu(screen, width, height)
        score_a, score_b = main_game(screen, width, height)
        if not result_screen(screen, score_a, score_b, width, height):
            break


if __name__ == "__main__":
    main()

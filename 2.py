"""Болтик: маленький платформер.

Запуск:      pip install pygame
             python boltik.py
Управление:  стрелки или A/D, прыжок: пробел / W / стрелка вверх,
             R: заново, Esc: выход
"""
import sys
import pygame

TILE = 40
WIDTH, HEIGHT = 800, 480
FPS = 60
GRAVITY = 0.6
SPEED = 4.5
JUMP = -13.5

# # земля/платформа, B батарейка, E враг, ^ шипы, F финиш, P старт
LEVEL = [
    "................................................................................",
    "................................................................................",
    "................................................................................",
    "................................................................................",
    "...........................B.B..................................................",
    "..........................#####.....................B...........................",
    "..............BBB..................................###..........BB..............",
    ".............#####..............###...........B.................####............",
    "........B.............###.......................###........................F....",
    ".......###..............E..................##............#####............###...",
    "..P..............E...........^^......E................E.......^^....E...........",
    "#####################...##################...###################...#############",
]


def cell(col, row):
    return pygame.Rect(col * TILE, row * TILE, TILE, TILE)


class Game:
    def __init__(self):
        self.reset()

    def reset(self):
        self.walls, self.batteries, self.spikes, self.enemies = [], [], [], []
        self.goal = None
        for r, line in enumerate(LEVEL):
            for c, ch in enumerate(line):
                box = cell(c, r)
                if ch == "#":
                    self.walls.append(box)
                elif ch == "B":
                    self.batteries.append(box.inflate(-22, -14))
                elif ch == "^":
                    self.spikes.append(pygame.Rect(box.x + 4, box.y + 20, 32, 20))
                elif ch == "E":
                    self.enemies.append([pygame.Rect(box.x + 4, box.y + 12, 32, 28), -1.5])
                elif ch == "F":
                    self.goal = pygame.Rect(box.x + 8, box.y - TILE, 24, TILE * 2)
                elif ch == "P":
                    self.player = pygame.Rect(box.x, box.y, 28, 36)
        self.total = len(self.batteries)
        self.vy = 0.0
        self.on_ground = False
        self.lives = 3
        self.score = 0
        self.start = self.player.topleft
        self.state = "play"

    def hurt(self):
        self.lives -= 1
        if self.lives <= 0:
            self.state = "lose"
        self.player.topleft = self.start
        self.vy = 0

    def jump(self):
        if self.on_ground and self.state == "play":
            self.vy = JUMP
            self.on_ground = False

    def update(self, direction):
        if self.state != "play":
            return
        p = self.player

        # по горизонтали
        p.x += round(direction * SPEED)
        for w in self.walls:
            if p.colliderect(w):
                if direction > 0:
                    p.right = w.left
                elif direction < 0:
                    p.left = w.right
        p.x = max(0, min(p.x, len(LEVEL[0]) * TILE - p.width))

        # по вертикали
        self.vy = min(self.vy + GRAVITY, 14)
        p.y += int(self.vy)
        self.on_ground = False
        for w in self.walls:
            if p.colliderect(w):
                if self.vy > 0:
                    p.bottom = w.top
                    self.on_ground = True
                else:
                    p.top = w.bottom
                self.vy = 0
        # проверка опоры под ногами
        if not self.on_ground and self.vy >= 0:
            feet = p.move(0, 1)
            self.on_ground = any(feet.colliderect(w) for w in self.walls)

        for b in self.batteries[:]:
            if p.colliderect(b):
                self.batteries.remove(b)
                self.score += 1

        for enemy in self.enemies[:]:
            box, speed = enemy
            box.x += int(speed * 1.4)
            ahead = box.right + 1 if speed > 0 else box.left - 1
            no_floor = not any(w.collidepoint(ahead, box.bottom + 2) for w in self.walls)
            blocked = any(box.colliderect(w) for w in self.walls)
            if no_floor or blocked:
                enemy[1] = -speed
                box.x -= int(speed * 1.4)
            if p.colliderect(box):
                if self.vy > 0 and p.bottom - box.top < 18:
                    self.enemies.remove(enemy)  # прыгнули сверху
                    self.vy = JUMP * 0.6
                else:
                    self.hurt()
                    return

        if p.top > HEIGHT or any(p.colliderect(s) for s in self.spikes):
            self.hurt()
        elif self.goal and p.colliderect(self.goal):
            self.state = "win"

    def draw(self, screen, font, big):
        cam = max(0, min(self.player.centerx - WIDTH // 2, len(LEVEL[0]) * TILE - WIDTH))
        screen.fill((28, 32, 60))

        for w in self.walls:
            r = w.move(-cam, 0)
            pygame.draw.rect(screen, (90, 100, 125), r)
            pygame.draw.rect(screen, (60, 68, 90), r, 2)
            pygame.draw.circle(screen, (150, 160, 180), (r.x + 8, r.y + 8), 3)
        for b in self.batteries:
            r = b.move(-cam, 0)
            pygame.draw.rect(screen, (80, 230, 120), r, border_radius=3)
            pygame.draw.rect(screen, (220, 220, 220), (r.x + 5, r.y - 4, 8, 4))
        for s in self.spikes:
            x = s.x - cam
            for i in range(3):
                left = x + i * 11
                pygame.draw.polygon(screen, (230, 80, 80),
                                    [(left, s.bottom), (left + 5, s.top), (left + 10, s.bottom)])
        for box, _ in self.enemies:
            r = box.move(-cam, 0)
            pygame.draw.ellipse(screen, (180, 90, 220), r)
            pygame.draw.circle(screen, (255, 255, 255), (r.x + 10, r.y + 11), 5)
            pygame.draw.circle(screen, (255, 255, 255), (r.x + 22, r.y + 11), 5)

        g = self.goal.move(-cam, 0)
        pygame.draw.rect(screen, (200, 200, 200), (g.x, g.y, 5, g.height))
        pygame.draw.polygon(screen, (255, 200, 40),
                            [(g.x + 5, g.y), (g.x + 34, g.y + 13), (g.x + 5, g.y + 26)])

        p = self.player.move(-cam, 0)
        pygame.draw.rect(screen, (60, 190, 230), p, border_radius=7)
        pygame.draw.rect(screen, (20, 30, 50), (p.x + 4, p.y + 7, 20, 11), border_radius=4)
        pygame.draw.circle(screen, (255, 230, 90), (p.x + 10, p.y + 12), 3)
        pygame.draw.circle(screen, (255, 230, 90), (p.x + 18, p.y + 12), 3)
        pygame.draw.line(screen, (200, 200, 200), (p.centerx, p.y), (p.centerx, p.y - 8), 2)
        pygame.draw.circle(screen, (255, 90, 90), (p.centerx, p.y - 9), 4)

        hud = f"Батарейки: {self.score}/{self.total}   Жизни: {self.lives}"
        screen.blit(font.render(hud, True, (255, 255, 255)), (12, 10))

        if self.state != "play":
            title = "Победа!" if self.state == "win" else "Игра окончена"
            for text, fnt, dy in ((title, big, -20), ("R: сыграть ещё раз", font, 30)):
                img = fnt.render(text, True, (255, 255, 255))
                screen.blit(img, img.get_rect(center=(WIDTH // 2, HEIGHT // 2 + dy)))


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Болтик")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 24)
    big = pygame.font.SysFont("arial", 56, bold=True)
    game = Game()
    jump_keys = (pygame.K_SPACE, pygame.K_UP, pygame.K_w)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
                if event.key == pygame.K_r:
                    game.reset()
                if event.key in jump_keys:
                    game.jump()

        keys = pygame.key.get_pressed()
        right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        left = keys[pygame.K_LEFT] or keys[pygame.K_a]
        game.update(int(right) - int(left))
        game.draw(screen, font, big)
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()

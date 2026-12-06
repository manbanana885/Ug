# Write your code here :-)

import pygame
import random
import math
import sys

pygame.init()

# -------------------------
# GAME SETTINGS
# -------------------------

WIDTH, HEIGHT = 1100, 750
WORLD_W, WORLD_H = 2400, 1800
FPS = 60

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("CAVEMAN - Island Survival")

clock = pygame.time.Clock()

FONT = pygame.font.SysFont("arial", 20)
BIG_FONT = pygame.font.SysFont("arial", 34, bold=True)

# Colors
OCEAN = (40, 130, 175)
SAND = (210, 185, 120)
GRASS = (75, 135, 65)
DARK_GREEN = (45, 95, 45)
ROCK = (115, 115, 115)
WOOD = (130, 85, 40)
RED = (190, 55, 45)
WHITE = (245, 245, 235)
BLACK = (25, 25, 25)

# -------------------------
# CHARACTER NAMES
# -------------------------

NAMES = [
    "Grok", "Thag", "Grug", "Brak", "Krog",
    "Zug", "Mog", "Rok", "Grom", "Krag",
    "Drok", "Vorg", "Harg", "Borg", "Thok",
    "Grak", "Nok", "Kruk", "Gorn", "Brog",
    "Tark", "Drak", "Gub", "Tuk", "Bam",
    "Bonk", "Zog", "Wug", "Ruk", "Kog",
    "Gak", "Trog", "Munk", "Bork", "Varn"
]

player_name = random.choice(NAMES)

# -------------------------
# WORLD GENERATION
# -------------------------

world = pygame.Surface((WORLD_W, WORLD_H))
world.fill(OCEAN)

island_x = WORLD_W // 2
island_y = WORLD_H // 2

island_rx = 1050
island_ry = 760

# Draw island
pygame.draw.ellipse(
    world, SAND,
    (island_x-island_rx, island_y-island_ry,
     island_rx*2, island_ry*2)
)

pygame.draw.ellipse(
    world, GRASS,
    (island_x-island_rx+45, island_y-island_ry+45,
     island_rx*2-90, island_ry*2-90)
)

# Random vegetation
for _ in range(350):
    x = random.randint(300, WORLD_W-300)
    y = random.randint(250, WORLD_H-250)

    dx = (x-island_x)/island_rx
    dy = (y-island_y)/island_ry

    if dx*dx + dy*dy < 0.78:
        pygame.draw.circle(
            world, DARK_GREEN, (x, y), random.randint(8, 18)
        )

# -------------------------
# RESOURCES
# -------------------------

resources = []

RESOURCE_TYPES = {
    "Rock": ROCK,
    "Stick": WOOD,
    "Vine": (50, 160, 60),
    "Fruit": (210, 45, 65)
}

for _ in range(180):
    x = random.randint(300, WORLD_W-300)
    y = random.randint(250, WORLD_H-250)

    dx = (x-island_x)/island_rx
    dy = (y-island_y)/island_ry

    if dx*dx + dy*dy < 0.85:
        kind = random.choice(list(RESOURCE_TYPES.keys()))

        resources.append({
            "x": x,
            "y": y,
            "type": kind,
            "color": RESOURCE_TYPES[kind]
        })

# -------------------------
# PLAYER
# -------------------------

player = {
    "x": island_x,
    "y": island_y,
    "speed": 4,
    "health": 100,
    "hunger": 100,
    "weapon": None
}

inventory = {
    "Rock": 0,
    "Stick": 0,
    "Vine": 0,
    "Fruit": 0,
    "Meat": 0,
    "Club": 0,
    "Stone Axe": 0,
    "Torch": 0
}

# -------------------------
# DINOSAURS
# -------------------------

dinosaurs = []

for _ in range(8):
    dinosaurs.append({
        "x": island_x + random.randint(-650, 650),
        "y": island_y + random.randint(-450, 450),
        "health": 50,
        "speed": random.uniform(1.0, 1.6)
    })

# -------------------------
# CRAFTING
# -------------------------

RECIPES = {
    "1": {
        "name": "Club",
        "ingredients": {"Stick": 2}
    },
    "2": {
        "name": "Stone Axe",
        "ingredients": {"Rock": 1, "Stick": 1, "Vine": 1}
    },
    "3": {
        "name": "Torch",
        "ingredients": {"Stick": 1, "Vine": 1}
    }
}

def craft(key):
    recipe = RECIPES[key]
    ingredients = recipe["ingredients"]

    for item, amount in ingredients.items():
        if inventory[item] < amount:
            return False

    for item, amount in ingredients.items():
        inventory[item] -= amount

    inventory[recipe["name"]] += 1
    return True

# -------------------------
# HELPER FUNCTIONS
# -------------------------

def draw_text(text, x, y, color=WHITE, font=FONT):
    image = font.render(str(text), True, color)
    screen.blit(image, (x, y))


def distance(x1, y1, x2, y2):
    return math.hypot(x2-x1, y2-y1)


def inside_island(x, y):
    dx = (x-island_x)/island_rx
    dy = (y-island_y)/island_ry
    return dx*dx + dy*dy < 0.85


def collect_resource():
    for resource in resources[:]:
        if distance(
            player["x"], player["y"],
            resource["x"], resource["y"]
        ) < 45:

            inventory[resource["type"]] += 1
            resources.remove(resource)
            return resource["type"]

    return None


# -------------------------
# GAME LOOP
# -------------------------

running = True
message = "Welcome to the island, " + player_name + "!"
message_timer = 180

game_over = False

while running:

    clock.tick(FPS)

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.KEYDOWN:

            if event.key == pygame.K_ESCAPE:
                running = False

            if not game_over:

                if event.key == pygame.K_e:
                    collected = collect_resource()

                    if collected:
                        message = "Picked up " + collected + "!"
                        message_timer = 100

                if event.key in [
                    pygame.K_1, pygame.K_2, pygame.K_3
                ]:
                    key = str(event.key - pygame.K_0)

                    if craft(key):
                        message = "Crafted " + RECIPES[key]["name"] + "!"
                    else:
                        message = "Not enough resources!"

                    message_timer = 120

                if event.key == pygame.K_SPACE:

                    if inventory["Club"] > 0:
                        for dino in dinosaurs[:]:
                            if distance(
                                player["x"], player["y"],
                                dino["x"], dino["y"]
                            ) < 95:
                                dino["health"] -= 25

                                if dino["health"] <= 0:
                                    dinosaurs.remove(dino)
                                    inventory["Meat"] += 3
                                    message = "Dinosaur defeated! +3 Meat"
                                    message_timer = 120
                                else:
                                    message = "You hit the dinosaur!"

                                break

    # -------------------------
    # PLAYER MOVEMENT
    # -------------------------

    if not game_over:

        keys = pygame.key.get_pressed()

        dx = 0
        dy = 0

        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy -= 1

        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy += 1

        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx -= 1

        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx += 1

        if dx != 0 or dy != 0:
            length = math.hypot(dx, dy)
            dx /= length
            dy /= length

        new_x = player["x"] + dx * player["speed"]
        new_y = player["y"] + dy * player["speed"]

        if inside_island(new_x, player["y"]):
            player["x"] = new_x

        if inside_island(player["x"], new_y):
            player["y"] = new_y

        # Hunger
        if random.random() < 0.003:
            player["hunger"] = max(0, player["hunger"] - 1)

        if player["hunger"] == 0 and random.random() < 0.02:
            player["health"] -= 1

        # Eat fruit
        if keys[pygame.K_f] and inventory["Fruit"] > 0:
            inventory["Fruit"] -= 1
            player["hunger"] = min(100, player["hunger"] + 20)

        # Cooked food is planned for a later version.
        # Raw meat cannot be eaten yet.

        # -------------------------
        # DINOSAUR AI
        # -------------------------

        for dino in dinosaurs:

            d = distance(
                player["x"], player["y"],
                dino["x"], dino["y"]
            )

            if d < 350 and d > 1:
                dino["x"] += (
                    (player["x"]-dino["x"])/d
                ) * dino["speed"]

                dino["y"] += (
                    (player["y"]-dino["y"])/d
                ) * dino["speed"]

            if d < 30:
                if random.random() < 0.04:
                    player["health"] -= 5
                    message = "Dinosaur attacked you!"
                    message_timer = 50

        if player["health"] <= 0:
            game_over = True

    # -------------------------
    # CAMERA
    # -------------------------

    camera_x = int(player["x"] - WIDTH//2)
    camera_y = int(player["y"] - HEIGHT//2)

    camera_x = max(0, min(WORLD_W-WIDTH, camera_x))
    camera_y = max(0, min(WORLD_H-HEIGHT, camera_y))

    # -------------------------
    # DRAW WORLD
    # -------------------------

    screen.fill(OCEAN)

    screen.blit(world, (-camera_x, -camera_y))

    # Draw resources
    for resource in resources:

        x = int(resource["x"]-camera_x)
        y = int(resource["y"]-camera_y)

        if -20 < x < WIDTH+20 and -20 < y < HEIGHT+20:
            pygame.draw.circle(
                screen, resource["color"], (x, y), 9
            )

    # Draw dinosaurs
    for dino in dinosaurs:

        x = int(dino["x"]-camera_x)
        y = int(dino["y"]-camera_y)

        pygame.draw.circle(screen, RED, (x, y), 22)
        pygame.draw.circle(screen, BLACK, (x-7, y-5), 3)

        pygame.draw.rect(
            screen, BLACK, (x-20, y-32, 40, 5)
        )

        pygame.draw.rect(
            screen, (50, 210, 65),
            (x-20, y-32, max(0, 40*dino["health"]/50), 5)
        )

    # Draw player
    px = int(player["x"]-camera_x)
    py = int(player["y"]-camera_y)

    pygame.draw.circle(screen, (190, 135, 90), (px, py), 16)
    pygame.draw.circle(screen, BLACK, (px+5, py-5), 3)

    # -------------------------
    # HUD
    # -------------------------

    pygame.draw.rect(screen, (25, 25, 25), (10, 10, 280, 165))

    draw_text(player_name, 25, 18, WHITE, BIG_FONT)
    draw_text("Health: " + str(player["health"]), 25, 60)
    draw_text("Hunger: " + str(player["hunger"]), 25, 88)

    draw_text("ROCK: " + str(inventory["Rock"]), 25, 120)
    draw_text("STICK: " + str(inventory["Stick"]), 150, 120)
    draw_text("VINE: " + str(inventory["Vine"]), 25, 145)
    draw_text("FRUIT: " + str(inventory["Fruit"]), 150, 145)

    # Crafting instructions
    pygame.draw.rect(
        screen, (25, 25, 25), (WIDTH-280, 10, 270, 165)
    )

    draw_text("CRAFTING", WIDTH-265, 20, WHITE, BIG_FONT)
    draw_text("1 - Club (2 Sticks)", WIDTH-265, 65)
    draw_text("2 - Stone Axe", WIDTH-265, 95)
    draw_text("    Rock + Stick + Vine", WIDTH-265, 120)
    draw_text("3 - Torch (Stick + Vine)", WIDTH-265, 145)

    # Controls
    draw_text(
        "WASD: Move | E: Collect | F: Eat Fruit | SPACE: Attack",
        15, HEIGHT-35
    )

    # Message
    if message_timer > 0:
        draw_text(message, WIDTH//2-160, HEIGHT-70, WHITE, BIG_FONT)
        message_timer -= 1

    # Game over
    if game_over:

        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.set_alpha(190)
        overlay.fill(BLACK)
        screen.blit(overlay, (0, 0))

        draw_text(
            player_name + " has died!",
            WIDTH//2-150, HEIGHT//2-50, RED, BIG_FONT
        )

        draw_text(
            "Press ESC to quit",
            WIDTH//2-100, HEIGHT//2+10
        )

    pygame.display.flip()

pygame.quit()
sys.exit()

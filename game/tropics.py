"""Tropical fruit: coconut palms on the beaches, banana trees in the jungle, and banana peels that beasts slip on.

Coconuts are knocked down by hand or with anything thrown at the palm; eaten, they leave a shell (shells make
Coconut Armor). Bananas leave peels. With Bananas (or the peels) picked as your consumable, toss throws a peel;
any animal that walks over a peel lying on the ground slips and falls flat for a few seconds."""
import math
import random

import pygame

from .entities import Projectile

TROPIC_TREES = ("coconut_palm", "banana_tree")
TREES = ("tree", "palm", "pine", "dead_tree", "coconut_palm", "banana_tree", "stump")
ROCKS = ("boulder", "basalt", "big_boulder", "copper_ore", "iron_ore", "cave_wall", "paint_rock", "old_painting")
COCONUT_REGROW = 220.0
BANANA_REGROW = 180.0
SLIP_TIME = {"tiny": 1.8, "small": 2.2, "medium": 2.6, "large": 3.0, "huge": 3.4}   # big things take longer to get up
SLIP_HURT = {"tiny": 1, "small": 2, "medium": 3, "large": 5, "huge": 8}             # ...and land harder


class TropicsMixin:
    def init_tropics(self):
        self.peel_step = 0.0

    # ================================================================ harvesting
    def tropics_interact(self, pr):
        """True if handled. An empty coconut palm falls through to the normal tree chopping."""
        if pr.kind == "coconut_palm":
            if pr.cooldown > 0:
                return False
            self.swing()
            self.sfx.play("rustle", 0.9)
            self.shake_coconuts(pr, random.randint(2, 3))
            self.say("You shake the palm - thunk, thunk!", GOLD)
            return True
        if pr.kind == "banana_tree":
            if pr.cooldown <= 0:
                self.swing()
                self.sfx.play("rustle", 0.8)
                self.drop("Banana", pr.x, pr.y, random.randint(3, 4))
                pr.cooldown = BANANA_REGROW
                return True
            axe = self.held_tool("chop")
            if not axe:
                self.say("No bananas yet. Come back later.", GREY)
                return True
            self.swing()
            pr.flash = 0.12
            self.sfx.play("chop", 0.8)
            pr.hits += self.item_power(axe)
            if pr.hits >= 2:                            # a soft, juicy stem: down in two
                self.drop("Big Leaf", pr.x, pr.y, 2)
                self.remove_prop(pr)
                self.say("The banana tree flops over.")
            return True
        return False

    def item_power(self, item):
        from .items import ITEMS
        return ITEMS[item].get("power", 1)

    def shake_coconuts(self, pr, n):
        self.drop("Coconut", pr.x, pr.y, n)
        pr.cooldown = COCONUT_REGROW
        pr.flash = 0.12
        self.sfx.play("land", 0.8, (pr.x, pr.y), self)
        self.note("coconut", "Coconuts feed you and quench thirst. Keep the shells: 4 shells and 2 vines make Coconut Armor.")

    def missile_struck_prop(self, pj, pr):
        """A thrown thing hit a solid prop: a full coconut palm drops a coconut or two."""
        if pr.kind == "coconut_palm" and pr.cooldown <= 0:
            self.shake_coconuts(pr, random.randint(1, 2))
            self.say("Bonk! Coconuts fall.", GOLD)
        if pj.item == "Coconut" and (pr.kind in TREES or pr.kind in ROCKS):
            pj.item = "Coconut Shell"                       # cracked open on it
            self.say("Crack! The coconut splits on the %s." % ("rock" if pr.kind in ROCKS else "tree"), GREY)

    # ================================================================ banana peels
    def throw_peel(self):
        p = self.player
        p.take("Banana Peel")
        ground = self.island.ground(p.x, p.y)
        pj = Projectile("Banana Peel", p.x + math.cos(p.facing) * 0.35, p.y + math.sin(p.facing) * 0.35, ground + 1.3,
                        p.facing, 5.5, 9.0, 0, "peel", delay=0.08)
        pj.spin = True
        pj.owner = p
        self.projectiles.append(pj)
        p.attack_t, p.action, p.action_asset, p.action_len = 0.0, "throw", p.look_asset("caveman_rock"), 0.33
        p.cooldown = 0.45
        self.slot_flash["weapon"] = 0.3
        self.sfx.play("throw", 0.5)

    def update_tropics(self, dt):
        self.peel_step += dt
        if self.peel_step < 0.1:
            return
        self.peel_step = 0.0
        peels = [k for k in self.pickups if k.item == "Banana Peel" and k.delay <= 0]
        if not peels:
            return
        for k in peels:
            for a in self.animals:
                tame = getattr(a, "owner", None) is not None and not getattr(a.sp, "rival", False)   # (tribe members do slip)
                if a.sp.flying or tame or getattr(a, "slip_t", 0) > 0 \
                        or getattr(a, "rider", None) is not None or a.anim != "walk":
                    continue
                reach = a.radius + 0.4
                if abs(a.x - k.x) < reach and abs(a.y - k.y) < reach and (a.x - k.x) ** 2 + (a.y - k.y) ** 2 < reach * reach:
                    self.slip(a, k)
                    break

    def slip(self, a, peel):
        size = a.sp.size
        a.slip_t = a.slip_total = SLIP_TIME.get(size, 2.5)
        a.slip_side = random.choice((-1, 1))
        a.charge_t = 0.0
        a.attack_t = -1.0
        if peel in self.pickups:
            self.take_one(peel)                          # squashed flat
        a.health -= SLIP_HURT.get(size, 3)
        a.flash = 0.15
        self.sfx.play("land", 1.0, (a.x, a.y), self)
        self.sfx.play(a.sp.sounds[1], 0.7, (a.x, a.y), self)
        if any(not q.dead and math.hypot(q.x - a.x, q.y - a.y) < 25 for q in self.players):
            who = getattr(a, "tame_name", None) or "The " + a.name
            self.say("%s slips on a banana peel!" % who, GOLD)
        if a.health <= 0:
            self.kill_animal(a)

    def slip_player(self, p, peel):
        """Running over a banana peel: feet out from under you, flat on your back for a moment."""
        if peel in self.pickups:
            self.take_one(peel)
        p.down_t = 1.5
        p.tumble = random.choice((-1, 1)) * math.pi / 2
        p.running = False
        with self.as_player(p):
            p.health -= 2
            self.blame("slipping on a banana peel")
            p.flash, p.hurt_t = 0.12, 0.25
            self.sfx.play("land", 0.9)
            self.sfx.play("grunt_hurt", 0.7)
            self.say("Whoa! %s slips on a banana peel!" % p.name, RED)
            self.note("slip_self", "Running over a banana peel puts you on your back. Walk over it to pick it up.", GREY)

    def tropics_pre_update(self, a, dt):
        """A slipped animal lies flat and does nothing else until it gets up."""
        if getattr(a, "slip_t", 0) <= 0:
            return False
        a.slip_t -= dt
        a.anim = "idle"
        a.charge_t = 0.0
        return True

    def draw_slipped(self, scr, e, fr, sx, sy):
        """Flat on its back (well, its side), legs in the air, birds circling."""
        total = max(0.5, getattr(e, "slip_total", 2.5))
        t = e.slip_t
        tip = min(1.0, (total - t) / 0.15, t / 0.3)         # topples fast, scrambles back up at the end
        ang = 90 * max(0.0, tip) * getattr(e, "slip_side", 1)
        img = fr.flash() if e.flash > 0 else fr.img
        z = fr.zoom
        if z != 1.0:
            img = pygame.transform.scale(img, (int(img.get_width() * z), int(img.get_height() * z)))
        rot = pygame.transform.rotate(img, ang)
        h = fr.ay * z
        k = abs(math.sin(math.radians(ang)))
        cy = sy - h * 0.5 * (1 - k) - min(h, img.get_width() * 0.3) * 0.35 * k
        scr.blit(rot, rot.get_rect(center=(sx, cy)))
        if tip > 0.5:                                         # dizzy stars
            top = cy - max(16, h * 0.35)
            for i in range(3):
                a = self.time * 5 + i * 2.1
                px, py = sx + math.cos(a) * 16, top + math.sin(a) * 5
                pygame.draw.circle(scr, (255, 226, 90), (int(px), int(py)), 3)
                pygame.draw.circle(scr, (90, 60, 10), (int(px), int(py)), 3, 1)

    # ================================================================ fruit against wood and stone
    def fruit_smash(self, pr):
        """Swinging a banana or coconut at a tree or rock: the banana splats (ow), the coconut cracks to a shell."""
        p = self.player
        item = p.equipped
        if item not in ("Banana", "Coconut") or not p.count(item):
            return False
        if pr.kind not in TREES and pr.kind not in ROCKS:
            return False
        if pr.kind in ("coconut_palm", "banana_tree") and pr.cooldown <= 0:
            return False                                    # that's harvesting it, not hitting it
        self.swing()
        pr.flash = 0.12
        p.take(item)
        fx, fy = p.x + math.cos(p.facing) * 0.6, p.y + math.sin(p.facing) * 0.6
        if item == "Banana":
            self.drop("Banana Peel", fx, fy)
            p.health -= 3
            self.blame("hitting %s with a banana" % ("a rock" if pr.kind in ROCKS else "a tree"))
            p.flash, p.hurt_t = 0.12, 0.25
            self.sfx.play("plop", 0.9)
            self.sfx.play("grunt_hurt", 0.7)
            self.say("Splat! The banana squashes, and your knuckles hit %s." % ("stone" if pr.kind in ROCKS else "bark"), RED)
        else:
            self.drop("Coconut Shell", fx, fy)
            self.sfx.play("clatter" if pr.kind in ROCKS else "chop", 0.8)
            self.say("Crack! The coconut splits open - one Coconut Shell.", GOLD)
        return True

    # ================================================================ sea shells
    def blow_horn(self):
        """Shell Horn: calls your pets and tribe members to you, sends plant-eaters running, wakes a spent spirit totem."""
        p = self.player
        if getattr(p, "horn_cd", 0) > self.time:
            return
        p.horn_cd = self.time + 4.0
        p.attack_t, p.action, p.action_asset, p.action_len = 0.0, "attack", p.look_asset("caveman"), 0.6
        self.sfx.play("horn", 1.0, (p.x, p.y), self)
        self.slot_flash["food"] = 0.3
        called = fled = 0
        for a in self.animals:
            d = math.hypot(a.x - p.x, a.y - p.y)
            if getattr(a, "owner", None) is p:
                if d < 90 and getattr(a, "rider", None) is None:
                    a.called_t = 10.0
                    a.ally_target = None
                    if getattr(a, "fetch", None) is not None:
                        a.fetch = None
                    called += 1
            elif (d < 22 and not a.sp.carnivore and getattr(a, "owner", None) is None and not getattr(a, "boss", False)
                  and not getattr(a.sp, "rival", False) and not getattr(a, "stranded", False)):
                a.angry, a.scared, a.fleeing = 0.0, 8.0, True
                fled += 1
        bits = []
        if called:
            bits.append("your tribe comes running")
        if fled:
            bits.append("the plant-eaters scatter")
        self.say("HOOOOOM! " + (" - ".join(bits).capitalize() + "!" if bits else "The call rolls out over the island."), GOLD)
        for pr in self.props_near(p.x, p.y, 8):
            if pr.kind == "spirit_totem" and self.quest_done and not getattr(pr, "rewoken", False):
                pr.rewoken = True
                self.quest_done, self.quest = False, None
                self.say_all("The spirit totem stirs at the call of the shell. It will speak once more.", (170, 140, 255))
                break

    def wear_tool(self, item):
        """A fragile tool (shell) may shatter on each use. True if it broke."""
        from .items import ITEMS
        p = self.player
        if not item or not p.count(item) or random.random() >= ITEMS[item].get("fragile", 0):
            return False
        p.take(item)
        self.sfx.play("clatter", 0.7)
        self.say("Crack! The %s shatters." % item.lower(), GREY)
        self.note("fragile", "Shell tools are quick to make but break easily - carry a spare.", GREY)
        if p.equipped is None and p.count(item):
            p.equipped = item
        return True


GREY = (150, 140, 125)
GOLD = (236, 196, 92)
RED = (205, 62, 48)

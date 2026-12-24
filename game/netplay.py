"""Net play sessions: NetHost (runs the real game) and NetClient (a guest).

Messages (types are one letter):
  host -> guest  n {nonce}   w {slot}   W {world}   S <snapshot, delta-compressed JSON>   x {msg: why you're out}
  guest -> host  h {v, p (proof of game name), name}   i {s: seq, m: [mx, my], r: run, c: [[cmd, args...]]}   q {}
The host never runs anything a guest sends except the fixed set of player commands in ALLOWED.
"""
import json
import math
import time

from . import net
from .entities import Player, Prop, Pickup, Projectile
from .fauna import Animal
from .items import ITEMS

SNAP_DT = 1 / 20            # snapshots per second to each guest
PROPS_DT = 0.3              # props (trees, rocks, fires...) change rarely: resent this often
VIEW = 34.0                 # metres around a guest that they're told about
MAX_FAILS = 5               # wrong game names from one address in a minute before it's locked out for a minute
ALLOWED = {"action": 0, "use": 0, "throw": 0, "toss": 0, "drop": 0, "weapon": 1, "food": 1, "craft": 1}   # command -> number of args


def r2(v):
    return round(float(v), 2)


# ======================================================================== host
class Guest:
    def __init__(self, conn):
        self.conn = conn
        self.nonce = net.secrets.token_hex(16)
        self.player = None
        self.last_seq = 0
        self.snap_t = 0.0
        self.props_t = 0.0
        self.name = ""


class NetHost:
    def __init__(self, name=None, port=net.PORT):
        self.server = net.HostServer(port)
        self.port = port
        self.name = name or net.random_name()
        self.version = net.game_version()
        self.guests = []
        self.fails = {}
        self.addresses = net.local_addresses()
        self.tailscale = net.TailscaleProbe()
        self.public = net.PublicIPProbe()
        self.next_id = 1

    # -- lifecycle --------------------------------------------------------------------
    def close(self, why="The host closed the game."):
        for gu in self.guests:
            gu.conn.send_json("x", {"msg": why})
            gu.conn.flush()
            gu.conn.close()
        self.guests = []
        self.server.close()

    def status_line(self, g):
        n = len(g.players)
        return "Hosting \"%s\"  -  %s  -  %d/%d cavemen" % (self.name, self.addresses[0], n, net.MAX_PLAYERS)

    def address_lines(self):
        out = [("Same network", self.addresses[0])]
        if self.tailscale.state == "on":
            out.append(("Tailscale", self.tailscale.ip))
        if self.public.state == "ok" and self.public.ip:
            out.append(("Internet (forward TCP %d)" % self.port, self.public.ip))
        return out

    def new_world(self, g):
        """A new island (start or restart): tell every guest, and re-link them to their new cavemen."""
        for gu in self.guests:
            if gu.player is None:
                continue
            gu.player = next((q for q in g.players if getattr(q, "net_id", None) == gu.player.net_id), None)
            if gu.player is None:
                gu.player = self.add_player(g, gu)
            self.send_world(g, gu)

    def add_player(self, g, gu):
        pl = g.make_player(gu.name or None, local=False)
        pl.net_id = self.next_id
        self.next_id += 1
        return pl

    def send_world(self, g, gu):
        pl = gu.player
        gu.conn.zprev = b""
        gu.props_t = 0.0
        gu.conn.send_json("W", {"seed": g.seed, "t": r2(g.time), "size": g.island_size, "level": g.level, "quirk": g.quirk,
                                "me": {"name": pl.name, "slot": pl.slot, "look": pl.look, "x": r2(pl.x), "y": r2(pl.y),
                                       "trait": pl.trait}})

    # -- per frame -------------------------------------------------------------------
    def update(self, g, dt):
        for conn in self.server.accept():
            gu = Guest(conn)
            self.guests.append(gu)
            conn.send_json("n", {"nonce": gu.nonce})
        for gu in self.guests[:]:
            for kind, payload in gu.conn.poll():
                if kind == "h" and gu.player is None:
                    self.on_hello(g, gu, net.read_json(payload))
                elif kind == "i" and gu.player is not None:
                    self.on_input(g, gu, net.read_json(payload))
                elif kind == "q":
                    gu.conn.close("left")
                elif gu.player is None and kind != "h":
                    gu.conn.close("spoke before saying hello")
            if gu.conn.closed:
                self.drop(g, gu)
        self.server.announce({"v": self.version, "n": len(g.players), "host": g.players[0].name if g.players else "?",
                              "locked": 1})
        now = time.monotonic()
        for gu in self.guests:
            if gu.player is not None and now - gu.snap_t >= SNAP_DT:
                gu.snap_t = now
                send_props = now - gu.props_t >= PROPS_DT
                if send_props:
                    gu.props_t = now
                raw = json.dumps(self.snapshot(g, gu, send_props), separators=(",", ":")).encode()
                if gu.conn.backlog() < 512 * 1024:                       # a stalled guest just skips snapshots
                    gu.conn.send_delta("S", raw)

    def on_hello(self, g, gu, d):
        ip = gu.conn.addr[0] if gu.conn.addr else "?"
        now = time.monotonic()
        recent = [t for t in self.fails.get(ip, []) if now - t < 60]
        self.fails[ip] = recent
        if len(recent) >= MAX_FAILS:
            return self.kick(gu, "Too many wrong game names. Wait a minute and try again.")
        if d.get("v") != self.version:
            return self.kick(gu, "Different game versions (host %s, you %s). Both need the same copy of the game."
                             % (self.version, d.get("v")))
        if not net.proof_ok(self.name, gu.nonce, d.get("p")):
            self.fails[ip].append(now)
            return self.kick(gu, "Wrong game name.")
        if len(g.players) >= net.MAX_PLAYERS:
            return self.kick(gu, "That game is full (%d cavemen)." % net.MAX_PLAYERS)
        if g.state != "play":
            return self.kick(gu, "The host is between islands - try again in a moment.")
        gu.name = net.clean_player_name(d.get("name", ""))
        gu.player = self.add_player(g, gu)
        gu.conn.send_json("w", {"slot": gu.player.slot})
        self.send_world(g, gu)
        g.say_all("%s joins the tribe!" % gu.player.name, (236, 196, 92))

    def kick(self, gu, why):
        gu.conn.send_json("x", {"msg": why})
        gu.conn.flush()
        gu.conn.close(why)

    def drop(self, g, gu):
        self.guests.remove(gu)
        pl = gu.player
        if pl is not None and pl in g.players:
            for item, n in list(pl.inv.items()):
                g.drop(item, pl.x, pl.y, n, spread=1.0)
            g.players.remove(pl)
            g.say_all("%s has left the island." % pl.name, (150, 140, 125))

    def on_input(self, g, gu, d):
        pl = gu.player
        m = d.get("m")
        if isinstance(m, list) and len(m) == 2 and all(isinstance(v, (int, float)) for v in m):
            mx, my = float(m[0]), float(m[1])
            n = math.hypot(mx, my)
            if n > 1.0:
                mx, my = mx / n, my / n
            pl.inp = (mx, my, bool(d.get("r")))
        s = d.get("s")
        if isinstance(s, int):
            gu.last_seq = max(gu.last_seq, s)
        cmds = d.get("c")
        if isinstance(cmds, list):
            for c in cmds[:8]:
                if not (isinstance(c, list) and c and c[0] in ALLOWED and len(c) - 1 == ALLOWED[c[0]]):
                    continue
                args = c[1:]
                if c[0] in ("weapon", "food") and not isinstance(args[0], int):
                    continue
                if c[0] == "craft" and not isinstance(args[0], str):
                    continue
                g.run_command(pl, c[0], args)

    def snapshot(self, g, gu, with_props):
        pl = gu.player
        near = lambda o: abs(o.x - pl.x) < VIEW and abs(o.y - pl.y) < VIEW
        with g.as_player(pl):
            torch = g.torch_lit()
        you = {"health": r2(pl.health), "wound": r2(pl.wound), "stamina": r2(pl.stamina), "hunger": r2(pl.hunger),
               "inv": pl.inv, "eq": pl.equipped, "ammo": pl.ammo, "food": pl.food, "torch_t": r2(pl.torch_time), "torch": torch,
               "wet": r2(pl.wet), "stun": r2(pl.stun_t), "slow": r2(pl.slow_t), "poison": r2(pl.poison_t),
               "thirst": r2(pl.thirst), "paint": len(g.painted),
               "exh": pl.exhausted, "cause": g.death_cause(pl), "run": pl.running, "dead": pl.dead, "resp": r2(pl.respawn_t),
               "spd": r2(pl.cur_speed / (1.5 if pl.running else 1.0)), "x": r2(pl.x), "y": r2(pl.y),
               "air": pl.air is not None or pl.down_t > 0,
               "flash": {k: r2(v) for k, v in pl.slot_flash.items()},
               "ex": {k: (r2(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v) for k, v in pl.expo.items()}}
        players = []
        for q in g.players:
            with g.as_player(q):
                qt = g.torch_lit()
            players.append([q.slot, q.name, q.look, r2(q.x), r2(q.y), r2(q.facing), q.anim, r2(q.anim_t), r2(q.attack_t),
                            q.action, q.action_asset, q.action_len, q.equipped, r2(q.flash), qt, q.dead,
                            r2(q.alt), r2(q.tumble)])
        animals = []
        for a in g.animals:
            if near(a):
                if not hasattr(a, "net_id"):
                    a.net_id = self.next_id
                    self.next_id += 1
                animals.append([a.net_id, a.sp.id, r2(a.x), r2(a.y), r2(a.facing), a.anim, r2(a.anim_t), r2(a.attack_t),
                                a.calf, r2(a.flash), r2(a.alt),
                                [r2(a.scale), getattr(a, "title", "") or "", getattr(a, "boss", False),
                                 r2(a.health / max(1.0, a.max_health)), r2(getattr(a, "slip_t", 0))]])
        snap = {"t": r2(g.time), "st": g.state, "end": r2(g.end_t), "sh": r2(g.shake), "ack": gu.last_seq, "you": you,
                "pl": players, "an": animals,
                "pk": [[k.item, r2(k.x), r2(k.y), r2(k.facing), r2(k.pop), getattr(k, "count", 1)] for k in g.pickups if near(k)],
                "pj": [[k.item, r2(k.x), r2(k.y), r2(k.alt), r2(k.facing)] for k in g.projectiles if near(k) and k.delay <= 0],
                "sp": [[r2(s.x), r2(s.y)] for s in g.spits if near(s)],
                "wx": {k: r2(v) for k, v in g.weather.mix.items()},
                "fz": [[r2(b["x"]), r2(b["y"]), r2(b["s"])] for b in g.blazes
                       if abs(b["x"] - pl.x) < VIEW and abs(b["y"] - pl.y) < VIEW],
                "mt": [[r2(m[0]), r2(m[1]), r2(m[2])] for m in g.meteors],
                "ec": r2(g.eclipse_t), "vy": g.voyage,
                "msg": [[t, c] for t, c in pl.msg_out], "snd": pl.sounds, "fe": g.feature_snap(pl)}
        pl.msg_out = []
        pl.sounds = []
        if with_props:
            snap["pr"] = [[q.kind, q.asset, r2(q.x), r2(q.y), r2(q.facing), q.cooldown > 0, r2(q.flash),
                           g.prop_flag(q)] for q in g.props_near(pl.x, pl.y, VIEW)]
        return snap


# ======================================================================== guest
class NetClient:
    def __init__(self, conn, game_name, player_name=""):
        self.conn = conn
        self.game_name = game_name
        self.player_name = player_name
        self.version = net.game_version()
        self.state = "hello"            # hello -> waiting -> playing
        self.error = None
        self.seq = 0
        self.history = []               # (seq, mx, my, run, dt) not yet confirmed by the host
        self.cmds = []
        self.slot = None
        self.others = {}                # slot -> Player (other cavemen)
        self.beasts = {}                # net id -> Animal
        self.snap_at = time.monotonic()
        self.last_health = None

    def status_line(self, g):
        return "Net game  -  %d cavemen%s" % (len(g.players), "" if not self.conn.closed else "  -  disconnected")

    def command(self, cmd, *args):
        self.cmds.append([cmd] + list(args))

    def leave(self):
        if not self.conn.closed:
            self.conn.send_json("q", {})
            self.conn.flush()
            self.conn.close("left")

    # -- networking -------------------------------------------------------------------
    def poll(self, g):
        for kind, payload in self.conn.poll():
            if kind == "n":
                nonce = net.read_json(payload).get("nonce", "")
                self.conn.send_json("h", {"v": self.version, "p": net.name_proof(self.game_name, nonce),
                                          "name": self.player_name})
                self.state = "waiting"
            elif kind == "w":
                self.slot = net.read_json(payload).get("slot")
            elif kind == "W":
                d = net.read_json(payload)
                self.conn.zprev = b""
                self.others.clear()
                self.beasts.clear()
                self.history = []
                g.load_net_world(d["seed"], d["t"], d["me"], d.get("size", 1.0), d.get("level", 1), d.get("quirk"))
                self.state = "playing"
            elif kind == "S" and self.state == "playing":
                try:
                    snap = json.loads(self.conn.read_delta(payload).decode())
                except (ValueError, UnicodeDecodeError, Exception):
                    continue
                self.apply(g, snap)
            elif kind == "x":
                self.error = net.read_json(payload).get("msg", "Disconnected.")
                self.conn.close(self.error)
        if self.conn.closed and self.error is None:
            self.error = "Lost the connection to the host (%s)." % (self.conn.error or "closed")

    # -- applying the host's world ------------------------------------------------------
    def apply(self, g, s):
        now = time.monotonic()
        self.snap_at = now
        g.time = s["t"]
        g.state = s["st"]
        g.end_t = s.get("end", 0.0)
        g.shake = max(g.shake, s.get("sh", 0.0))
        g.weather.mix.update(s.get("wx", {}))
        g.blazes = [{"x": x, "y": yy, "s": sz, "t": 1, "prop": None} for x, yy, sz in s.get("fz", [])]
        g.meteors = [list(m) for m in s.get("mt", [])]
        g.eclipse_t = s.get("ec", 0.0)
        g.voyage = s.get("vy")
        p = g.player
        y = s["you"]
        for k_src, k_dst in (("health", "health"), ("wound", "wound"), ("stamina", "stamina"), ("hunger", "hunger"),
                             ("torch_t", "torch_time"), ("wet", "wet"), ("stun", "stun_t"), ("slow", "slow_t"),
                             ("poison", "poison_t"), ("exh", "exhausted"), ("run", "running"), ("dead", "dead"),
                             ("resp", "respawn_t"), ("thirst", "thirst")):
            setattr(p, k_dst, y[k_src])
        p.inv = {k: int(v) for k, v in y["inv"].items()}
        p.equipped, p.food = y["eq"], y["food"]
        p.ammo = y.get("ammo")
        if y.get("cause"):
            p.cause, p.cause_t = y["cause"], g.time
        p.net_torch = y["torch"]
        p.expo = y.get("ex", {})
        p.base_speed = y["spd"]
        for k, v in y.get("flash", {}).items():
            p.slot_flash[k] = max(p.slot_flash.get(k, 0), v)
        if self.last_health is not None and p.health < self.last_health - 1:
            p.hurt_t = 0.35                           # got hit: flash and rumble here
            g.pad.rumble(0.6)
        self.last_health = p.health
        # own position: the host's word, then re-apply the moves it hasn't seen yet
        ack = s.get("ack", 0)
        self.history = [h for h in self.history if h[0] > ack]
        p.x, p.y = y["x"], y["y"]
        p.flying = y.get("air", False)
        if p.flying:
            self.history = []                         # the host is throwing us around: nothing to predict
        if not p.dead and not p.flying:
            for _, mx, my, run, dt in self.history:
                spd = p.base_speed * (1.5 if run and not p.exhausted else 1.0)
                p.move(g, mx * spd, my * spd, dt)
        for text, color in s.get("msg", []):
            g.say(text, tuple(color))
        for name, vol, pos in s.get("snd", []):
            g.sfx.play(name, vol, tuple(pos) if pos else None, g if pos else None)
        # other cavemen
        seen = set()
        for slot, name, look, x, yy, facing, anim, anim_t, attack_t, action, action_asset, action_len, eq, flash, torch, dead, alt, tumble in s["pl"]:
            if slot == self.slot:
                p.attack_t, p.action, p.action_asset, p.action_len = attack_t, action, action_asset, action_len
                p.flash, p.alt, p.tumble = flash, alt, tumble
                if alt > 0.3 and p.alt <= 0.3:
                    g.shake = max(g.shake, 0.4)
                continue
            seen.add(slot)
            q = self.others.get(slot)
            if q is None:
                q = Player(name, x, yy, slot, look)
                q.local = False
                self.others[slot] = q
                g.players.append(q)
                for asset in g.look_assets(look):
                    g.sprites.warm(asset)
            q.prev = (q.x, q.y)
            q.target = (x, yy)
            q.facing, q.anim, q.anim_t, q.attack_t = facing, anim, anim_t, attack_t
            q.action, q.action_asset, q.action_len = action, action_asset, action_len
            q.equipped, q.flash, q.net_torch, q.dead = eq, flash, torch, dead
            q.alt, q.tumble = alt, tumble
        for slot in [k for k in self.others if k not in seen]:
            g.players.remove(self.others.pop(slot))
        # animals
        seen = set()
        for nid, spid, x, yy, facing, anim, anim_t, attack_t, calf, flash, alt, *more in s["an"]:
            seen.add(nid)
            a = self.beasts.get(nid)
            sp = g.species_for(spid)
            if sp is None:
                continue
            if a is None:
                a = Animal(sp, x, yy, None, calf)
                self.beasts[nid] = a
            a.prev = (a.x, a.y)
            a.target = (x, yy)
            a.facing, a.anim, a.anim_t, a.attack_t, a.flash, a.alt = facing, anim, anim_t, attack_t, flash, alt
            if more:
                a.scale, a.title, a.boss, a.hp_frac, slip = (list(more[0]) + [0])[:5]
                if slip > 0 and getattr(a, "slip_t", 0) <= 0:          # just fell: remember how long for the topple
                    a.slip_total, a.slip_side = slip, 1 if nid % 2 else -1
                a.slip_t = slip
            g.sprites.warm(sp.asset, a.scale)
        for nid in [k for k in self.beasts if k not in seen]:
            del self.beasts[nid]
        g.animals = list(self.beasts.values())
        # pickups, missiles, venom
        g.pickups = []
        for item, x, yy, facing, pop, *more in s["pk"]:
            if item in ITEMS:
                k = Pickup(item, x, yy, count=more[0] if more else 1)
                k.facing, k.pop, k.delay = facing, pop, 99
                g.pickups.append(k)
        g.projectiles = []
        for item, x, yy, alt, facing in s["pj"]:
            if item in ITEMS:
                k = Projectile.__new__(Projectile)
                k.x, k.y, k.alt, k.facing, k.item = x, yy, alt, facing, item
                k.asset, k.delay, k.flash, k.dead, k.big, k.spin = ITEMS[item]["sprite"], 0, 0, False, False, False
                g.projectiles.append(k)
        g.spits = [type("Glob", (), {"x": x, "y": yy})() for x, yy in s["sp"]]
        if "pr" in s:
            g.props, g.grid, g.fires = [], {}, []
            for kind, asset, x, yy, facing, cool, flash, *more in s["pr"]:
                try:
                    q = Prop(kind, x, yy)
                except KeyError:
                    continue
                q.asset, q.facing, q.cooldown, q.flash = asset, facing, (1.0 if cool else 0.0), flash
                q.state_flag = more[0] if more else ""
                g.add_prop(q)
        if "fe" in s:
            g.apply_feature_snap(s["fe"])

    # -- per frame ------------------------------------------------------------------------
    def update(self, g, dt):
        self.poll(g)
        if self.state != "playing" or self.error:
            return
        p = g.player
        g.read_local_inputs()
        mx, my, run = p.inp
        self.seq += 1
        self.conn.send_json("i", {"s": self.seq, "m": [round(mx, 3), round(my, 3)], "r": bool(run), "c": self.cmds[:8]})
        self.cmds = self.cmds[8:]
        if not p.dead and not getattr(p, "flying", False) and (mx or my) and p.attack_t < 0:   # predict our own movement
            from .game import pace_for
            push = min(1.0, math.hypot(mx, my))
            spd = getattr(p, "base_speed", p.speed) * pace_for(push, bool(run and not p.exhausted))[0]
            p.facing = math.atan2(my, mx)
            p.move(g, mx / push * spd, my / push * spd, dt)
            riding = getattr(p, "net_ride", 0.0) > 0                # sitting on a mount: it walks, we don't
            p.anim = "idle" if riding else "walk"
            p.anim_t += dt * spd / p.speed
            self.history.append((self.seq, mx, my, run, dt))
            if p.anim == "walk":
                f = int(p.anim_t * p.walk_fps) % 4
                if f != p.step_frame and f in (0, 2):
                    g.sfx.play("step", 0.22)
                p.step_frame = f
        else:
            p.anim = "idle"
            self.history.append((self.seq, 0.0, 0.0, False, dt))
        if p.attack_t >= 0:
            p.attack_t += dt
        self.history = self.history[-240:]
        # glide everyone else between snapshots
        k = min(1.0, (time.monotonic() - self.snap_at) / SNAP_DT)
        for e in list(self.others.values()) + g.animals:
            if hasattr(e, "target"):
                px, py = e.prev
                e.x, e.y = px + (e.target[0] - px) * k, py + (e.target[1] - py) * k
        for it in g.pickups:
            it.pop = max(0.0, it.pop - dt)
        fire = g.nearest_fire(p.x, p.y)
        g.sfx.fire_volume(max(0.0, 1 - fire[2] / 14) * 0.6 if fire else 0.0)
        g.sprites.pump(6, 3.0)
        g.shake = max(0.0, g.shake - dt)
        g.follow_camera(dt)

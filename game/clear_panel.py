"""The "Level Cleared!" pop-up: three stars that pop in one by one, a score that counts up,
and three round buttons (world map, retry, next level). The "i" button in the top-right corner
flips the panel over to explain the level: its goal, why the answer works, and a par solution.

  Enter / N    next level        R    retry        Esc / M    world map        I    level info
"""
from __future__ import annotations

import math

import pygame

from game.app import BG, GOLD, H, INK, PANEL, QUIET, W, text, wrap

STAR_GOLD = (247, 199, 70)
STAR_LIGHT = (255, 233, 150)
STAR_EDGE = (178, 122, 24)
STAR_EMPTY = (58, 63, 88)
PANEL_BG = (24, 26, 40)

PW, PH = 500, 470
PX, PY = (W - PW) // 2, (H - PH) // 2
STAR_SLOTS = [(-125, 0, 50), (0, -20, 64), (125, 0, 50)]   # (dx, dy, radius) from the star row centre
STAR_ROW_Y = PY + 172
STAR_FIRST, STAR_GAP, STAR_POP = 0.45, 0.35, 0.3
COUNT_START, COUNT_DUR = STAR_FIRST + 3 * STAR_GAP, 0.9
BTN_R, BTN_Y = 34, PY + PH - 62
BUTTONS = [(-115, "map"), (0, "retry"), (115, "next")]
INFO_R, INFO_X, INFO_Y = 17, PX + PW - 40, PY + 40       # the "i" button, top-right of the panel


def describe_step(step: dict, n_qubits: int) -> str:
    """One circuit step in words, e.g. "H q0", "CNOT q0->q1", "TOFFOLI q0,q1->q2"."""
    g = step["gate"].upper()
    targets, controls = step.get("targets", []), step.get("controls", [])
    if not targets:
        return g.capitalize()                             # Oracle, Diffusion
    if n_qubits == 1:
        return g
    names = lambda qs: ",".join(f"q{q}" for q in qs)
    if controls:
        return f"{g} {names(controls)}->{names(targets)}"
    return f"{g} {names(targets)}"


def _back_out(t: float) -> float:
    """Ease that overshoots a little and settles: gives stars a 'pop'."""
    t = max(0.0, min(1.0, t))
    s = 2.2
    return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2


def _star_points(cx, cy, r, inner=0.48):
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * inner
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def draw_star(surf, cx, cy, r, earned: bool):
    if r < 2:
        return
    pts = _star_points(cx, cy, r)
    if not earned:
        pygame.draw.polygon(surf, STAR_EMPTY, pts)
        pygame.draw.polygon(surf, (82, 88, 116), pts, 3)
        return
    pygame.draw.polygon(surf, STAR_EDGE, _star_points(cx, cy + r * 0.08, r * 1.04))   # thick bottom edge
    pygame.draw.polygon(surf, STAR_GOLD, pts)
    for k in range(0, 10, 2):                                                         # facets: lit upper-left halves
        a, b = pts[k], pts[(k + 1) % 10]
        if k in (0, 8):
            pygame.draw.polygon(surf, STAR_LIGHT, [(cx, cy), a, b])
    pygame.draw.polygon(surf, STAR_LIGHT, _star_points(cx - r * 0.06, cy - r * 0.1, r * 0.42))
    pygame.draw.polygon(surf, STAR_EDGE, pts, 2)


class ClearPanel:
    def __init__(self, state):
        self.state = state
        self.title = pygame.font.SysFont(None, 52)
        self.score_font = pygame.font.SysFont(None, 64)
        self.font = pygame.font.SysFont(None, 26)
        self.small = pygame.font.SysFont(None, 21)
        self.head = pygame.font.SysFont(None, 38)
        self.info_font = pygame.font.SysFont(None, 24)
        self.opened_at: float | None = None
        self.hover: str | None = None
        self.showing_info = False
        self.info_at = 0.0
        self._now = 0.0                                  # last draw time, so a toggle can start its fade
        self.overlay = pygame.Surface((W, H), pygame.SRCALPHA)

    @property
    def is_open(self) -> bool:
        return self.opened_at is not None

    def open(self, t: float):
        self.opened_at = t
        self.showing_info = False

    def close(self):
        self.opened_at = None
        self.hover = None
        self.showing_info = False

    def toggle_info(self):
        self.showing_info = not self.showing_info
        self.info_at = self._now

    def _button_at(self, pos) -> str | None:
        if math.hypot(pos[0] - INFO_X, pos[1] - INFO_Y) <= INFO_R + 4:
            return "info"
        for dx, action in BUTTONS:
            if math.hypot(pos[0] - (W // 2 + dx), pos[1] - BTN_Y) <= BTN_R + 4:
                return action
        return None

    def handle_event(self, event) -> str | None:
        """Returns "next", "retry", "map" or None. The info button is handled here."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_i:
                self.toggle_info()
            elif event.key == pygame.K_ESCAPE and self.showing_info:
                self.toggle_info()                       # Esc backs out of the info page first
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_n):
                return "next"
            elif event.key == pygame.K_r:
                return "retry"
            elif event.key in (pygame.K_ESCAPE, pygame.K_m):
                return "map"
        elif event.type == pygame.MOUSEMOTION:
            self.hover = self._button_at(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            action = self._button_at(event.pos)
            if action == "info":
                self.toggle_info()
                return None
            return action
        return None

    # ---------- drawing ----------
    def draw(self, scr: pygame.Surface, t: float):
        self._now = t
        k = t - self.opened_at
        s = self.state
        stars = s.result.stars if s.result else 0

        appear = min(1.0, k / 0.25)
        self.overlay.fill((10, 11, 20, int(175 * appear)))
        scr.blit(self.overlay, (0, 0))

        scale = 0.85 + 0.15 * _back_out(k / 0.3)
        rect = pygame.Rect(0, 0, int(PW * scale), int(PH * scale))
        rect.center = (W // 2, H // 2)
        pygame.draw.rect(scr, PANEL_BG, rect, border_radius=22)
        pygame.draw.rect(scr, PANEL, rect, 3, border_radius=22)
        if k < 0.2:
            return

        self.draw_info_button(scr)
        if self.showing_info:
            self.draw_info(scr, t - self.info_at)
            for dx, action in BUTTONS:
                self.draw_button(scr, W // 2 + dx, BTN_Y, action, self.hover == action, k)
            return

        # stars: grey slots first, gold ones pop in on top with a glow and a sparkle burst
        for i, (dx, dy, r) in enumerate(STAR_SLOTS):
            cx, cy = W // 2 + dx, STAR_ROW_Y + dy
            draw_star(scr, cx, cy, r, earned=False)
            if i >= stars:
                continue
            land = STAR_FIRST + i * STAR_GAP
            if k < land:
                continue
            p = (k - land) / STAR_POP
            glow = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
            for g in range(6):
                pygame.draw.circle(glow, (*GOLD, 14 + g * 4), (r * 2, r * 2), int(r * (1.55 - g * 0.1)))
            scr.blit(glow, (cx - r * 2, cy - r * 2))
            draw_star(scr, cx, cy, r * _back_out(p) * (1.25 - 0.25 * min(1.0, p)), earned=True)
            burst = (k - land) / 0.6
            if burst < 1:
                for n in range(12):
                    a = n * math.tau / 12 + i
                    d = r * 0.9 + 70 * (1 - (1 - burst) ** 2)
                    pygame.draw.circle(scr, STAR_LIGHT, (int(cx + d * math.cos(a)), int(cy + d * math.sin(a))),
                                       max(1, int(4 * (1 - burst))))

        text(scr, self.title, "LEVEL CLEARED!", (W // 2, PY + 48), INK, center=True)
        text(scr, self.small, f"LEVEL {s.level.id}  -  {s.level.name}", (W // 2, PY + 84), QUIET, center=True)

        # score counts up
        if k >= COUNT_START - 0.3:
            p = max(0.0, min(1.0, (k - COUNT_START) / COUNT_DUR))
            shown = int(s.last_score * (1 - (1 - p) ** 3))
            text(scr, self.score_font, f"{shown:,}", (W // 2, PY + 268), STAR_GOLD, center=True)
            if p >= 1 and s.new_best:
                pulse = 0.75 + 0.25 * math.sin(k * 5)
                text(scr, self.font, "New best!", (W // 2, PY + 306), tuple(int(c * pulse) for c in INK), center=True)

        if s.level.learned:
            y = PY + 336
            for line in wrap(self.small, s.level.learned, PW - 70)[:2]:
                text(scr, self.small, line, (W // 2, y), QUIET, center=True)
                y += 19

        for dx, action in BUTTONS:
            self.draw_button(scr, W // 2 + dx, BTN_Y, action, self.hover == action, k)

    def draw_info_button(self, scr):
        """Round "i" in the top-right corner; it turns into an "x" while the info page is open."""
        hot = self.hover == "info"
        r = INFO_R + (2 if hot else 0)
        pygame.draw.circle(scr, STAR_EDGE, (INFO_X, INFO_Y + 3), r)
        pygame.draw.circle(scr, STAR_LIGHT if hot or self.showing_info else STAR_GOLD, (INFO_X, INFO_Y), r)
        pygame.draw.circle(scr, STAR_EDGE, (INFO_X, INFO_Y), r, 2)
        ink = PANEL_BG
        if self.showing_info:
            for sx in (-1, 1):
                pygame.draw.line(scr, ink, (INFO_X - 6, INFO_Y - 6 * sx), (INFO_X + 6, INFO_Y + 6 * sx), 4)
        else:
            pygame.draw.circle(scr, ink, (INFO_X, INFO_Y - 8), 3)
            pygame.draw.rect(scr, ink, (INFO_X - 2, INFO_Y - 3, 5, 13), border_radius=1)
        if hot:
            label = "Back" if self.showing_info else "Level info"
            text(scr, self.small, label, (INFO_X, INFO_Y + r + 13), QUIET, center=True)

    def draw_info(self, scr, k):
        """The info page: the goal, why the answer works, and one par solution."""
        s, lv = self.state, self.state.level
        fade = min(1.0, k / 0.2)
        def col(c):
            return tuple(int(PANEL_BG[i] + (c[i] - PANEL_BG[i]) * fade) for i in range(3))

        text(scr, self.head, "How this level works", (W // 2, PY + 42), col(INK), center=True)
        text(scr, self.small, f"LEVEL {lv.id}  -  {lv.name}", (W // 2, PY + 72), col(QUIET), center=True)

        steps = ",  ".join(describe_step(st, lv.qubits) for st in lv.solution)
        sections = [("GOAL", lv.intro), ("WHY IT WORKS", lv.explain or lv.learned),
                    (f"A PAR SOLUTION ({lv.par} gate{'s' if lv.par != 1 else ''})", steps)]
        x, y, bottom = PX + 34, PY + 96, BTN_Y - BTN_R - 12
        width = PW - 68
        for label, body in sections:
            if not body or y + 40 > bottom:
                continue
            text(scr, self.small, label, (x, y), col(STAR_GOLD))
            y += 18
            for line in wrap(self.info_font, body, width):
                if y + 18 > bottom:
                    break
                text(scr, self.info_font, line, (x, y), col(INK))
                y += 19
            y += 8

    def draw_button(self, scr, cx, cy, action, hot, k):
        r = BTN_R + (3 if hot else 0)
        pygame.draw.circle(scr, STAR_EDGE, (cx, cy + 4), r)
        pygame.draw.circle(scr, STAR_LIGHT if hot else STAR_GOLD, (cx, cy), r)
        pygame.draw.circle(scr, STAR_EDGE, (cx, cy), r, 3)
        ink = PANEL_BG
        if action == "map":                                   # list icon: dots and lines
            for row in (-10, 0, 10):
                pygame.draw.circle(scr, ink, (cx - 11, cy + row), 3)
                pygame.draw.line(scr, ink, (cx - 4, cy + row), (cx + 13, cy + row), 4)
        elif action == "retry":                               # circular arrow
            pygame.draw.arc(scr, ink, pygame.Rect(cx - 14, cy - 14, 28, 28), 0.6, 2 * math.pi - 0.2, 5)
            tip = (cx + 14 * math.cos(-0.6), cy + 14 * math.sin(-0.6))
            pygame.draw.polygon(scr, ink, [(tip[0] - 9, tip[1] - 4), (tip[0] + 6, tip[1] - 6), (tip[0] + 1, tip[1] + 8)])
        else:                                                 # fast-forward
            for off in (-9, 5):
                pygame.draw.polygon(scr, ink, [(cx + off - 5, cy - 11), (cx + off + 9, cy), (cx + off - 5, cy + 11)])
        label = {"map": "Map", "retry": "Retry", "next": "Next"}[action]
        text(scr, self.small, label, (cx, cy + r + 16), QUIET, center=True)

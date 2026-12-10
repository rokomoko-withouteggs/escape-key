"""Playable pygame-ce front end for The Clockwork Spire."""
from __future__ import annotations

import logging
import random
import sys
import time
from pathlib import Path

import pygame

from game.logic import BOSSES, FLOORS, RESIDENTS, GameState, award_achievement, check_answer, ending, gain_exp, puzzle_for, use_hint

WIDTH, HEIGHT = 960, 540
SAVE_PATH = Path("saves/slot1.json")


class SpireGame:
    def __init__(self, debug: bool = False) -> None:
        pygame.init()
        try:
            pygame.mixer.init()
        except pygame.error:
            logging.warning("Audio device unavailable; continuing silently")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
        pygame.display.set_caption("刻律の塔 ― The Clockwork Spire ―")
        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = self._font(25)
        self.small = self._font(19)
        self.title_font = self._font(42)
        self.debug = debug
        self.state = GameState(seed=random.randrange(1, 2**31))
        self.mode = "title"
        self.message = ""
        self.input_text = ""
        self.started = time.monotonic()
        self.combat_hp = 14
        self.combat_log = ""
        self.show_notes = False
        self.running = True
        self.lang_ja = self.font is not None
        if self.font is None:
            self.font = pygame.font.Font(None, 25)
            self.small = pygame.font.Font(None, 19)
            self.title_font = pygame.font.Font(None, 42)

    @staticmethod
    def _font(size: int) -> pygame.font.Font | None:
        candidates = [*Path("assets/fonts").glob("*.ttf"), *Path("assets/fonts").glob("*.otf")]
        candidates.extend(pygame.font.match_font(name) for name in ("noto sans cjk jp", "yugothic", "meiryo", "hiragino sans", "ipagothic"))
        for candidate in candidates:
            if candidate:
                try:
                    return pygame.font.Font(str(candidate), size)
                except (OSError, pygame.error):
                    continue
        return None

    def text(self, value: str, pos: tuple[int, int], color: tuple[int, int, int] = (235, 226, 196), font: pygame.font.Font | None = None) -> None:
        rendered = (font or self.font).render(value, True, color)
        self.canvas.blit(rendered, pos)

    def start_new(self) -> None:
        self.state = GameState(seed=random.randrange(1, 2**31))
        self.started = time.monotonic()
        self.mode = "explore"
        self.message = "懐中時計が逆回転し、見知らぬ塔の機関室で目を覚ました。"
        self.state.notes.append("塔の時間は止まっている。謎の答えは階を越えて記憶される。")

    def enter_floor(self, floor: int) -> None:
        self.state.floor = floor
        self.mode = "explore"
        self.message = f"{floor + 1}F「{FLOORS[floor]}」へ到着。住人 {RESIDENTS[floor]} が同じ一刻を繰り返している。"
        self.state.play_seconds = int(time.monotonic() - self.started)
        self.state.save(SAVE_PATH)

    def draw(self) -> None:
        self.canvas.fill((24, 28, 38) if self.state.solved[self.state.floor] else (58, 48, 39))
        pygame.draw.rect(self.canvas, (90, 75, 55), (40, 35, 880, 470), 3)
        pygame.draw.rect(self.canvas, (39, 43, 52), (60, 65, 840, 410))
        # Procedurally drawn pixel-art room, gearwork and hero.
        for x in range(80, 890, 64):
            pygame.draw.line(self.canvas, (48, 52, 59), (x, 65), (x, 475), 1)
        for y in range(75, 475, 48):
            pygame.draw.line(self.canvas, (48, 52, 59), (60, y), (900, y), 1)
        pygame.draw.circle(self.canvas, (183, 142, 70), (790, 195), 47, 5)
        pygame.draw.circle(self.canvas, (183, 142, 70), (790, 195), 24, 4)
        pygame.draw.circle(self.canvas, (212, 185, 113), (245, 300), 11)
        pygame.draw.rect(self.canvas, (69, 118, 151), (235, 310, 20, 34))
        pygame.draw.rect(self.canvas, (116, 88, 60), (680, 330, 95, 55))
        pygame.draw.rect(self.canvas, (161, 122, 57), (705, 344, 28, 26))
        pygame.draw.rect(self.canvas, (117, 91, 58), (60, 65, 840, 410), 4)
        if self.mode == "title":
            self.text("刻律の塔", (315, 115), (225, 190, 105), self.title_font)
            self.text("THE CLOCKWORK SPIRE", (310, 170), font=self.small)
            self.text("Z / ENTER: はじめる    L: ロード    ESC: 終了", (245, 405))
            self.text("時計塔の謎を解き、止まった時間から脱出せよ。", (240, 450), font=self.small)
        else:
            self.text(f"{self.state.floor + 1}F  {FLOORS[self.state.floor]}", (82, 78), (230, 194, 110))
            self.text(f"Lv.{self.state.player.level}  HP {self.state.player.hp}/{self.state.player.max_hp}  刻力 {self.state.player.mp}/{self.state.player.max_mp}", (82, 110), font=self.small)
            panel = pygame.Rect(55, 390, 850, 105)
            pygame.draw.rect(self.canvas, (18, 21, 29), panel)
            pygame.draw.rect(self.canvas, (130, 113, 79), panel, 2)
            if self.mode == "explore":
                self.text(self.message, (72, 402), font=self.small)
                self.text("Z: 調べる/パズル    H: ヒント    N: メモ    S: セーブ    ↑/↓: 階段", (72, 434), font=self.small)
                self.text("X: 戦闘開始（ボス）   R: 住人を助ける   Q: 隠し謎", (72, 464), font=self.small)
                clue = puzzle_for(self.state.seed, self.state.floor)[0]
                self.text(clue[:66], (95, 230), (205, 200, 156), self.small)
            elif self.mode == "puzzle":
                self.text("答えを入力して Z / ENTER（ESCで戻る）", (72, 402), font=self.small)
                self.text(self.input_text + "▌", (72, 442), (240, 204, 100))
            elif self.mode == "combat":
                self.text(f"{BOSSES[self.state.floor]}  HP {self.combat_hp}    {self.combat_log}", (72, 402), font=self.small)
                self.text("1: 攻撃   2: 修理   3: 防御   4: 時戻し", (72, 442), font=self.small)
            elif self.mode == "notes":
                self.text("記憶のメモ帳（ESCで戻る）", (72, 402), font=self.small)
                for i, note in enumerate(self.state.notes[-2:]):
                    self.text(note[:76], (72, 432 + i * 25), font=self.small)
            elif self.mode == "ending":
                self.text(f"{ending(self.state)} ― 脱出成功！", (72, 402), (240, 204, 100))
                self.text(f"プレイ {self.state.play_seconds}秒 / ヒント {self.state.hints_used} / 巻戻し {self.state.rewinds} / 発見 {sum(self.state.hidden)}/5", (72, 444), font=self.small)
                self.text("Z: タイトルへ", (72, 473), font=self.small)
        if self.debug:
            self.text(f"DEBUG seed={self.state.seed} floor={self.state.floor} flags={self.state.solved}", (70, 355), (150, 210, 150), self.small)
        display = pygame.display.get_surface()
        if display:
            scaled = pygame.transform.scale(self.canvas, display.get_size())
            display.blit(scaled, (0, 0))
            pygame.display.flip()

    def solve_floor(self, answer: str) -> None:
        floor = self.state.floor
        if check_answer(self.state.seed, floor, answer):
            self.state.solved[floor] = True
            self.state.residents[floor] = True
            self.state.notes.append(f"{floor + 1}Fの時刻断片を発見。住人の時間が動き出した。")
            self.message = f"謎が解けた！ {RESIDENTS[floor]} の時間が動き出した。"
            award_achievement(self.state, "時の解読者")
            self.mode = "explore"
            if floor == 4:
                self.state.play_seconds = int(time.monotonic() - self.started)
                self.mode = "ending"
            else:
                self.state.floor += 1
                self.enter_floor(self.state.floor)
        else:
            self.message = "違うようだ。刻印をもう一度確かめよう。"
            self.state.rewinds += 1
        self.input_text = ""

    def handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
        if event.type == pygame.VIDEORESIZE:
            self.screen = pygame.display.set_mode(event.size, pygame.RESIZABLE)
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_ESCAPE:
            if self.mode == "title":
                self.running = False
            elif self.mode in ("puzzle", "notes"):
                self.mode = "explore"
            return
        if self.mode == "title":
            if event.key in (pygame.K_z, pygame.K_RETURN):
                self.start_new()
            elif event.key == pygame.K_l and SAVE_PATH.exists():
                try:
                    self.state = GameState.load(SAVE_PATH)
                    self.started = time.monotonic() - self.state.play_seconds
                    self.mode = "explore"
                except (OSError, ValueError, TypeError) as error:
                    self.message = f"ロードできません: {error}"
            return
        if self.mode == "puzzle":
            if event.key in (pygame.K_RETURN, pygame.K_z):
                self.solve_floor(self.input_text)
            elif event.key == pygame.K_BACKSPACE:
                self.input_text = self.input_text[:-1]
            elif event.unicode and event.unicode.isprintable() and len(self.input_text) < 30:
                self.input_text += event.unicode
            return
        if self.mode == "combat":
            if event.key in (pygame.K_1, pygame.K_z):
                self.combat_hp -= max(1, self.state.player.attack - 2)
                self.combat_log = "歯車の一撃！"
            elif event.key == pygame.K_2 and self.state.player.mp:
                self.state.player.mp -= 1
                self.state.player.hp = min(self.state.player.max_hp, self.state.player.hp + 10)
                self.combat_log = "修理で回復した。"
            elif event.key == pygame.K_3:
                self.state.player.hp = min(self.state.player.max_hp, self.state.player.hp + 2)
                self.combat_log = "防御姿勢をとった。"
            elif event.key == pygame.K_4 and self.state.player.mp:
                self.state.player.mp -= 1
                self.state.rewinds += 1
                self.combat_log = "時戻し！敵のターンを無効化。"
                return
            if self.combat_hp <= 0:
                self.combat_log = "ボスを撃破！"
                gain_exp(self.state, 20)
                self.state.solved[self.state.floor] = True
                self.mode = "explore"
                self.message = "ボスの弱点が開いた。Zで謎を解き、階を進もう。"
                self.combat_hp = 14
            elif self.combat_log != "時戻し！敵のターンを無効化。":
                self.state.player.hp = max(0, self.state.player.hp - 3)
                if self.state.player.hp == 0:
                    self.state.player.hp = self.state.player.max_hp
                    self.state.rewinds += 1
                    self.combat_hp = 14
                    self.message = "懐中時計が巻き戻り、ボス戦の前に戻った。"
            return
        if self.mode == "ending":
            if event.key in (pygame.K_z, pygame.K_RETURN):
                self.mode = "title"
            return
        if self.mode == "notes":
            self.mode = "explore"
            return
        if event.key == pygame.K_z:
            if self.state.solved[self.state.floor]:
                self.mode = "puzzle"
            else:
                self.mode = "puzzle"
            self.input_text = ""
        elif event.key == pygame.K_h:
            if use_hint(self.state):
                self.message = puzzle_for(self.state.seed, self.state.floor)[2]
            else:
                self.message = "刻力が足りず、ヒントを使えない。"
        elif event.key == pygame.K_n:
            self.mode = "notes"
        elif event.key == pygame.K_s:
            self.state.play_seconds = int(time.monotonic() - self.started)
            self.state.save(SAVE_PATH)
            self.message = "オートセーブに記録した。"
        elif event.key == pygame.K_x:
            self.mode = "combat"
            self.combat_hp = 14 + self.state.floor * 4
            self.combat_log = f"{BOSSES[self.state.floor]}が現れた！"
        elif event.key == pygame.K_r:
            self.state.residents[self.state.floor] = True
            self.message = f"{RESIDENTS[self.state.floor]}と話した。時を動かすには階の謎を解こう。"
        elif event.key == pygame.K_q:
            self.state.hidden[self.state.floor] = True
            self.state.notes.append(f"{self.state.floor + 1}Fの隠し刻印を記録した。")
            award_achievement(self.state, "秘密の刻印")
            self.message = "壁の裏に隠された刻印を発見した。"
        elif event.key in (pygame.K_UP, pygame.K_DOWN):
            self.enter_floor(max(0, min(4, self.state.floor + (-1 if event.key == pygame.K_UP else 1))))

    def run(self) -> None:
        while self.running:
            for event in pygame.event.get():
                self.handle(event)
            self.draw()
            self.clock.tick(60)
        pygame.quit()


def main() -> None:
    logging.basicConfig(filename="logs/game.log", level=logging.ERROR)
    debug = "--debug" in sys.argv
    try:
        SpireGame(debug).run()
    except Exception:
        logging.exception("Unhandled game exception")
        pygame.quit()
        raise


if __name__ == "__main__":
    main()

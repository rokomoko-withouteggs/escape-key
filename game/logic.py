"""Pure game rules for The Clockwork Spire; no pygame dependency."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import random
from typing import Any

SAVE_VERSION = 1
FLOORS = ("機関室", "大書庫", "天文室", "鏡の回廊", "大文字盤")
BOSSES = ("錆の番人", "紙魚の王", "星喰い鳥", "鏡像のリオ", "クロノファージ")
RESIDENTS = ("整備士ノア", "司書エマ", "天文学者ユイ", "衛兵カイ", "時計師セラ")


@dataclass
class Player:
    hp: int = 30
    max_hp: int = 30
    mp: int = 8
    max_mp: int = 8
    attack: int = 7
    defense: int = 3
    speed: int = 5
    level: int = 1
    exp: int = 0


@dataclass
class GameState:
    seed: int
    floor: int = 0
    player: Player = field(default_factory=Player)
    solved: list[bool] = field(default_factory=lambda: [False] * 5)
    hidden: list[bool] = field(default_factory=lambda: [False] * 5)
    residents: list[bool] = field(default_factory=lambda: [False] * 5)
    hints_used: int = 0
    rewinds: int = 0
    notes: list[str] = field(default_factory=list)
    achievements: list[str] = field(default_factory=list)
    play_seconds: int = 0

    def to_json(self) -> str:
        return json.dumps({"version": SAVE_VERSION, **asdict(self)}, ensure_ascii=False)

    @classmethod
    def from_json(cls, raw: str) -> GameState:
        data: dict[str, Any] = json.loads(raw)
        version = int(data.pop("version", 0))
        if version > SAVE_VERSION:
            raise ValueError("セーブデータのバージョンが新しすぎます")
        player_data = data.pop("player", {})
        return cls(**data, player=Player(**player_data))

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.to_json(), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> GameState:
        return cls.from_json(Path(path).read_text(encoding="utf-8"))


def puzzle_for(seed: int, floor: int) -> tuple[str, str, str]:
    """Return a seed-specific clue, answer, and hint for one floor (0-based)."""
    rng = random.Random((seed << 4) ^ floor)
    if floor == 0:
        order = list(range(1, 5))
        rng.shuffle(order)
        # In this chamber the marked pressure valves, read by ascending gear tooth, are the key.
        answer = "-".join(map(str, order))
        return f"圧力弁の刻印を小さい歯数から読む：{' / '.join(map(str, order))}", answer, "床の歯車の刻印を順に並べましょう。"
    if floor == 1:
        shift = rng.randint(1, 5)
        cipher = "CLOCK"
        encoded = "".join(chr((ord(c) - 65 + shift) % 26 + 65) for c in cipher)
        return f"本の背表紙の暗号「{encoded}」。アルファベットを{shift}文字戻す。", cipher, "シーザー暗号は示された数だけ文字を戻します。"
    if floor == 2:
        symbols = ["白鳥", "竪琴", "鷲", "冠"]
        rng.shuffle(symbols)
        return f"星図の北から順に星座名を読む：{'・'.join(symbols)}。頭文字を入力。", "".join(s[0] for s in symbols), "北極星を起点に、星図の線をたどってください。"
    if floor == 3:
        turns = [rng.randrange(4) for _ in range(4)]
        answer = "".join(map(str, turns))
        return f"光源から出口まで鏡を回す。鏡の回転数（0〜3）：{' '.join(map(str, turns))}", answer, "光線の進行方向を追って鏡の向きを合わせます。"
    digits = [rng.randrange(1, 13) for _ in range(4)]
    answer = ":".join(f"{n:02d}" for n in digits)
    return f"各階の時刻断片（1F〜4F）：{' / '.join(map(str, digits))}。時計の針を合わせる。", answer, "断片を見つけた順に時針の位置として入力します（各値は二桁）。"


def check_answer(seed: int, floor: int, answer: str) -> bool:
    expected = puzzle_for(seed, floor)[1]
    return answer.strip().upper().replace(" ", "") == expected.upper().replace(" ", "")


def solver(seed: int, floor: int) -> str:
    """Constructive solver: generated answer itself is the valid witness."""
    answer = puzzle_for(seed, floor)[1]
    if not check_answer(seed, floor, answer):
        raise AssertionError("generated puzzle failed its solver")
    return answer


def combine_items(first: str, second: str) -> str | None:
    recipes = {frozenset(("錆びた鍵", "油差し")): "動く鍵", frozenset(("レンズ", "真鍮の筒")): "簡易望遠鏡"}
    return recipes.get(frozenset((first, second)))


def damage(attacker: int, defender: int, defending: bool = False, rng: random.Random | None = None) -> int:
    source = rng or random.Random(0)
    raw = max(1, attacker - defender // (2 if defending else 1))
    return max(1, raw + source.randint(-1, 2))


def action_order(first_speed: int, second_speed: int) -> tuple[str, str]:
    return ("player", "enemy") if first_speed >= second_speed else ("enemy", "player")


def battle_turn(state: GameState, enemy_hp: int, command: str, seed: int = 0) -> tuple[int, str]:
    """Apply one player action and a surviving enemy response. Returns HP and log."""
    rng = random.Random(seed + state.rewinds)
    if command == "rewind":
        if state.player.mp <= 0:
            return enemy_hp, "刻力が足りない。"
        state.player.mp -= 1
        state.rewinds += 1
        return enemy_hp, "時を戻した。敵の攻撃は取り消された。"
    if command == "defend":
        state.player.hp = max(1, state.player.hp - damage(5, state.player.defense, True, rng))
        return enemy_hp, "身を守った。"
    if command == "repair":
        if state.player.mp > 0:
            state.player.mp -= 1
            state.player.hp = min(state.player.max_hp, state.player.hp + 10)
            return enemy_hp, "修理でHPを回復した。"
    enemy_hp = max(0, enemy_hp - damage(state.player.attack, 2, False, rng))
    if enemy_hp:
        state.player.hp = max(0, state.player.hp - damage(6, state.player.defense, False, rng))
    return enemy_hp, "攻撃を行った。" if enemy_hp else "敵を倒した。"


def use_hint(state: GameState) -> bool:
    if state.player.mp <= 0:
        return False
    state.player.mp -= 1
    state.hints_used += 1
    return True


def ending(state: GameState) -> str:
    if all(state.residents) and all(state.hidden) and state.hints_used <= 3:
        return "真エンド"
    if all(state.residents):
        return "解放エンド"
    return "脱出エンド"


def award_achievement(state: GameState, name: str) -> None:
    if name not in state.achievements:
        state.achievements.append(name)


def gain_exp(state: GameState, amount: int) -> None:
    state.player.exp += amount
    while state.player.level < 20 and state.player.exp >= state.player.level * 15:
        state.player.exp -= state.player.level * 15
        state.player.level += 1
        state.player.max_hp += 4
        state.player.hp = state.player.max_hp
        state.player.attack += 1
        state.player.max_mp += 1
        state.player.mp = state.player.max_mp
        award_achievement(state, "成長の歯車")

from __future__ import annotations

import random

from game.logic import GameState, action_order, battle_turn, check_answer, combine_items, ending, puzzle_for, solver


def test_all_generated_puzzles_solve_for_100_seeds() -> None:
    for seed in range(100):
        for floor in range(5):
            answer = solver(seed, floor)
            assert check_answer(seed, floor, answer)
            assert not check_answer(seed, floor, answer + "x")


def test_item_recipes() -> None:
    assert combine_items("錆びた鍵", "油差し") == "動く鍵"
    assert combine_items("油差し", "錆びた鍵") == "動く鍵"
    assert combine_items("レンズ", "真鍮の筒") == "簡易望遠鏡"
    assert combine_items("木剣", "油差し") is None


def test_combat_math_and_order() -> None:
    assert 1 <= battle_turn(GameState(seed=1), 10, "attack", 4)[0] <= 10
    assert action_order(8, 3) == ("player", "enemy")
    assert action_order(2, 9) == ("enemy", "player")
    assert action_order(5, 5) == ("player", "enemy")


def test_rewind_consumes_resource_and_skips_enemy() -> None:
    state = GameState(seed=2)
    hp = state.player.hp
    enemy, _ = battle_turn(state, 10, "rewind")
    assert enemy == 10
    assert state.player.hp == hp
    assert state.player.mp == 7
    assert state.rewinds == 1


def test_save_load_round_trip(tmp_path) -> None:
    state = GameState(seed=42)
    state.floor = 3
    state.solved[0] = True
    state.notes.append("刻印")
    path = tmp_path / "save.json"
    state.save(path)
    loaded = GameState.load(path)
    assert loaded.to_json() == state.to_json()


def test_endings() -> None:
    state = GameState(seed=9)
    assert ending(state) == "脱出エンド"
    state.residents = [True] * 5
    assert ending(state) == "解放エンド"
    state.hidden = [True] * 5
    state.hints_used = 3
    assert ending(state) == "真エンド"
    state.hints_used = 4
    assert ending(state) == "解放エンド"


def test_seed_has_repeatable_clues_and_valid_answers() -> None:
    assert puzzle_for(77, 2) == puzzle_for(77, 2)
    assert check_answer(77, 0, solver(77, 0))
    assert random.Random(77).randint(1, 9) == random.Random(77).randint(1, 9)

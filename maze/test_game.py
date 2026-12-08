import math
"""Game 상태 흐름 자동 테스트 (화면 없이): python maze/test_game.py"""
import os
import random
import sys

os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(__file__))
from main import (Game, stage_params, PLAYER_STEP, GRACE, InputBuffer, KEY_DIRS, FINAL_STAGE, REF_PLAYER_STEP,
                  HUMAN_STEP, HUMAN_DELAY, slack_window, Item, item_kinds, RESPAWN_TIME, Mover, ARROW_PER_ITEM, ARROW_MAX, FIRE_COOLDOWN, patrol_count, PATROL_START_MIN, PATROL_EXIT_MIN, PATROL_CROSS_MAX, PATROL_MAX_DELAY, PATROL_RESPAWN_CLEAR, PATROL_LEN, GUARD_DETECT, GUARD_LOSE, ROLE_ORDER, is_night, flash_radius, record_line, SHIELD_GRACE, SHIELD_FROM, stage_keys, KEY_FROM, ITEM_RESPAWN_TIME, ITEM_RESPAWN_FAR, BOMB_FROM, BOMB_MAX, BOMB_RANGE, BOMB_RADIUS)
import pygame
from logic import route_delay, patrol_index, patrol_steps_at, chain_route, is_floor, place_items, distances_from, bfs_distances, route_nodes, astar, safe_path_exists, shortest_routes_safe, route_slack, chaser_slack_map, generate_maze, farthest_floor


def run(game, policy, limit=120.0, dt=1 / 60):
    t = 0.0
    while game.state == "play" and t < limit:
        game.update(dt, policy(game))
        t += dt
    return t


def idle(game):
    return None


def walk_to_exit(game):
    path = astar(game.grid, game.player.pos, game.exit)
    if len(path) < 2:
        return None
    return (path[1][0] - path[0][0], path[1][1] - path[0][1])


def test_idle_player_gets_caught():
    for seed in range(20):
        g = Game(random.Random(seed))
        g.state = "play"
        run(g, idle)
        assert g.state == "over", f"seed {seed}"
        assert all(len(p) >= 1 for p in g.death_paths)


def test_chaser_never_starts_adjacent_or_on_solution():
    for seed in range(50):
        for stage in (1, 4, 8):
            g = Game(random.Random(seed))
            g.stage = stage
            g.start_stage()
            from logic import chain_route
            sol = set(chain_route(g.grid, [(1, 1), *g.key_order[:g.protect_keys], g.exit]))   # 지켜 주는 구간의 경로
            for c in g.chasers:
                if c.role == "patrol":
                    continue        # 순찰형은 길을 건너는 자리에 있을 수 있다(기다리면 지나감)
                assert c.pos not in sol and c.pos != g.exit


def test_runner_reaches_exit_or_is_caught_and_stage_advances():
    cleared = 0
    for seed in range(40):
        g = Game(random.Random(seed))
        g.state = "play"
        run(g, walk_to_exit)
        assert g.state in ("clear", "over")
        if g.state == "clear":
            cleared += 1
            g.next_stage()
            assert g.stage == 2 and g.state == "play"
    print(f"  (직진 로봇 1단계 탈출 {cleared}/40)")
    assert cleared > 0


def slack_of(g):
    """추격자 배치가 보장한 경로(시작 → 열쇠 protect_keys개 → 출구)에서의 여유(초)."""
    hunters = [c.pos for c in g.chasers if c.role != "patrol"]      # 순찰형은 쫓지 않으니 여유 계산에서 뺀다
    return route_slack(g.grid, (1, 1), g.exit, hunters,
                       HUMAN_STEP, g.chaser_step, GRACE, HUMAN_DELAY + g.patrol_delay, via=g.key_order[:g.protect_keys])


def test_every_stage_is_fair_for_a_normal_human():
    """1~10단계 모두: 1.5초 뒤 출발, 칸당 0.15초로 가는 사람이 '보장된 경로'에서 잡히지 않는다(여유 >= 단계별 하한).
    열쇠가 없거나 1개인 단계(1~6단계)는 열쇠를 모두 거치는 전체 경로가 보장되어야 한다."""
    too_tight = 0
    total = 0
    for stage in range(1, 11):
        lo, hi = slack_window(stage)
        for seed in range(40):
            g = Game(random.Random(seed * 5 + stage))
            g.stage = stage
            g.start_stage()
            total += 1
            if stage <= 6:
                assert g.protect_keys == g.key_total, (stage, seed)   # 열쇠 0~1개: 전체 경로 보장
            if slack_of(g) < lo - 1e-9:
                too_tight += 1
    print(f"  (사람 기준으로 빠듯한 판 {too_tight}/{total})")
    assert too_tight == 0


def test_chasers_do_not_start_bunched_up():
    """추격자들은 모두 서로 걸어서 경로 길이를 n등분한 만큼(최소 10칸) 떨어져 출발한다 (한 덩어리로 쫓지 않게)."""
    bad = total = 0
    for stage in (4, 7, 10, 13):
        for seed in range(30):
            g = Game(random.Random(seed * 3 + stage))
            g.stage = stage
            g.start_stage()
            hunters = [c for c in g.chasers if c.role != "patrol"]
            n = len(hunters)
            need = max(10, int(0.7 * len(route_nodes(g.grid, (1, 1), g.exit)) / n))
            ok = True
            for i, a in enumerate(hunters[:-1]):
                reach = bfs_distances(g.grid, a.pos)
                ok &= all(reach[b.pos] >= need for b in hunters[i + 1:])
            total += 1
            bad += not ok
    print(f"  (붙어 시작한 판 {bad}/{total})")
    assert bad <= total * 0.05  # 드문 대비책 경우만 허용


def test_slack_map_matches_brute_force():
    rng = random.Random(7)
    for _ in range(25):
        g = generate_maze(rng.randint(5, 14), rng.randint(5, 10), rng)
        ex = farthest_floor(g, (1, 1))
        cs = rng.choice([0.3, 0.22, 0.16])
        smap, route = chaser_slack_map(g, (1, 1), ex, HUMAN_STEP, cs, GRACE, HUMAN_DELAY)
        off = [p for p in smap if p not in route]
        for p in rng.sample(off, min(4, len(off))):
            brute = route_slack(g, (1, 1), ex, [p], HUMAN_STEP, cs, GRACE, HUMAN_DELAY)
            assert abs(smap[p] - brute) < 1e-9, (p, smap[p], brute)


def test_difficulty_ramps_with_stage():
    """단계가 오를수록 사람 기준 여유가 줄어든다 (너무 쉬운 판이 후반에 나오지 않는다)."""
    import statistics
    med = {}
    for stage in (1, 4, 7, 10):
        vals = []
        for seed in range(30):
            g = Game(random.Random(seed))
            g.stage = stage
            g.start_stage()
            vals.append(slack_of(g))
        med[stage] = statistics.median(vals)
        lo, hi = slack_window(stage)
        assert max(vals) <= hi + 1e-9 + 1.0, (stage, max(vals), hi)  # 대비책이 쓰였을 때만 약간 넘을 수 있음
    print("  (여유 중앙값: " + ", ".join(f"{k}단계 {v:.1f}초" for k, v in med.items()) + ")")
    assert med[1] > med[4] > med[7] >= med[10] - 0.3


def test_safe_path_detects_blocked_corridor():
    # 일직선 복도: 추격자가 출구 쪽에 서 있으면 안전한 길이 없다
    g = [[1] * 12, [1] + [0] * 10 + [1], [1] * 12]
    assert safe_path_exists(g, (1, 1), (10, 1), [(5, 1)], 0.11, 0.3, 2.0) is False
    assert safe_path_exists(g, (1, 1), (10, 1), [(10, 1)], 0.11, 0.3, 2.0) is False


def make_corridor_game():
    """ㄱ자 복도: (1,1)에서 오른쪽으로 가다 (4,1)에서 아래로 꺾는다."""
    g = Game(random.Random(0))
    g.state = "play"
    g.grid = [[1] * 7, [1, 0, 0, 0, 0, 1, 1], [1, 1, 1, 1, 0, 1, 1], [1, 1, 1, 1, 0, 1, 1], [1] * 7]
    g.player.pos = g.player.prev = (1, 1)
    g.chasers = []
    g.exit = (4, 3)
    g.grace = 99
    g.player_timer = 0.0
    return g


RIGHT, DOWN = KEY_DIRS[pygame.K_RIGHT], KEY_DIRS[pygame.K_DOWN]


def test_blocked_turn_key_does_not_stop_player():
    """오른쪽으로 가는 중 아래 키를 미리 눌러도(아직 벽) 멈추지 않고 직진해야 한다."""
    g = make_corridor_game()
    g.update(0.2, [DOWN, RIGHT])
    assert g.player.pos == (2, 1), g.player.pos


def test_early_turn_is_remembered_and_executed_at_junction():
    g = make_corridor_game()
    buf = InputBuffer()
    held = {pygame.K_RIGHT: True, pygame.K_DOWN: False}
    buf.keydown(pygame.K_RIGHT)
    positions = []
    for i in range(40):
        if i == 12:  # 모퉁이보다 이른 시점(아직 아래는 벽)에 아래 키를 누르고 계속 누름
            buf.keydown(pygame.K_DOWN)
            held[pygame.K_DOWN] = True
        buf.tick(1 / 60)
        g.update(1 / 60, buf.candidates(held))
        buf.moved(g.last_move_dir)
        positions.append(g.player.pos)
        if g.state != "play":
            break
    assert g.state == "clear", positions[-1]


def test_tapped_turn_before_junction_is_not_lost():
    """모퉁이 직전에 아래 키를 톡 치고 바로 떼도 모퉁이에서 한 칸 꺾여야 한다."""
    g = make_corridor_game()
    buf = InputBuffer()
    held = {pygame.K_RIGHT: True, pygame.K_DOWN: False}
    buf.keydown(pygame.K_RIGHT)
    turned = False
    for i in range(40):
        if i == 12:
            buf.keydown(pygame.K_DOWN)  # 눌렀다가 바로 뗌 (held는 False 그대로)
        buf.tick(1 / 60)
        g.update(1 / 60, buf.candidates(held))
        buf.moved(g.last_move_dir)
        turned = turned or g.player.pos == (4, 2)
    assert turned


def test_no_keys_pressed_does_not_crash():
    """키를 아무것도 안 눌렀을 때(None, 빈 목록)도 안 죽어야 한다 — 시작 직후 실제로 발생한 버그."""
    for empty in (None, [], ()):
        g = make_corridor_game()
        g.update(0.5, empty)
        assert g.player.pos == (1, 1)
    # 실제 main 루프와 같은 방식: 제목 화면 → 시작 → 키 없이 진행
    buf = InputBuffer()
    g = Game(random.Random(1))
    g.update(1 / 60, buf.candidates({k: False for k in KEY_DIRS}))
    g.state = "play"
    for _ in range(300):
        buf.tick(1 / 60)
        g.update(1 / 60, buf.candidates({k: False for k in KEY_DIRS}))
        buf.moved(g.last_move_dir)


def test_buffered_turn_expires():
    buf = InputBuffer()
    buf.keydown(pygame.K_DOWN)
    buf.tick(0.35)
    assert buf.queued is None


def test_chaser_speed_scales_with_player_speed():
    """추격자는 플레이어보다 항상 일정 비율 이상 느려야 한다 (플레이어를 늦춰도 따돌릴 수 있는 정도 유지)."""
    for stage in (1, 5, 9, 15):
        ratio = stage_params(stage)[3] / PLAYER_STEP
        ref = max(0.15, 0.30 - 0.02 * (stage - 1)) / REF_PLAYER_STEP
        assert abs(ratio - ref) < 1e-9, (stage, ratio, ref)
    assert stage_params(FINAL_STAGE)[3] / PLAYER_STEP >= 1.3


def test_final_stage_ends_game_and_counts_total_time():
    g = Game(random.Random(2))
    g.state = "play"
    g.stage = FINAL_STAGE - 1
    g.start_stage()
    # 출구 바로 옆에 두고 한 칸 이동시켜 클리어
    g.chasers = []
    g.keys_got = g.key_total          # 열쇠는 다 모은 상태로 (출구가 열려 있어야 클리어)
    path = astar(g.grid, g.player.pos, g.exit)
    g.player.pos = g.player.prev = path[-2]
    g.elapsed = 12.5
    g.update(0.01, (path[-1][0] - path[-2][0], path[-1][1] - path[-2][1]))
    assert g.state == "clear" and abs(g.total_time - 12.51) < 1e-6
    g.next_stage()
    assert g.stage == FINAL_STAGE
    g.chasers = []
    g.keys_got = g.key_total
    path = astar(g.grid, g.player.pos, g.exit)
    g.player.pos = g.player.prev = path[-2]
    g.elapsed = 20.0
    g.update(0.01, (path[-1][0] - path[-2][0], path[-1][1] - path[-2][1]))
    assert g.state == "win", g.state
    assert abs(g.total_time - (12.51 + 20.01)) < 1e-6
    g.restart()
    assert g.stage == 1 and g.state == "play" and g.total_time == 0.0


def test_items_are_placed_on_valid_off_route_tiles():
    for stage in (1, 3, 6, 10):
        for seed in range(25):
            g = Game(random.Random(seed * 11 + stage))
            g.stage = stage
            g.start_stage()
            kinds = item_kinds(stage)
            assert sorted(i.kind for i in g.items) == sorted(kinds + ["key"] * stage_keys(stage)), (stage, seed)
            from logic import chain_route
            route = set(chain_route(g.grid, [(1, 1), *g.key_order, g.exit]))   # 열쇠를 거치는 전체 경로
            off = distances_from(g.grid, route)
            taken = [(1, 1), g.exit] + [c.pos for c in g.chasers if c.role != "patrol"]
            for it in g.items:
                assert g.grid[it.pos[1]][it.pos[0]] == 0          # 길 위
                assert it.pos not in taken                          # 시작·출구·추격자와 안 겹침
                if it.kind == "key":
                    continue                                        # 열쇠는 일부러 먼 곳에 두므로 경로 조건은 따로 본다
                assert it.pos not in route                          # 열쇠를 거치는 경로와 안 겹침
                assert off[it.pos] >= 1                             # 돌아가야 먹을 수 있음
            assert len({i.pos for i in g.items}) == len(g.items)    # 서로 겹치지 않음


def test_respawned_chaser_appears_far_from_player():
    g = Game(random.Random(5))
    g.stage = 6
    g.start_stage()
    g.state = "play"
    g.chasers.pop()
    g.respawns = [0.01]
    g.update(0.05, None)
    assert len(g.chasers) == stage_params(6)[2] + patrol_count(6)
    new = g.chasers[-1]
    assert bfs_distances(g.grid, g.player.pos)[new.pos] >= 20


def test_item_kinds_by_stage():
    assert SHIELD_FROM == 3
    assert item_kinds(1) == [] and item_kinds(2) == ["arrow"] and item_kinds(3) == ["arrow", "shield"]
    assert item_kinds(4) == ["arrow", "arrow", "shield"] and BOMB_FROM == 5
    assert item_kinds(5) == ["arrow", "arrow", "shield", "bomb"] and item_kinds(10) == item_kinds(5)


def shield_game():
    """일직선 복도: 플레이어 (1,1), 추격자 (3,1). 추격자가 곧 닿는다."""
    g = make_corridor_game()                   # grace=99: 추격자는 제자리, 닿는 순간은 테스트가 직접 만든다
    g.chasers = [Mover((3, 1))]
    return g


def test_shield_pickup_and_block_one_catch_then_brief_invulnerability():
    g = shield_game()
    g.items = [Item("shield", (2, 1))]
    g.update(0.01, RIGHT)                      # (2,1)로 이동해 방패를 먹음
    assert g.player.pos == (2, 1) and g.shield and g.items == []
    g.chasers[0].move_to((2, 1))               # 추격자가 같은 칸으로 와서 닿음
    assert g.resolve_collisions() is False and g.state == "play"   # 방패가 막아 줌
    assert g.shield is False and abs(g.shield_left - SHIELD_GRACE) < 1e-9
    assert g.resolve_collisions() is False and g.state == "play"   # 무적 시간 중에는 같은 칸이어도 안 잡힘
    g.update(SHIELD_GRACE + 0.05, None)                            # 가만히 있으면 무적이 끝난 뒤 잡힘
    assert g.shield_left == 0.0
    assert g.resolve_collisions() is True and g.state == "over"


def test_without_shield_touch_is_game_over_and_shield_resets_each_stage():
    g = shield_game()
    g.chasers[0].move_to(g.player.pos)
    assert g.resolve_collisions() is True and g.state == "over"
    g2 = shield_game()
    g2.shield, g2.shield_left = True, 0.7
    g2.start_stage()
    assert g2.shield is False and g2.shield_left == 0.0            # 단계가 바뀌면 방패 초기화


def test_shield_is_never_stacked():
    g = shield_game()
    g.items = [Item("shield", (2, 1)), Item("shield", (3, 1))]
    g.chasers = []
    g.update(0.01, RIGHT)
    g.player_timer = 0.0
    g.update(0.01, RIGHT)
    assert g.shield is True and g.items == []                       # 두 개를 먹어도 하나만 든다(두 번 막지 않음)
    g.chasers = [Mover(g.player.pos)]
    assert g.resolve_collisions() is False
    g.shield_left = 0.0
    assert g.resolve_collisions() is True


def test_key_counts_by_stage_and_items_are_placed():
    assert [stage_keys(n) for n in range(1, 11)] == [0, 0, 1, 1, 1, 1, 2, 2, 2, 2] and KEY_FROM == 3
    for stage in (2, 3, 6, 7, 10):
        for seed in range(6):
            g = Game(random.Random(seed))
            g.stage = stage
            g.start_stage()
            keys = [i.pos for i in g.items if i.kind == "key"]
            assert len(keys) == stage_keys(stage) == g.key_total and g.keys_got == 0, (stage, seed)
            assert len(set(keys)) == len(keys) and all(is_floor(g.grid, k) and k != g.exit and k != (1, 1) for k in keys)
            assert g.exit_open() == (stage_keys(stage) == 0)


def test_exit_is_locked_until_all_keys_are_collected():
    g = make_corridor_game()                   # (1,1)→오른쪽 (4,1)→아래 (4,3)=출구
    g.items = [Item("key", (3, 1))]
    g.key_total, g.keys_got = 1, 0
    g.chasers = []
    path = [RIGHT, RIGHT, RIGHT, DOWN, DOWN]
    seen_locked_exit = False
    for i, d in enumerate(path):
        g.player_timer = 0.0
        g.update(0.01, d)
        if i == 1:
            assert g.keys_got == 1 and g.exit_open() and g.items == []     # (3,1)에서 열쇠를 먹으면 열림
    assert g.state in ("clear", "win") and g.player.pos == (4, 3)
    h = make_corridor_game()                   # 열쇠 없이 출구에 서도 클리어되지 않는다
    h.items = [Item("key", (3, 1))]
    h.key_total, h.keys_got = 1, 0
    h.chasers = []
    h.player.pos = h.player.prev = (4, 2)
    h.player_timer = 0.0
    h.update(0.01, DOWN)
    assert h.player.pos == (4, 3) and h.state == "play" and not h.exit_open()


def test_chain_route_goes_through_waypoints_in_order():
    from logic import chain_route
    grid = [[1] * 7, [1, 0, 0, 0, 0, 0, 1], [1] * 7]
    r = chain_route(grid, [(1, 1), (5, 1), (3, 1)])      # 오른쪽 끝 열쇠를 찍고 되돌아오는 경로
    assert r[(1, 1)] == 0 and r[(5, 1)] == 4 and r[(3, 1)] == 2   # 두 번 지나는 칸은 먼저 지나는 시점


def test_arrow_and_shield_respawn_far_away_but_keys_do_not():
    g = big_open_game(5)
    g.state = "play"
    g.chasers = []
    g.grace = 99
    here = g.player.pos
    g.items = [Item("arrow", here), Item("shield", here), Item("key", here)]
    g.pickup()                                                  # 한꺼번에 먹음
    assert g.items == [] and sorted(k for _, k in g.item_respawns) == ["arrow", "shield"]   # 열쇠는 예약 안 됨
    g.update(ITEM_RESPAWN_TIME - 1.0, None)
    assert g.items == []                                        # 아직 시간이 안 됨
    g.update(1.5, None)
    assert sorted(i.kind for i in g.items) == ["arrow", "shield"] and g.item_respawns == []
    dist = bfs_distances(g.grid, g.player.pos)
    for it in g.items:
        assert dist[it.pos] >= ITEM_RESPAWN_FAR and it.pos != g.exit
    assert len({i.pos for i in g.items}) == 2                   # 같은 칸에 겹치지 않음
    g.start_stage()                                             # 단계가 바뀌면 예약도 초기화
    assert g.item_respawns == []


def test_arrow_item_pickup_adds_ammo_with_cap():
    g = make_corridor_game()
    g.items = [Item("arrow", (2, 1)), Item("arrow", (3, 1)), Item("arrow", (4, 1))]
    g.ammo = 0
    for _ in range(3):
        g.update(PLAYER_STEP + 0.01, RIGHT)
    assert g.items == []
    assert g.ammo == min(ARROW_MAX, 3 * ARROW_PER_ITEM)  # 먹은 만큼, 최대치에서 멈춤
    assert ARROW_PER_ITEM == 1                       # 아이템 하나 = 화살 한 발
    g2 = make_corridor_game()
    g2.items = [Item("arrow", (2, 1))]
    g2.ammo = 0
    g2.update(0.01, RIGHT)
    assert g2.ammo == ARROW_PER_ITEM


def test_leftover_arrows_do_not_carry_over_to_next_stage():
    g = Game(random.Random(1))
    g.state = "play"
    g.stage = 3
    g.start_stage()
    g.ammo = 3
    g.next_stage()
    assert g.ammo == 0 and g.arrows == []


def test_fire_needs_ammo_and_has_cooldown():
    g = make_corridor_game()
    g.ammo = 0
    assert g.fire() is False and g.arrows == []
    g.ammo = 2
    assert g.fire() is True and g.ammo == 1 and len(g.arrows) == 1
    assert g.fire() is False and g.ammo == 1          # 쿨다운 중
    g.update(FIRE_COOLDOWN + 0.01, None)
    assert g.fire() is True and g.ammo == 0


def test_arrow_kills_first_chaser_in_line_and_it_respawns():
    g = make_corridor_game()
    g.ammo = 1
    g.facing = RIGHT
    g.chasers = [Mover((4, 1)), Mover((3, 1))]       # 가까운 쪽(3,1)이 먼저 맞아야 한다
    g.respawns = []
    g.kills = 0
    g.fire()
    g.update(0.3, None)
    assert [c.pos for c in g.chasers] == [(4, 1)] and g.kills == 1
    assert g.arrows == [] and g.state == "play"
    assert g.respawns and abs(g.respawns[0] - RESPAWN_TIME) < 0.5
    for _ in range(int((RESPAWN_TIME + 0.5) * 60)):  # 시간이 지나면 다시 등장
        g.update(1 / 60, None)
        if g.state != "play":
            break
    assert len(g.chasers) == 2 or g.state != "play"


def test_arrow_never_passes_through_an_oncoming_chaser():
    """회귀: 마주 오는 추격자가 화살이 있는 칸으로 걸어 들어오면 화살이 통과하던 버그(12/4 사용자 제보)."""
    for dist in range(3, 9):
        for off in range(30):  # 발사 시점을 프레임 단위로 바꿔 가며
            g = make_corridor_game()
            g.grid = [[1] * 16, [1] + [0] * 14 + [1], [1] * 16]
            g.player.pos = g.player.prev = (1, 1)
            g.exit = (14, 1)
            g.chasers = [Mover((1 + dist, 1))]
            g.ammo, g.facing, g.respawns, g.grace = 1, RIGHT, [], 0.0   # grace 0: 추격자가 실제로 움직인다
            for _ in range(off):
                g.update(1 / 60, None)
            assert g.state == "play"
            g.fire()
            for _ in range(90):
                g.update(1 / 60, None)
                if g.kills or g.state != "play":
                    break
            assert g.kills == 1 and g.state == "play", f"화살이 통과함: 거리 {dist}, 지연 {off}프레임"


def test_arrow_stops_at_wall_and_misses_chaser_out_of_line():
    g = make_corridor_game()                          # (1,1)~(4,1) 가로 복도, (4,2),(4,3) 아래로
    g.ammo = 1
    g.facing = RIGHT
    g.chasers = [Mover((4, 3))]                       # 일직선이 아닌 곳
    g.fire()
    g.update(1.0, None)
    assert g.arrows == [] and len(g.chasers) == 1 and g.kills == 0


def test_arrow_flies_in_facing_direction_even_after_turning():
    g = make_corridor_game()
    g.player.pos = g.player.prev = (4, 1)
    g.ammo = 1
    g.face(DOWN)
    g.chasers = [Mover((4, 3))]
    g.fire()
    g.update(0.3, None)
    assert g.chasers == [] and g.kills == 1


def big_open_game(stage=5, seed=3):
    g = Game(random.Random(seed))
    g.stage = stage
    g.start_stage()
    g.state = "play"
    g.grace = 0.0
    return g


def test_chaser_count_and_roles_by_stage():
    hunting = {1: 1, 2: 1, 3: 1, 5: 1, 6: 2, 8: 2, 9: 2, 10: 2}      # 쫓아오는 적(사냥꾼, 6단계부터 길목 차단형 추가)
    oranges = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 3, 7: 4, 8: 4, 9: 5, 10: 5}
    for stage, n in hunting.items():
        g = big_open_game(stage)
        assert stage_params(stage)[2] == n, stage
        chasing = [c for c in g.chasers if c.role != "patrol"]
        assert [c.role for c in chasing] == [ROLE_ORDER[i % len(ROLE_ORDER)] for i in range(n)], stage
    for stage, n in oranges.items():
        assert patrol_count(stage) == n
        g = big_open_game(stage)
        patrols = [c for c in g.chasers if c.role == "patrol"]
        assert len(patrols) == n and len(g.patrol_paths) == n, (stage, len(patrols))


def test_patrol_paths_obey_the_placement_rules():
    """순찰 길: 길이 범위, 시작·출구에서 떨어짐, 지나가야 하는 길과는 건널목까지만 겹침, 순찰자는 길의 처음 칸에서 출발."""
    for stage in (1, 3, 6, 9, 10):
        for seed in range(12):
            g = Game(random.Random(seed * 7 + stage))
            g.stage = stage
            g.start_stage()
            route = set(chain_route(g.grid, [(1, 1), *g.key_order, g.exit]))
            d_start, d_goal = bfs_distances(g.grid, (1, 1)), bfs_distances(g.grid, g.exit)
            for path in g.patrol_paths:
                assert PATROL_LEN[0] <= len(path) - 1 <= PATROL_LEN[1] + 1, (stage, seed, len(path))
                assert all(is_floor(g.grid, q) for q in path)
                assert all(d_start[q] >= PATROL_START_MIN and d_goal[q] >= PATROL_EXIT_MIN for q in path), (stage, seed)
                assert sum(q in route for q in path) <= PATROL_CROSS_MAX, (stage, seed)
                assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(path, path[1:]))   # 이어진 길
            starts = [c.pos for c in g.chasers if c.role == "patrol"]
            assert starts == [p[0] for p in g.patrol_paths]


def test_patroller_walks_its_path_back_and_forth_and_never_chases():
    g = big_open_game(6)
    p = [c for c in g.chasers if c.role == "patrol"][0]
    g.chasers = [p]
    path = p.patrol_path
    # 플레이어가 순찰자 바로 옆(걸어서 2칸)에 서 있어도 쫓지 않는다
    near = [q for q, d in bfs_distances(g.grid, p.pos).items() if d == 2 and q not in path]
    g.player.pos = g.player.prev = near[0] if near else path[-1]
    seen = []
    for _ in range(len(path) * 2 + 3):
        nxt = g.chaser_next_tile(p)
        assert nxt == path[p.pidx], "순찰 길을 벗어났다"
        p.move_to(nxt)
        seen.append(p.pidx)
    L = len(path) - 1
    assert seen[:L] == list(range(1, L + 1)) and seen[L:2 * L] == list(range(L - 1, -1, -1)), seen   # 끝까지 갔다가 되돌아옴
    assert not p.chasing and p.role == "patrol"


def test_patrol_index_matches_the_walk():
    assert [patrol_index(4, k) for k in range(9)] == [0, 1, 2, 3, 2, 1, 0, 1, 2]
    assert patrol_steps_at(1.99, 2.0, 0.3) == 0 and patrol_steps_at(2.0, 2.0, 0.3) == 1 and patrol_steps_at(2.31, 2.0, 0.3) == 2
    g = big_open_game(6)
    p = [c for c in g.chasers if c.role == "patrol"][0]
    g.chasers = [p]
    path = p.patrol_path
    g.grace = 0.0
    g.chaser_timer = 0.0
    g.player.pos = g.player.prev = (1, 1)
    for k in range(1, 40):                     # 게임이 실제로 움직이는 칸이 시뮬레이션 공식과 같은지
        g.update(g.chaser_step, None) if k > 1 else g.update(0.001, None)
        assert p.pos == path[patrol_index(len(path), k)] or g.state != "play", k
        if g.state != "play":
            break


def test_route_delay_waits_for_a_crossing_patrol_and_rejects_a_blocked_corridor():
    walk = [(x, 1) for x in range(1, 11)]
    free = route_delay(walk, [[(5, 5), (5, 6)]], 0.15, 1.5, 0.3, 2.0)           # 멀리서 오가면 기다릴 일 없음
    assert free == 0.0
    cross = route_delay(walk, [[(5, 1), (5, 2), (5, 3)]], 0.15, 1.5, 0.3, 2.0)  # 건널목: 조금 기다리면 지나감
    assert cross is not None and 0.0 <= cross <= 3.0
    head_on = route_delay(walk, [[(x, 1) for x in range(3, 9)]], 0.15, 1.5, 0.3, 2.0)   # 외길을 따라 오가면 못 지나감
    assert head_on is None


def test_normal_human_can_always_sneak_past_the_patrols():
    """모든 단계의 판에서, 순찰자 움직임을 실제로 시뮬레이션해 사람이 기다려 가며 끝까지 갈 수 있고,
    기다림이 PATROL_MAX_DELAY 이하이며 g.patrol_delay와 같은지 확인한다(추격자 배치의 여유에 반영된 값)."""
    for stage in range(1, 11):
        for seed in range(15):
            g = Game(random.Random(seed * 13 + stage))
            g.stage = stage
            g.start_stage()
            pts = [(1, 1), *g.key_order, g.exit]
            walk = [pts[0]]
            for a, b in zip(pts, pts[1:]):
                walk += astar(g.grid, a, b)[1:]
            d = route_delay(walk, g.patrol_paths, HUMAN_STEP, HUMAN_DELAY, g.chaser_step, GRACE)
            assert d is not None and d <= PATROL_MAX_DELAY + 1e-9, (stage, seed, d)
            assert d <= g.patrol_delay + 1e-9, (stage, seed, d, g.patrol_delay)


def sneaking_bot(g):
    """순찰자만 있는 판에서 길을 따라가는 사람: 다음 칸이 순찰자가 곧 올 칸이면 기다리고,
    서 있는 칸에도 곧 올 것 같으면 온 길로 한 칸 물러선다(순찰 길 밖에서 기다리는 보통 사람처럼)."""
    state = {"back": None, "last": None}

    def coming(game, tile, steps=3):
        for c in game.chasers:
            pp, i, d = c.patrol_path, c.pidx, c.pdir
            if tile == c.pos:
                return True
            for _ in range(steps):
                j = i + d
                if j < 0 or j >= len(pp):
                    d = -d
                    j = i + d
                i = j
                if pp[i] == tile:
                    return True
        return False

    def policy(game):
        if game.player_timer > 0:
            return None
        here = game.player.pos
        if state["last"] != here:
            state["back"], state["last"] = state["last"], here
        targets = [it.pos for it in game.items if it.kind == "key"] or [game.exit]
        path = astar(game.grid, here, targets[0])
        if len(path) < 2:
            return None
        nxt = path[1]
        if coming(game, nxt):
            if coming(game, here, 4) and state["back"] and not coming(game, state["back"], 1):
                nxt = state["back"]       # 물러서기
            else:
                return None
        return (nxt[0] - here[0], nxt[1] - here[1])
    return policy


def test_sneaking_bot_gets_through_patrol_only_levels_in_the_real_game():
    cleared = total = 0
    for stage in (2, 4, 6, 8, 10):
        for seed in range(6):
            g = Game(random.Random(seed * 17 + stage))
            g.stage = stage
            g.start_stage()
            g.state = "play"
            g.chasers = [c for c in g.chasers if c.role == "patrol"]      # 쫓아오는 적은 빼고 순찰형만
            run(g, sneaking_bot(g), limit=240.0)
            total += 1
            cleared += g.state == "clear" or g.state == "win"
    print(f"  (순찰형만 있는 판 몰래 지나가기 {cleared}/{total})")
    assert cleared >= total - 2     # 눈치껏 기다리는 간단한 로봇이므로 가끔 부딪혀도 되지만 거의 다 통과해야 한다


def test_guard_stays_put_chases_when_near_and_returns_when_far():
    g = big_open_game(7)
    a = [c for c in g.chasers if c.role == "guard"][0]
    g.chasers = [a]
    assert a.post == a.pos and not a.chasing
    dist = bfs_distances(g.grid, a.pos)
    far = max(dist.items(), key=lambda kv: kv[1])[0]
    g.player.pos = g.player.prev = far
    assert dist[far] > GUARD_LOSE
    assert g.chaser_next_tile(a) is None and not a.chasing         # 멀면 제자리
    near = [q for q, d in dist.items() if 3 <= d <= GUARD_DETECT][0]
    g.player.pos = g.player.prev = near
    assert g.chaser_next_tile(a) == astar(g.grid, a.pos, near)[1] and a.chasing   # 가까우면 쫓음
    a.pos = a.prev = [q for q, d in dist.items() if d == 4][0]                    # 자리에서 떨어진 상태에서
    g.player.pos = g.player.prev = far                                           # 멀어지면 포기
    nxt = g.chaser_next_tile(a)
    assert not a.chasing and nxt == astar(g.grid, a.pos, a.post)[1]               # 자리로 돌아감


def test_respawned_guard_guards_its_new_spot():
    g = big_open_game(7)
    g.spawn_chaser("guard")
    c = g.chasers[-1]
    assert c.role == "guard" and c.post == c.pos


def test_odd_stages_are_day_and_even_stages_are_night():
    assert [is_night(n) for n in range(1, 11)] == [False, True] * 5
    assert all(flash_radius(n) == 8.0 for n in range(1, 11))   # 후반 야간도 초반만큼 넓다


def test_flashlight_hides_only_far_chasers_at_night():
    g = big_open_game(6)                                   # 짝수 단계 = 밤
    g.state = "play"
    R = flash_radius(6)
    dist = bfs_distances(g.grid, g.player.pos)
    d = lambda p: math.hypot(p[0] - g.player.pos[0], p[1] - g.player.pos[1])
    near = [p for p in dist if 1 <= d(p) <= R - 1][0]
    far = [p for p in dist if d(p) > R + 1][0]
    a, b = Mover(near), Mover(far)
    g.chasers = [a, b]
    assert g.flashlight_on() and g.visible_chasers() == [a]       # 가까운 것만 보임
    g.state = "over"
    assert not g.flashlight_on() and g.visible_chasers() == [a, b]  # 게임 오버에서는 모두 보임
    g.state, g.stage = "play", 5
    assert not g.flashlight_on() and g.visible_chasers() == [a, b]  # 낮(홀수 단계)에는 모두 보임
    assert len(a.trail) == 1 and g.chasers == [a, b]                # 안 보여도 게임 규칙은 그대로


def test_records_load_save_and_survive_bad_files(tmp_path=None):
    import tempfile, records
    d = tempfile.mkdtemp()
    p = os.path.join(d, "sub", "records.json")
    assert records.load(p) == records.default_records()            # 파일이 없으면 기본값
    rec = {"best_stage": 7, "best_time": 155.8, "attempts": 12, "clears": 1,
           "quick": {"best_stage": 4, "best_time": 80.5, "attempts": 3, "clears": 1}}
    assert records.save(p, rec) and records.load(p) == rec          # 폴더도 만들어 저장하고 그대로 읽힘
    for junk in ("", "{깨진 json", "[1, 2]", '{"best_stage": "x", "attempts": -3, "best_time": 0}'):
        with open(p, "w", encoding="utf-8") as f:
            f.write(junk)
        assert records.load(p) == records.default_records(), junk    # 깨진 파일도 안전하게 기본값
    assert records.save(os.path.join(d, "records.json", "x", "y"), rec) is False or True  # 쓸 수 없어도 예외 없음
    assert records.save(d, rec) is False                             # 폴더에 파일로 쓰려 하면 실패해도 예외 없음


def test_game_records_attempts_best_stage_and_best_time():
    import tempfile, records
    p = os.path.join(tempfile.mkdtemp(), "records.json")
    g = Game(random.Random(1), records_path=p)
    assert g.records == records.default_records() and not os.path.exists(p)   # 시작만으로는 기록 안 함
    g.restart()
    g.restart()
    assert g.records["attempts"] == 2 and g.records["best_stage"] == 1
    g.next_stage(); g.next_stage()
    assert g.records["best_stage"] == 3
    g.restart()                                                        # 다시 시작해도 최고 단계는 유지
    assert g.records["best_stage"] == 3 and g.records["attempts"] == 3
    again = Game(random.Random(2), records_path=p)                     # 껐다 켜도 이어짐
    assert again.records["attempts"] == 3 and again.records["best_stage"] == 3
    again.restart()
    again.stage, again.total_time = FINAL_STAGE, 155.84
    again.record_win()
    assert again.new_record and again.records["best_time"] == 155.8 and again.records["clears"] == 1
    again.total_time = 200.0
    again.record_win()                                                 # 더 느린 기록은 최단 시간을 바꾸지 않음
    assert not again.new_record and again.records["best_time"] == 155.8 and again.records["clears"] == 2
    again.total_time = 150.0
    again.record_win()
    assert again.new_record and again.records["best_time"] == 150.0


def test_record_line_text():
    assert "기록이 없습니다" in record_line({"best_stage": 0, "best_time": None, "attempts": 0, "clears": 0})
    line = record_line({"best_stage": 7, "best_time": 155.8, "attempts": 12, "clears": 1})
    assert "최고 7단계" in line and "155.8초" in line and "도전 12번" in line
    assert "아직 없음" in record_line({"best_stage": 3, "best_time": None, "attempts": 4, "clears": 0})


def test_respawned_patroller_returns_to_its_own_path_when_player_is_not_near():
    g = big_open_game(6)
    p = [c for c in g.chasers if c.role == "patrol"][0]
    path = list(p.patrol_path)
    g.kill_chaser(p)
    assert g.respawn_roles[-1] == "patrol" and g.respawn_paths[-1] == path
    far = max(bfs_distances(g.grid, path[0]).items(), key=lambda kv: kv[1])[0]
    g.player.pos = g.player.prev = far
    g.update(RESPAWN_TIME + 0.1, None)
    again = [c for c in g.chasers if c.role == "patrol" and c.patrol_path == path]
    assert g.state != "play" or (len(again) == 1 and again[0].pos in path)
    # 플레이어가 순찰 길 바로 옆에 있으면 잠시 기다렸다가 나온다(나오자마자 잡히지 않게)
    g = big_open_game(6)
    p = [c for c in g.chasers if c.role == "patrol"][0]
    path = list(p.patrol_path)
    g.chasers.remove(p)
    g.respawns, g.respawn_roles, g.respawn_paths = [0.01], ["patrol"], [path]
    g.player.pos = g.player.prev = path[1]
    g.update(0.05, None)
    assert not any(c.role == "patrol" and c.patrol_path == path for c in g.chasers) and g.respawns
    assert PATROL_RESPAWN_CLEAR >= 3


def test_game_starts_in_menu_and_menu_actions():
    from main import MANUAL_PAGES
    g = Game(random.Random(1))
    assert g.state == "menu" and g.menu_index == 0
    g.menu_move(1)
    assert g.menu_index == 1
    g.menu_move(1)
    g.menu_move(1)
    assert g.menu_index == 0                      # 세 버튼을 돌아 처음으로
    g.menu_move(-1)
    assert g.menu_index == 2
    g.menu_index = 1
    g.menu_activate()
    assert g.state == "manual" and g.manual_page == 0
    g.manual_move(-1)
    assert g.manual_page == 0                     # 첫 쪽에서 더 못 감
    for _ in range(10):
        g.manual_move(1)
    assert g.manual_page == len(MANUAL_PAGES) - 1  # 마지막 쪽에서 멈춤
    g.to_menu()
    assert g.state == "menu"
    g.stage = 5
    g.menu_index = 0
    g.menu_activate()
    assert g.state == "modes" and g.mode_index == 0          # '게임 시작하기' → 모드 선택 화면
    g.mode_move(1)
    assert g.mode_index == 1
    g.mode_activate()
    assert g.state == "play" and g.stage == 1 and g.mode == "standard"   # 표준 모드는 항상 1단계부터
    g.to_menu()
    g.menu_activate()
    g.mode_index = 0
    g.mode_activate()
    assert g.state == "play" and g.stage == 1 and g.mode == "quick"
    g.to_menu()
    g.menu_activate()
    g.mode_index = 2
    g.mode_activate()
    assert g.state == "menu"                      # '뒤로'
    g.menu_index = 2
    g.menu_activate()
    assert g.quit_requested


def test_quick_mode_levels_night_and_records():
    import tempfile
    from main import QUICK_LEVELS
    p = os.path.join(tempfile.mkdtemp(), "records.json")
    g = Game(random.Random(3), records_path=p)
    g.mode = "quick"
    g.restart()
    assert g.final_stage == 6 and g.level == QUICK_LEVELS[0]
    assert g.rec is g.records["quick"] and g.records["quick"]["attempts"] == 1 and g.records["attempts"] == 0
    for n in range(1, 7):                         # 밤/낮은 보이는 단계 번호 기준: 홀수 낮, 짝수 밤
        g.stage = n
        assert g.level == QUICK_LEVELS[n - 1] and is_night(n) == (n % 2 == 0)
    g.stage = 6
    g.start_stage()
    assert len(g.chasers) >= 3 and stage_keys(g.level) == 2      # 후반 기믹(열쇠 2개, 적 다수)이 6단계 안에 나온다
    g.total_time = 70.0
    g.record_win()
    assert g.records["quick"]["clears"] == 1 and g.records["clears"] == 0
    g.mode = "standard"
    assert g.final_stage == 10 and g.level == 6


def test_menu_and_manual_hit_testing():
    from main import menu_rects, menu_hit, manual_hit, MANUAL_BTNS, MANUAL_PAGES
    for i, r in enumerate(menu_rects()):
        assert menu_hit(r.center) == i
    assert menu_hit((3, 3)) is None
    last = len(MANUAL_PAGES) - 1
    assert manual_hit(MANUAL_BTNS["prev"].center, 0) is None      # 첫 쪽에는 '이전'이 없다
    assert manual_hit(MANUAL_BTNS["prev"].center, 1) == "prev"
    assert manual_hit(MANUAL_BTNS["next"].center, last) is None   # 마지막 쪽에는 '다음'이 없다
    assert manual_hit(MANUAL_BTNS["next"].center, 0) == "next"
    assert manual_hit(MANUAL_BTNS["back"].center, 1) == "back"


def test_menu_and_manual_screens_draw_and_fit():
    import pygame
    from main import View, MANUAL_PAGES, WIN_W, WIN_H
    pygame.init()
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    v = View(screen)
    g = Game(random.Random(2))
    for idx in range(3):
        g.menu_index = idx
        v.draw(g)
    g.state = "modes"
    for idx in range(3):
        g.mode_index = idx
        v.draw(g)
    g.state = "manual"
    for page, (title, entries) in enumerate(MANUAL_PAGES):
        g.manual_page = page
        v.draw(g)
        # 설명서 글이 아래 버튼 영역(y=640~)을 침범하지 않아야 한다 (draw_manual의 배치 계산과 같은 식)
        y = 125
        for icon, head, body in entries:
            y += 34 + len(v.wrap_text(body, v.body, WIN_W - 160)) * 26 + 20
        assert y <= 640, (page, y)


def test_manual_numbers_match_the_game_rules():
    """설명서가 말하는 숫자(추격자 수, 아이템 단계)가 실제 규칙과 같아야 한다."""
    from main import MANUAL_PAGES
    text = " ".join(body for _, entries in MANUAL_PAGES for _, _, body in entries)
    assert [stage_params(s)[2] for s in (1, 2, 3, 5, 6, 8, 9)] == [1, 1, 1, 1, 2, 2, 2]
    assert [patrol_count(s) for s in range(1, 11)] == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]
    assert "1~5단계 1명, 6단계부터 2명" in text
    assert "1~2단계 1명, 3~4단계 2명, 5~6단계 3명, 7~8단계 4명, 9단계부터 5명" in text
    arrows = lambda n: item_kinds(n).count("arrow")
    assert item_kinds(1) == [] and arrows(2) == 1 and arrows(4) == 2
    assert f"{SHIELD_FROM}단계부터 나옵니다" in text and f"{SHIELD_GRACE:.1f}초" in text
    assert "2단계부터 1개, 4단계부터 2개" in text
    assert f"{int(RESPAWN_TIME)}초 뒤" in text
    assert f"{BOMB_FROM}단계부터 나옵니다" in text and f"최대 {BOMB_MAX}개" in text and f"{BOMB_RANGE}칸을 날아가면" in text
    assert f"걸어서 {BOMB_RADIUS}칸 안" in text


def test_place_items_helper_basic():
    g = generate_maze(10, 8, random.Random(3))
    ex = farthest_floor(g, (1, 1))
    route = set(route_nodes(g, (1, 1), ex))
    picks = place_items(g, route, {(1, 1), ex}, ["speed", "freeze", "power"], random.Random(1))
    assert len(picks) == 3
    assert all(p not in route for _, p in picks)


def test_restart_resets():
    g = Game(random.Random(3))
    g.stage = 5
    g.restart()
    assert g.stage == 1 and g.state == "play"


def make_long_corridor(n=16):
    g = make_corridor_game()
    g.grid = [[1] * (n + 2), [1] + [0] * n + [1], [1] * (n + 2)]
    g.exit = (n, 1)
    return g


def run_until_blast(g, limit=3.0):
    """폭발 연출이 시작될 때까지 조금씩 진행한다(한 번에 오래 돌리면 연출이 끝나 사라지므로)."""
    t = 0.0
    while not g.blasts and t < limit:
        g.update(0.02, None)
        t += 0.02


def test_bomb_needs_stock_and_has_cooldown():
    g = make_corridor_game()
    g.bombs = 0
    assert g.fire_bomb() is False and g.bomb_shots == []
    g.bombs = 2
    assert g.fire_bomb() is True and g.bombs == 1 and len(g.bomb_shots) == 1
    assert g.fire_bomb() is False and g.bombs == 1          # 쿨다운 중(화살과 같이 쓴다)


def test_bomb_kills_all_chasers_within_walking_radius_only():
    g = make_long_corridor()
    g.bombs = 1
    g.facing = RIGHT
    g.chasers = [Mover((5, 1)), Mover((6, 1)), Mover((7, 1)), Mover((8, 1))]   # 앞 칸이 (5,1)에서 터진다고 치면 범위는 3~7
    g.respawns, g.kills = [], 0
    g.explode((5, 1))
    assert sorted(c.pos for c in g.chasers) == [(8, 1)], [c.pos for c in g.chasers]
    assert g.kills == 3 and len(g.respawns) == 3 and g.state == "play"
    assert BOMB_RADIUS == 2


def test_bomb_blast_does_not_reach_through_walls():
    g = make_corridor_game()
    g.grid = [[1] * 5, [1, 0, 0, 0, 1], [1, 1, 1, 0, 1], [1, 0, 0, 0, 1], [1] * 5]    # U자: 위 복도와 아래 복도는 벽 하나 사이
    g.chasers = [Mover((1, 3))]       # (1,1)에서 직선으로는 2칸이지만 걸어서는 6칸
    g.explode((1, 1))
    assert len(g.chasers) == 1
    g.explode((3, 1))                 # (3,1) -> (3,2) -> (3,3): 걸어서 2칸이라 (3,3)은 맞지만 (1,3)은 4칸
    assert len(g.chasers) == 1
    g.chasers.append(Mover((3, 3)))
    g.explode((3, 1))
    assert [c.pos for c in g.chasers] == [(1, 3)]


def test_bomb_flies_to_range_limit_then_explodes_and_player_is_safe():
    g = make_long_corridor()
    g.bombs = 1
    g.facing = RIGHT
    g.player.pos = g.player.prev = (1, 1)
    g.fire_bomb()
    g.update(0.2, None)
    assert g.bomb_shots and g.blasts == []
    run_until_blast(g)
    assert g.bomb_shots == [] and g.blasts and g.blasts[0]["pos"] == (1 + BOMB_RANGE, 1), g.blasts
    assert "explode" in g.events and g.state == "play"
    g.update(1.0, None)
    assert g.blasts == []              # 연출이 끝나면 사라진다


def test_bomb_explodes_at_wall_and_on_chaser_and_player_in_blast_is_not_hurt():
    g = make_long_corridor(6)
    g.bombs = 1
    g.facing = RIGHT
    g.fire_bomb()
    run_until_blast(g)                # 사거리(8)보다 복도(6)가 짧아 벽 앞 마지막 칸에서 터진다
    assert g.blasts and g.blasts[0]["pos"] == (6, 1)
    g = make_long_corridor()
    g.bombs = 1
    g.facing = RIGHT
    g.chasers = [Mover((4, 1))]
    g.fire_bomb()
    g.update(0.3, None)               # 추격자에게 닿는 순간 터지고, 범위 안에 선 플레이어(1,1)는 멀어서 무사
    assert g.chasers == [] and g.state == "play"
    g = make_long_corridor()
    g.chasers = [Mover((3, 1))]
    g.player.pos = g.player.prev = (2, 1)
    g.explode((2, 1))                 # 플레이어가 자기 폭발 한가운데에 있어도 다치지 않는다
    assert g.chasers == [] and g.state == "play"


def test_bomb_pickup_is_capped_and_respawns():
    g = make_corridor_game()
    g.bombs = BOMB_MAX
    g.items = [Item("bomb", (1, 1))]
    g.item_respawns = []
    g.pickup()
    assert g.bombs == BOMB_MAX and g.items == [] and g.item_respawns == [[ITEM_RESPAWN_TIME, "bomb"]]


def test_bombs_reset_each_stage():
    g = Game(random.Random(0))
    g.state = "play"
    g.stage = 5
    g.start_stage()
    g.bombs = 2
    g.bomb_shots = [{"x": 1.0, "y": 1.0, "d": RIGHT, "tile": (1, 1), "left": 3.0}]
    g.next_stage()
    assert g.bombs == 0 and g.bomb_shots == []


def test_game_events_for_sound():
    g = make_corridor_game()
    g.ammo, g.bombs, g.facing = 1, 1, RIGHT
    g.events.clear()
    g.fire()
    g.update(FIRE_COOLDOWN + 0.01, None)
    g.fire_bomb()
    assert g.events == ["fire", "bomb"], g.events
    g.events.clear()
    g.chasers = [Mover((3, 1))]
    g.explode((3, 1))
    assert g.events == ["kill", "explode"], g.events
    g.events.clear()
    g.items = [Item("arrow", (1, 1)), Item("shield", (1, 1)), Item("key", (1, 1)), Item("bomb", (1, 1))]
    g.pickup()
    assert g.events == ["pickup", "shield", "key", "pickup"], g.events
    g.events.clear()
    g.chasers = [Mover((1, 1))]
    g.shield = True
    g.resolve_collisions()
    g.shield_left = 0.0
    g.resolve_collisions()
    assert g.events == ["shield_break", "caught"], g.events


def test_exit_events_locked_and_clear():
    g = make_corridor_game()
    g.exit = (2, 1)
    g.key_total, g.keys_got = 1, 0
    g.events.clear()
    g.update(0.2, [RIGHT])
    assert g.player.pos == (2, 1) and "locked" in g.events and g.state == "play"
    g.keys_got = 1
    g.events.clear()
    g.update(0.2, [RIGHT])
    g.update(0.2, [KEY_DIRS[pygame.K_LEFT]])
    g.update(0.2, [RIGHT])
    assert g.state == "clear" and "clear" in g.events, (g.state, g.events)


def test_sound_module_builds_everything_and_events_map_to_sounds():
    import os
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import sound
    from main import music_for
    pygame.init()    # 실제 게임처럼 pygame.init()이 먼저 믹서를 기본값(44100Hz 스테레오)으로 열어 둔 상태에서 시작
    a = sound.Audio()
    if not a.ok:     # 소리 장치를 못 여는 환경이면 건너뜀(게임은 조용히 돈다)
        return
    assert pygame.mixer.get_init()[:3] == (sound.RATE, -16, 1)   # 우리 형식(22050Hz 모노)으로 다시 열렸는지: 아니면 소리가 4배 빠르게 재생된다
    for ev, name in sound.EVENT_SFX.items():
        assert name in a.sfx, (ev, name)
    assert {"tick", "select"} <= set(a.sfx)
    for name, fn in sound.MAKERS.items():
        snd = fn()
        assert 14 < snd.get_length() < 40, (name, snd.get_length())
    assert all(s.get_length() < 2.0 for s in a.sfx.values())
    g = make_corridor_game()
    g.stage = 3
    assert music_for(g) == "day"
    g.stage = 4
    assert music_for(g) == "night"
    g.state = "over"
    assert music_for(g) is None
    g.state = "menu"
    assert music_for(g) == "menu"
    a.play("explode")        # 예외 없이 재생
    assert a.toggle_mute() is True and a.toggle_mute() is False


def test_pause_freezes_everything_and_resumes():
    g = make_corridor_game()
    g.grace = 0
    g.chasers = [Mover((4, 3))]
    g.ammo, g.bombs, g.facing = 1, 1, RIGHT
    assert g.toggle_pause() is True and g.paused
    before = (g.elapsed, g.player.pos, g.chasers[0].pos, g.grace)
    g.update(1.0, [RIGHT])
    assert (g.elapsed, g.player.pos, g.chasers[0].pos, g.grace) == before
    assert g.fire() is False and g.fire_bomb() is False and g.arrows == [] and g.bomb_shots == []
    assert g.toggle_pause() is True and not g.paused
    g.update(0.2, [RIGHT])
    assert g.player.pos == (2, 1) and g.elapsed > 0


def test_pause_only_in_play_and_resets_on_leaving():
    g = make_corridor_game()
    g.state = "menu"
    assert g.toggle_pause() is False and not g.paused
    g.state = "play"
    g.toggle_pause()
    g.to_menu()
    assert not g.paused and g.state == "menu"
    g.state = "play"
    g.toggle_pause()
    g.restart()
    assert not g.paused
    g.toggle_pause()
    g.state = "clear"
    g.next_stage()
    assert not g.paused


def test_pause_screen_hit_areas_and_volume_levels():
    from main import pause_rects, pause_bar, pause_hit
    rows = pause_rects()
    assert pause_hit(rows[0].center) == (0, None) and pause_hit(rows[3].center) == (3, None)
    bar = pause_bar(rows[1])
    assert pause_hit((bar.x + 1, bar.centery)) == (1, 0)
    assert pause_hit((bar.right - 1, bar.centery)) == (1, 10)
    assert pause_hit((bar.centerx, bar.centery))[1] == 5
    assert pause_hit((2, 2)) == (None, None)
    assert pause_hit((rows[2].x + 5, rows[2].centery)) == (2, None)      # 막대 밖은 줄만 선택


def test_audio_levels_clamp_and_settings_file(tmp_path=None):
    import os, tempfile
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import sound, records
    a = sound.Audio()
    assert (a.sfx_level, a.music_level) == (4, 4)
    a.set_levels(sfx=99, music=-3)
    assert (a.sfx_level, a.music_level) == (10, 0)
    a.set_levels(sfx=3)
    assert (a.sfx_level, a.music_level) == (3, 0)
    d = tempfile.mkdtemp()
    path = records.settings_path(os.path.join(d, "records.json"))
    assert records.load_settings(path) == (4, 4)                      # 파일이 없으면 기본값
    assert records.save_settings(path, 7, 2) and records.load_settings(path) == (7, 2)
    with open(path, "w", encoding="utf-8") as f:
        f.write('{"sfx": 99, "music": "x"}')
    assert records.load_settings(path) == (4, 4)                      # 이상한 값은 기본값
    with open(path, "w", encoding="utf-8") as f:
        f.write("깨진 파일")
    assert records.load_settings(path) == (4, 4)
    if a.ok:   # 크기 0이면 효과음이 안 난다(예외 없이)
        a.set_levels(sfx=0)
        a.play("explode")


def test_stage_params_grow_and_cap():
    assert stage_params(1)[3] > stage_params(6)[3]
    assert stage_params(99)[0] <= 28 and stage_params(99)[1] <= 18
    assert stage_params(1)[2] == 1 and stage_params(4)[2] == 1 and stage_params(6)[2] == 2


if __name__ == "__main__":
    # 사용: python -I maze/test_game.py            (전체)
    #       python -I maze/test_game.py shield key  (이름에 shield 또는 key가 들어간 테스트만: 작업 중 빠른 확인용)
    # 실패해도 멈추지 않고 끝까지 돌린 뒤 실패한 것을 모아 보여 준다 (한 번에 모든 문제를 보려고).
    import traceback
    only = sys.argv[1:]
    failed = []
    for name, fn in list(globals().items()):
        if name.startswith("test_") and (not only or any(w in name for w in only)):
            try:
                fn()
                print("OK:", name)
            except Exception:
                failed.append(name)
                print("FAIL:", name)
                traceback.print_exc()
    names = [n for n in globals() if n.startswith("test_") and (not only or any(w in n for w in only))]
    print("통과 %d개, 실패 %d개" % (len(names) - len(failed), len(failed)), ("-> " + ", ".join(failed)) if failed else "")
    sys.exit(1 if failed else 0)

"""미로 생성과 길찾기(A*) — 화면과 무관한 순수 로직 (테스트하기 쉽게 분리).

타일 격자: grid[y][x] == 1 이면 벽, 0 이면 길.
셀 w x h 개짜리 미로는 타일 (2w+1) x (2h+1) 이다.
"""
import heapq
import random

WALL = 1
FLOOR = 0
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def generate_maze(cells_w, cells_h, rng=None):
    """DFS(재귀 백트래킹)로 미로를 만든다. 모든 길이 서로 연결되어 출구 도달이 보장된다.

    약간의 벽을 추가로 허물어 막다른 길만 있는 '완전 미로'보다 우회로가 생기게 한다
    (추격자를 따돌릴 여지가 있어야 게임이 되기 때문).
    """
    rng = rng or random
    w, h = 2 * cells_w + 1, 2 * cells_h + 1
    grid = [[WALL] * w for _ in range(h)]

    start = (1, 1)
    grid[1][1] = FLOOR
    stack = [start]
    while stack:
        x, y = stack[-1]
        options = []
        for dx, dy in DIRS:
            nx, ny = x + 2 * dx, y + 2 * dy
            if 0 < nx < w - 1 and 0 < ny < h - 1 and grid[ny][nx] == WALL:
                options.append((dx, dy))
        if not options:
            stack.pop()
            continue
        dx, dy = rng.choice(options)
        grid[y + dy][x + dx] = FLOOR
        grid[y + 2 * dy][x + 2 * dx] = FLOOR
        stack.append((x + 2 * dx, y + 2 * dy))

    # 우회로: 양옆이 길인 안쪽 벽을 일부 허문다
    candidates = []
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if grid[y][x] != WALL:
                continue
            horizontal = grid[y][x - 1] == FLOOR and grid[y][x + 1] == FLOOR
            vertical = grid[y - 1][x] == FLOOR and grid[y + 1][x] == FLOOR
            if horizontal != vertical:  # 기둥 모서리(둘 다 True/False)는 제외
                candidates.append((x, y))
    rng.shuffle(candidates)
    for x, y in candidates[: len(candidates) // 12]:
        grid[y][x] = FLOOR

    return grid


def is_floor(grid, pos):
    x, y = pos
    return 0 <= y < len(grid) and 0 <= x < len(grid[0]) and grid[y][x] == FLOOR


def neighbors(grid, pos):
    x, y = pos
    for dx, dy in DIRS:
        n = (x + dx, y + dy)
        if is_floor(grid, n):
            yield n


def astar(grid, start, goal):
    """A* 최단 경로. start부터 goal까지 좌표 리스트(양끝 포함)를 돌려주고, 길이 없으면 None."""
    if start == goal:
        return [start]
    counter = 0  # 우선순위가 같을 때 비교 오류 방지용 순번
    open_heap = [(0, counter, start)]
    came_from = {start: None}
    g_cost = {start: 0}
    while open_heap:
        _, _, cur = heapq.heappop(open_heap)
        if cur == goal:
            path = []
            while cur is not None:
                path.append(cur)
                cur = came_from[cur]
            path.reverse()
            return path
        for nxt in neighbors(grid, cur):
            ng = g_cost[cur] + 1
            if ng < g_cost.get(nxt, 1 << 30):
                g_cost[nxt] = ng
                came_from[nxt] = cur
                counter += 1
                h = abs(nxt[0] - goal[0]) + abs(nxt[1] - goal[1])  # 맨해튼 거리
                heapq.heappush(open_heap, (ng + h, counter, nxt))
    return None


def bfs_distances(grid, origin):
    """origin에서 모든 길 칸까지의 걸음 수 {좌표: 거리}."""
    from collections import deque

    dist = {origin: 0}
    queue = deque([origin])
    while queue:
        cur = queue.popleft()
        for nxt in neighbors(grid, cur):
            if nxt not in dist:
                dist[nxt] = dist[cur] + 1
                queue.append(nxt)
    return dist


def farthest_floor(grid, origin):
    """origin에서 걸어서 가장 먼 길 칸. 출구 위치를 정할 때 쓴다."""
    dist = bfs_distances(grid, origin)
    return max(dist, key=dist.get)


def safe_path_exists(grid, start, goal, chaser_positions, player_step, chaser_step, grace, margin=2):
    """출구까지 '모든 칸에 추격자보다 margin칸 이상 먼저 도착'하는 길이 있는가.

    추격자는 grace초 뒤 출발해서 칸당 chaser_step초로 최단 경로를 따라온다고 보고,
    플레이어는 칸당 player_step초로 달린다고 본다. 이 조건을 만족하면 가만히 달리기만 해도
    클리어할 수 있으므로 '공평한 판'으로 쓸 수 있다.
    """
    from collections import deque

    dists = [bfs_distances(grid, c) for c in chaser_positions]

    blocked = set(chaser_positions)  # 출발 대기 중에도 추격자는 그 칸에 서 있다 (닿으면 잡힘)

    def ok(node, steps):
        if node in blocked:
            return False
        t = steps * player_step
        return all(t + margin * chaser_step < grace + (d.get(node, 1 << 30) - 1) * chaser_step
                   for d in dists)

    if not ok(start, 0):
        return False
    seen = {start: 0}
    queue = deque([start])
    while queue:
        cur = queue.popleft()
        if cur == goal:
            return True
        for nxt in neighbors(grid, cur):
            if nxt not in seen and ok(nxt, seen[cur] + 1):
                seen[nxt] = seen[cur] + 1
                queue.append(nxt)
    return False


def shortest_routes_safe(grid, start, goal, chaser_positions, player_step, chaser_step, grace, margin=2):
    """출구까지의 최단 경로 위에 있는 모든 칸이 안전한가.

    사람은 눈에 띄는 가장 짧은 길로 가기 쉽다. 그 길로 가도 추격자보다 먼저 지나갈 수 있어야
    '돌아가야만 사는 판'이 되지 않는다.
    """
    d_start = bfs_distances(grid, start)
    d_goal = bfs_distances(grid, goal)
    total = d_start[goal]
    dists = [bfs_distances(grid, c) for c in chaser_positions]
    blocked = set(chaser_positions)
    for node, steps in d_start.items():
        if steps + d_goal[node] != total:  # 최단 경로 위의 칸만 본다
            continue
        if node in blocked:
            return False
        t = steps * player_step
        for d in dists:
            if not t + margin * chaser_step < grace + (d.get(node, 1 << 30) - 1) * chaser_step:
                return False
    return True


def route_nodes(grid, start, goal):
    """출구까지의 최단 경로 위에 있는 모든 칸 {좌표: 시작점에서의 걸음 수}."""
    d_start = bfs_distances(grid, start)
    d_goal = bfs_distances(grid, goal)
    total = d_start[goal]
    return {n: s for n, s in d_start.items() if s + d_goal[n] == total}


def chain_route(grid, waypoints):
    """경유지를 차례로 거쳐 가는 경로 위의 모든 칸 {좌표: 시작점에서의 걸음 수}.
    (시작 → 열쇠들 → 출구처럼 구간마다 최단 경로를 이어 붙인다. 두 번 지나는 칸은 먼저 지나는 시점을 쓴다.)"""
    route, base = {}, 0
    for a, b in zip(waypoints, waypoints[1:]):
        for n, st in route_nodes(grid, a, b).items():
            route[n] = min(route.get(n, 1 << 30), base + st)
        base += bfs_distances(grid, a)[b]
    return route


def chaser_slack_map(grid, start, goal, human_step, chaser_step, grace, delay, via=()):
    """추격자가 각 칸에서 출발할 때의 '여유 시간(초)'을 한 번에 계산한다.

    플레이어는 delay초 뒤부터 칸당 human_step초로 최단 경로를 가고, 추격자는 grace초 뒤 출발해
    칸당 chaser_step초로 쫓는다고 본다. 여유 = (추격자가 경로의 어떤 칸에 도착하는 시각)과
    (플레이어가 그 칸을 지나는 시각)의 차이 중 가장 작은 값. 클수록 플레이어에게 유리하고,
    0 미만이면 길목에서 잡힐 수 있다. via(열쇠 등 경유지)를 주면 시작→경유지들→출구 순서로 가는 경로를 기준으로 한다.

    경로의 각 칸을 시작점으로 하는 다중 출발 다익스트라 한 번으로 모든 칸의 값을 구한다.
    """
    import heapq

    route = chain_route(grid, [start, *via, goal]) if via else route_nodes(grid, start, goal)
    best = {n: grace - chaser_step - delay - s * human_step for n, s in route.items()}
    heap = [(v, n) for n, v in best.items()]
    heapq.heapify(heap)
    while heap:
        v, cur = heapq.heappop(heap)
        if v > best[cur]:
            continue
        for nxt in neighbors(grid, cur):
            nv = v + chaser_step
            if nv < best.get(nxt, 1e18):
                best[nxt] = nv
                heapq.heappush(heap, (nv, nxt))
    return best, route


def route_slack(grid, start, goal, chaser_positions, human_step, chaser_step, grace, delay, via=()):
    """chaser_slack_map과 같은 값을 칸마다 직접 BFS로 계산한다 (검증용). 경로 위에 서 있으면 -1e9."""
    route = chain_route(grid, [start, *via, goal]) if via else route_nodes(grid, start, goal)
    if any(c in route for c in chaser_positions):
        return -1e9
    dists = [bfs_distances(grid, c) for c in chaser_positions]
    worst = 1e18
    for node, steps in route.items():
        t = delay + steps * human_step
        for d in dists:
            worst = min(worst, grace + (d.get(node, 1 << 30) - 1) * chaser_step - t)
    return worst


def distances_from(grid, sources):
    """여러 칸을 동시에 출발점으로 하는 BFS: 각 칸에서 가장 가까운 출발점까지의 걸음 수."""
    from collections import deque

    dist = {s: 0 for s in sources}
    queue = deque(dist)
    while queue:
        cur = queue.popleft()
        for nxt in neighbors(grid, cur):
            if nxt not in dist:
                dist[nxt] = dist[cur] + 1
                queue.append(nxt)
    return dist


def place_items(grid, route, blocked, kinds, rng, detour=(2, 10), spacing=6):
    """아이템을 놓을 칸을 고른다. 최단 경로(route)에서 detour 범위만큼 벗어난 곳이라
    먹으려면 일부러 돌아가야 한다(위험과 보상의 선택). 반환: [(종류, 좌표), ...]"""
    off = distances_from(grid, route)
    picks = []
    for kind in kinds:
        # 조건을 조금씩 완화하며 자리를 찾는다 (작은 미로에서도 아이템이 빠지지 않도록)
        for lo, hi, gap in ((detour[0], detour[1], spacing), (detour[0], detour[1] + 6, spacing // 2),
                            (1, detour[1] + 12, 2)):
            cands = [p for p, d in off.items()
                     if lo <= d <= hi and p not in blocked and all(p != q for _, q in picks)
                     and all(abs(p[0] - q[0]) + abs(p[1] - q[1]) >= gap for _, q in picks)]
            if cands:
                picks.append((kind, rng.choice(cands)))
                break
    return picks


# ---------------------------------------------------------------- 순찰형(주황): 쫓지 않고 정해진 길만 오가는 적

def patrol_index(length, k):
    """순찰 경로(타일 length개)를 끝에서 되돌아 오가는 순찰자가 k걸음 뒤에 서 있는 칸의 번호."""
    last = length - 1
    if last <= 0:
        return 0
    m = k % (2 * last)
    return m if m <= last else 2 * last - m


def patrol_steps_at(t, grace, step):
    """시각 t(초)까지 순찰자가 움직인 걸음 수: 추격자는 grace초 뒤에 첫 걸음을 떼고 그 뒤 step초마다 한 걸음."""
    return 0 if t < grace else int((t - grace) // step) + 1


def route_delay(walk, patrol_paths, human_step, human_delay, chaser_step, grace, max_time=240.0, margin=0.06):
    """순찰자들이 정해진 길을 오가는 동안, 보통 사람이 walk(시작→…→출구 순서의 칸 목록)를 따라가며
    순찰자와 같은 칸에 서지 않으려고 '기다려야 하는' 시간(초)을 구한다. 끝까지 못 가면 None.

    사람은 human_delay초 뒤부터 human_step초마다 '앞으로 한 칸 / 제자리' 중 하나를 고를 수 있고(뒤로는 안 감, 보수적인 계산),
    순찰자는 위 규칙대로 움직인다. 순찰자가 각 칸을 차지하는 시간은 앞뒤 margin초씩 넉넉히 잡아 아슬아슬한 겹침도 막는다.
    """
    n = len(walk)
    if n <= 1 or not patrol_paths:
        return 0.0
    quant = 0.02
    occ = {}   # 시각 번호 -> 그때 순찰자들이 (여유 포함) 차지하는 칸 집합

    def occupied(q):
        s = occ.get(q)
        if s is None:
            s = set()
            for dq in (-round(margin / quant), 0, round(margin / quant)):
                t = max(0.0, (q + dq) * quant)
                k = patrol_steps_at(t, grace, chaser_step)
                for path in patrol_paths:
                    s.add(path[patrol_index(len(path), k)])
            occ[q] = s
        return s

    per_slot = max(1, round(human_step / quant))
    sample = list(range(0, per_slot + 1, 3 if per_slot > 3 else 1))
    slot_occ = {}   # 슬롯 시작 시각 번호 -> 그 슬롯 동안 순찰자가 차지하는 칸들의 합집합

    def occupied_in_slot(q0):
        u = slot_occ.get(q0)
        if u is None:
            u = set()
            for j in sample:
                u |= occupied(q0 + j)
            slot_occ[q0] = u
        return u

    reach = {0}
    slot = 0
    arrive = n - 2   # 쉬지 않고 가면 슬롯 n-2에서 마지막 칸에 도착
    max_slots = int(max_time / human_step)
    while slot <= max_slots:
        q0 = round((human_delay + slot * human_step) / quant)
        nxt = set()
        occ_slot = occupied_in_slot(q0)
        for i in reach:
            for ni in (i, i + 1):
                if ni >= n or ni in nxt:
                    continue
                if walk[ni] not in occ_slot:
                    nxt.add(ni)
        if not nxt:
            return None
        if n - 1 in nxt:
            return max(0, slot - arrive) * human_step
        reach = nxt
        slot += 1
    return None

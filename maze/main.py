"""AI 추격 미로 탈출 — 2주차: 핵심 기능 (미로 생성, 이동, A* 추격자, 출구/게임 오버/다음 단계)."""
import math
import os
import random
import sys

import pygame

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import records
import sound
from logic import (route_delay, chain_route, route_nodes, astar, bfs_distances, chaser_slack_map, farthest_floor, generate_maze, is_floor,
                   neighbors, place_items)

WIN_W, WIN_H = 960, 720
HUD_H = 48

BG = (18, 20, 28)
WALL_C = (52, 58, 84)
FLOOR_C = (30, 34, 48)
NIGHT_DARK = 120  # 밤에 미로를 덮는 어둠의 진하기(0~255). 너무 크면 길이 안 보인다
FLOOR_ALT_C = (34, 38, 54)   # 바닥 체크무늬의 다른 쪽
WALL_TOP_C = (92, 102, 148)  # 벽 윗면(밝게)
WALL_SIDE_C = (36, 40, 64)   # 벽 앞면(어둡게)
WALL_EDGE_C = (24, 27, 44)   # 윗면과 앞면 사이 선
WALL_LIGHT_C = (138, 150, 200)  # 윗면 위쪽 모서리 하이라이트
PLAYER_C = (90, 200, 255)
CHASER_C = (255, 90, 90)
PATROL_C = (255, 160, 60)  # 순찰형(쫓지 않고 정해진 길만 오간다)
GUARD_C = (190, 110, 255)  # 길목 차단형 추격자(길목을 막고 선 중)
EXIT_C = (90, 230, 130)
PATH_C = (255, 180, 80)
TEXT_C = (235, 238, 245)
ITEM_C = {"arrow": (255, 220, 70), "shield": (90, 200, 255), "key": (200, 255, 90), "bomb": (255, 120, 50)}

PLAYER_STEP = 0.13  # 플레이어가 한 칸 가는 시간(초). 시험 중: 이전 값 0.11(9.1칸/초) → 0.13(7.7칸/초)
GRACE = 2.0         # 단계 시작 후 추격자가 출발하기까지 (초)
FINAL_STAGE = 10    # 표준 모드의 마지막 단계. 이 단계를 깨면 전체 클리어
# 빠른 체험 모드: 6단계로 표준 모드의 후반 기믹(폭탄·열쇠 2개·순찰 다수)을 일찍 보여 준다.
# 체험 n단계의 미로·적·아이템 난이도는 표준 모드의 QUICK_LEVELS[n-1]단계와 같다. (밤/낮은 보이는 단계 번호 기준)
MODES = ("standard", "quick")
MODE_NAMES = {"standard": "표준 모드", "quick": "빠른 체험"}
QUICK_LEVELS = (2, 3, 5, 6, 8, 9)
RESPAWN_TIME = 10.0  # 처치된 추격자가 먼 곳에서 다시 나타나기까지(초)
ARROW_SPEED = 18.0   # 화살이 날아가는 속도(칸/초)
ARROW_PER_ITEM = 1   # 화살 아이템 하나를 먹으면 얻는 화살 수
ARROW_MAX = 3        # 한 번에 들 수 있는 화살 수
SHIELD_GRACE = 1.5   # 방패가 깨진 뒤 잡히지 않는 시간(초): 추격자가 같은 칸에 있어도 이 동안은 안전
KEY_FROM = 3         # 이 단계부터 열쇠가 있다: 열쇠를 모두 모아야 출구가 열린다
KEY_MIN_DIST = 6     # 열쇠는 시작점에서 걸어서 이만큼 이상 떨어진 곳에 놓인다
KEY_SEP = 8          # 열쇠끼리는 걸어서 이만큼 이상 떨어져 있다
ITEM_RESPAWN_TIME = 25.0   # 먹은 화살·방패가 다시 나타나기까지(초). 열쇠는 다시 나오지 않는다
ITEM_RESPAWN_FAR = 10      # 다시 나타나는 곳은 플레이어에게서 걸어서 이만큼 이상 먼 칸
SHIELD_FROM = 3      # 이 단계부터 방패 아이템이 나온다
ARROW_HIT_RADIUS = 0.6  # 화살과 추격자의 화면상 거리가 이 값(칸) 이하이면 맞은 것
FIRE_COOLDOWN = 0.4  # 발사 후 다음 발사까지(초)
BOMB_FROM = 5        # 이 단계부터 폭탄 아이템이 나온다
BOMB_MAX = 2         # 한 번에 들 수 있는 폭탄 수
BOMB_SPEED = 13.0    # 폭탄이 날아가는 속도(칸/초)
BOMB_RANGE = 8       # 폭탄 사거리(칸): 이만큼 날아가면 그 자리에서 터진다
BOMB_RADIUS = 2      # 폭발 범위: 터진 칸에서 '걸어서' 이 칸 안(벽 너머는 제외)의 추격자는 모두 쓰러진다
BOMB_BLAST_TIME = 0.6  # 폭발 연출이 화면에 남는 시간(초)
PATROL_LEN = (6, 12)      # 순찰 구간 길이(두 지점 사이 걸어서 칸 수). 순찰형(주황)은 쫓지 않고 이 길만 오간다
PATROL_START_MIN = 7      # 순찰 길의 모든 칸은 시작점에서 걸어서 이만큼 이상 떨어진다(출발하자마자 마주치지 않게)
PATROL_EXIT_MIN = 3       # 출구에서도 이만큼 이상 떨어진다
PATROL_CROSS_MAX = 3      # 순찰 길이 '지나가야 하는 길'과 겹쳐도 되는 칸 수(건널목 정도만): 길을 통째로 막지 못하게
PATROL_MAX_DELAY = 1.2    # 순찰자를 피해 기다려야 하는 시간이 이보다 길면 그 배치는 버린다(초)
PATROL_RESPAWN_CLEAR = 5  # 처치된 순찰형은 플레이어가 순찰 길에서 걸어서 이만큼 이상 떨어졌을 때 제자리에서 다시 나온다
PATROL_TRIES = 14         # 순찰 길 후보를 만들어 보는 횟수(순찰자 한 명당)
def is_night(stage):
    """짝수 단계는 밤(손전등 시야), 홀수 단계는 낮. 밤에는 빛이 닿는 범위 밖의 추격자가 보이지 않는다."""
    return stage % 2 == 0


def flash_radius(stage):
    """밤 단계에서 손전등이 비추는 반경(칸): 모든 단계 8칸(후반 야간도 초반만큼 넓게)."""
    return 8.0


GUARD_DETECT = 6    # 길목 차단형이 자리를 박차고 쫓아오는 거리(걸어서 칸 수)
GUARD_LOSE = 12      # 쫓다가 이 거리보다 멀어지면 포기하고 자기 자리로 돌아감
ROLE_ORDER = ("hunter", "guard")  # 쫓아오는 적이 여럿일 때 앞에서부터 맡는 역할(순찰형은 따로, patrol_count만큼)
REF_PLAYER_STEP = 0.11  # 추격자 속도표를 만들 때 기준으로 삼은 플레이어 속도 (아래 stage_params 참고)

# 보통 사람 기준: 판을 보고 정하느라 1.5초 뒤에 움직이기 시작하고, 플레이어 최대 속도보다 조금 느리게(칸당 0.15초) 간다.
# 추격자 배치는 이 사람이 최단 경로로 가도 잡히지 않는 여유(초)를 단계별로 정해서 맞춘다.
HUMAN_DELAY = 1.5
HUMAN_STEP = 0.15


MENU_LABELS = ["게임 시작하기", "설명서", "종료"]
# 모드 선택 화면: (이름, 한 줄 설명). 마지막 줄은 '뒤로'
MODE_CHOICES = [
    ("빠른 체험 (6단계)", "짧고 굵게! 후반 기믹을 일찍 만나는 압축판"),
    ("표준 모드 (10단계)", "처음부터 차근차근 10단계까지 도전"),
    ("뒤로", ""),
]

# 설명서: 페이지마다 (제목, [(아이콘, 소제목, 설명), ...]). 게임 규칙이 바뀌면 여기도 같이 고칠 것.
MANUAL_PAGES = [
    ("조작키", [
        ("player", "이동", "방향키 또는 W A S D. 모퉁이 직전에 꺾을 방향키를 미리 눌러 두면 0.3초 동안 기억했다가, 꺾을 수 있게 되는 순간 자동으로 꺾습니다."),
        ("arrow", "화살 발사", "N 키. 마지막으로 누른 방향키 쪽으로 쏩니다. 화살이 있을 때만 쏠 수 있습니다."),
        ("bomb", "폭탄 던지기", "B 키. 마지막으로 누른 방향키 쪽으로 던집니다. 폭탄이 있을 때만 던질 수 있습니다."),
        ("none", "시작 / 다음 단계 / 일시정지", "Enter 또는 스페이스. 게임 중 P 는 일시정지(소리 크기도 여기서 조절), M 은 소리 끄기·켜기, Esc 는 메뉴로 돌아가기입니다."),
        ("exit", "목표", "초록색 출구에 도착하면 다음 단계로 넘어갑니다. 표준 모드는 총 %d단계, 빠른 체험은 6단계를 모두 통과하면 탈출 성공!" % FINAL_STAGE),
    ]),
    ("추격자 유형", [
        ("red", "사냥꾼 (빨강)", "항상 플레이어의 위치를 알고, 벽을 돌아 최단 경로로 쫓아옵니다."),
        ("orange", "순찰형 (주황)", "쫓아오지 않고, 정해진 길만 끝까지 갔다가 되돌아오기를 계속합니다. 주간에는 다니는 길이 주황 점선으로 보이고(야간엔 안 보임, 양 끝은 큰 점), 가까이 가도 모르는 척하지만 닿으면 잡히니, 길목에서 기다렸다가 지나간 틈에 몰래 건너세요. 점점 많아집니다."),
        ("purple", "길목 차단형 (보라)", "한 길목을 막고 서서 움직이지 않다가, %d칸 안으로 들어오면 쫓아옵니다(쫓는 동안은 빨강). %d칸 넘게 벌어지면 포기하고 자기 자리로 돌아갑니다." % (GUARD_DETECT, GUARD_LOSE)),
        ("none", "등장 수 (표준 모드)", "쫓아오는 적(빨강·보라)은 1~5단계 1명, 6단계부터 2명. 주황은 1~2단계 1명, 3~4단계 2명, 5~6단계 3명, 7~8단계 4명, 9단계부터 5명. 닿으면 게임 오버이고, 쫓아온 길을 선으로 보여 줍니다."),
    ]),
    ("아이템", [
        ("arrow", "화살", "먹으면 화살 1발(최대 3발). N 키로 쏘면 꼬리를 남기며 직선으로 날아가 벽에서 불꽃과 함께 멈추고, 맞은 추격자는 쓰러집니다."),
        ("none", "추격자 재등장", "쓰러진 추격자는 %d초 뒤 플레이어에게서 먼 곳에 다시 나타납니다. 일직선 복도에서 노려 보세요." % int(RESPAWN_TIME)),
        ("shield", "방패", "%d단계부터 나옵니다. 먹으면 하늘색 고리가 생기고, 추격자에게 닿아도 한 번은 막아 줍니다. 깨진 뒤 %.1f초는 잡히지 않으니 그 사이에 도망치세요." % (SHIELD_FROM, SHIELD_GRACE)),
        ("none", "등장 위치", "화살은 2단계부터 1개, 4단계부터 2개. 길에서 조금 벗어난 곳에 있어서 먹으려면 돌아가야 합니다. 먹은 화살·방패는 약 %d초 뒤 먼 곳에 다시 나타납니다. 남은 아이템은 다음 단계로 가져가지 않습니다." % int(ITEM_RESPAWN_TIME)),
    ]),
    ("폭탄", [
        ("bomb", "폭탄", "%d단계부터 나옵니다. 먹으면 폭탄 1개(최대 %d개). B 키로 던지면 날아가다가 추격자에 닿거나, 벽 앞에서, 또는 %d칸을 날아가면 터집니다." % (BOMB_FROM, BOMB_MAX, BOMB_RANGE)),
        ("none", "폭발 범위", "터진 곳에서 걸어서 %d칸 안에 있는 추격자는 모두 쓰러집니다. 벽 너머는 닿지 않으니, 벽을 돌아가야 하는 곳의 추격자는 안전합니다. 내 폭탄에 나는 다치지 않습니다." % BOMB_RADIUS),
        ("none", "화살과의 차이", "화살은 한 줄로 날아가 맨 앞의 한 명만 쓰러뜨리고, 폭탄은 모여 있는 여럿을 한꺼번에 쓰러뜨립니다. 쓰러진 추격자는 %d초 뒤 다시 나타납니다." % int(RESPAWN_TIME)),
        ("none", "다시 나타남", "먹은 폭탄도 약 %d초 뒤 먼 곳에 다시 나타납니다. 단계가 바뀌면 남은 폭탄은 사라집니다." % int(ITEM_RESPAWN_TIME)),
    ]),
    ("열쇠와 출구", [
        ("key", "열쇠", "%d단계부터 미로 곳곳에 열쇠가 있습니다. 길에서 벗어난 곳까지 돌아다니며 모두 모아야 출구가 열립니다." % KEY_FROM),
        ("exit", "잠긴 출구", "열쇠가 모자라면 출구에 서도 클리어되지 않습니다. 잠긴 출구는 어둡게 보이고, 모두 모으면 초록색으로 켜집니다."),
        ("none", "열쇠 개수", "3~6단계 1개, 7단계부터 2개. 위쪽 정보줄에서 모은 개수를 볼 수 있습니다."),
        ("none", "요령", "열쇠를 모으러 가는 길에도 추격자는 쫓아옵니다. 화살과 방패를 챙기고, 밤 단계에서는 보이지 않는 쪽을 조심하세요."),
    ]),
    ("손전등 시야", [
        ("player", "주간과 야간", "홀수 단계는 주간(밝음), 짝수 단계는 야간(밤)입니다. 야간에는 미로가 어두워지고 플레이어 둘레의 밝은 원(손전등) 안만 환하게 보이며, 그 밖에 있는 추격자는 보이지 않습니다."),
        ("none", "손전등 반경", "어느 단계의 야간이든 플레이어 둘레 %d칸까지 보입니다." % flash_radius(2)),
        ("none", "대처법", "보이지 않는 곳에서도 추격자는 똑같이 움직입니다. 소리 없이 다가오니, 갈림길에서 뒤를 조심하고 화살은 아껴 두세요."),
        ("none", "게임 오버", "잡히면 모든 추격자와 추격 경로가 다시 보입니다."),
    ]),
    ("게임 모드", [
        ("none", "표준 모드 (%d단계)" % FINAL_STAGE, "처음부터 천천히 기믹을 배우며 끝까지 가는 기본 모드입니다. 이 설명서의 'N단계부터' 숫자는 모두 표준 모드 기준입니다."),
        ("none", "빠른 체험 (6단계)", "몇 분 안에 즐기는 짧은 모드입니다. 표준 모드 후반에 나오는 폭탄·열쇠 2개·많은 순찰형을 일찍 만나므로, 쉬운 판이 아니라 압축한 판입니다."),
        ("none", "주간과 야간", "두 모드 모두 홀수 단계는 주간, 짝수 단계는 야간입니다."),
        ("none", "기록", "기록(최고 단계·최단 시간·도전 횟수)은 모드별로 따로 저장됩니다."),
    ]),
]


PAUSE_LABELS = ["계속하기", "효과음", "배경 음악", "메뉴로 나가기"]
PAUSE_PANEL = pygame.Rect(WIN_W // 2 - 300, 130, 600, 470)


def pause_rects():
    """일시정지 화면의 줄(버튼) 영역. 그리기와 마우스 판정에 같이 쓴다."""
    w, h, gap = 480, 58, 16
    x = (WIN_W - w) // 2
    return [pygame.Rect(x, 262 + i * (h + gap), w, h) for i in range(len(PAUSE_LABELS))]


def pause_bar(row):
    """효과음·배경 음악 줄 안의 크기 막대 영역(클릭하면 그 위치로 크기가 정해진다)."""
    return pygame.Rect(row.right - 262, row.y + 12, 240, 34)


def pause_hit(pos):
    """마우스 위치 → (줄 번호, 막대 위의 크기 값 또는 None). 아무 데도 아니면 (None, None)."""
    for i, r in enumerate(pause_rects()):
        if r.collidepoint(pos):
            bar = pause_bar(r)
            if i in (1, 2) and bar.inflate(8, 0).collidepoint(pos):
                return i, max(0, min(10, round((pos[0] - bar.x) / bar.w * 10)))
            return i, None
    return None, None


def menu_rects():
    """메뉴 버튼 영역(마우스 클릭 판정과 그리기에 같이 쓴다)."""
    w, h, gap = 380, 58, 20
    x = (WIN_W - w) // 2
    return [pygame.Rect(x, 330 + i * (h + gap), w, h) for i in range(len(MENU_LABELS))]


def mode_rects():
    """모드 선택 화면: 큰 카드 두 장(빠른 체험, 표준 모드)과 작은 '뒤로' 버튼."""
    w = 460
    x = (WIN_W - w) // 2
    return [pygame.Rect(x, 290, w, 92), pygame.Rect(x, 402, w, 92), pygame.Rect((WIN_W - 240) // 2, 520, 240, 52)]


def mode_hit(pos):
    for i, r in enumerate(mode_rects()):
        if r.collidepoint(pos):
            return i
    return None


def menu_hit(pos):
    for i, r in enumerate(menu_rects()):
        if r.collidepoint(pos):
            return i
    return None


MANUAL_BTNS = {
    "prev": pygame.Rect(50, 628, 150, 46),
    "next": pygame.Rect(WIN_W - 200, 628, 150, 46),
    "back": pygame.Rect(WIN_W // 2 - 140, 628, 280, 46),
}


def manual_hit(pos, page):
    """설명서 화면에서 누른 버튼 이름(prev/next/back), 없으면 None. 첫 쪽엔 이전, 마지막 쪽엔 다음 버튼이 없다."""
    for name, r in MANUAL_BTNS.items():
        if name == "prev" and page == 0:
            continue
        if name == "next" and page == len(MANUAL_PAGES) - 1:
            continue
        if r.collidepoint(pos):
            return name
    return None


def item_kinds(stage):
    """단계별로 미로에 놓이는 아이템. 1단계는 아이템 없이 달리기만, 2단계부터 화살, 4단계부터 화살 2개, 3단계부터 방패 1개.
    (아이템은 도움만 되므로 난이도 설계의 공평성 계산에는 영향이 없다.)"""
    if stage < 2:
        return []
    kinds = ["arrow"] if stage < 4 else ["arrow", "arrow"]
    if stage >= SHIELD_FROM:
        kinds = kinds + ["shield"]
    if stage >= BOMB_FROM:
        kinds = kinds + ["bomb"]
    return kinds


def stage_keys(stage):
    """단계별로 모아야 하는 열쇠 수: 3~6단계 1개, 7단계부터 2개 (1~2단계는 없음).
    (열쇠 3개는 봇 시험에서 9단계 탈출률이 10%라 너무 어려워 뺐다.)"""
    return 0 if stage < KEY_FROM else 1 if stage < 7 else 2


def slack_window(stage):
    """단계별 여유 시간 범위(초): 초반은 넉넉하게, 단계가 오를수록 빠듯하게 (최소 0.5초 여유는 유지)."""
    lo = max(0.5, 2.5 - 0.25 * (stage - 1))
    return lo, lo + 2.0

KEY_DIRS = {
    pygame.K_RIGHT: (1, 0), pygame.K_d: (1, 0),
    pygame.K_LEFT: (-1, 0), pygame.K_a: (-1, 0),
    pygame.K_DOWN: (0, 1), pygame.K_s: (0, 1),
    pygame.K_UP: (0, -1), pygame.K_w: (0, -1),
}


def patrol_count(stage):
    """순찰형(주황) 수: 1~2단계 1명, 3~4단계 2명, 5~6단계 3명, 7~8단계 4명, 9단계부터 5명."""
    return min(5, (stage + 1) // 2)


def stage_params(stage):
    """단계별 미로 크기, 추격자 수와 한 칸 이동 시간."""
    cw = min(8 + 2 * (stage - 1), 28)
    ch = min(6 + (stage - 1), 18)
    chasers = 1 if stage < 6 else 2   # 쫓아오는 적(사냥꾼, 6단계부터 길목 차단형 추가). 순찰형은 patrol_count
    # 추격자 속도는 플레이어 속도에 비례시킨다: 플레이어를 늦추거나 빠르게 해도
    # '추격자가 플레이어보다 몇 배 느린가'(따돌릴 수 있는 정도)는 그대로 유지된다.
    step = max(0.15, 0.30 - 0.02 * (stage - 1)) * PLAYER_STEP / REF_PLAYER_STEP
    return cw, ch, chasers, step


class Mover:
    """칸 단위로 움직이면서 화면에는 부드럽게 보이게 하는 이동 객체."""

    def __init__(self, pos):
        self.pos = pos
        self.prev = pos
        self.t = 1.0  # 0~1, 1이면 도착 완료
        self.trail = [pos]  # 지나온 칸 기록 (게임 오버 때 추격 경로로 보여 줌)
        self.role = "hunter"   # hunter: 항상 플레이어 위치를 알고 쫓음 / patrol: 정해진 길만 오감(쫓지 않음) / guard: 자리를 지키다 가까우면 쫓음
        self.patrol_path = None  # 순찰형: 오가는 길(칸 목록, 양 끝에서 되돌아옴)
        self.pidx = 0            # 순찰형: 길 위에서 지금 서 있는 번호
        self.pdir = 1            # 순찰형: 가는 방향(+1/-1)
        self.chasing = False   # 길목 차단형: 플레이어를 쫓는 중인지
        self.post = None       # 길목 차단형: 지키는 자리

    def move_to(self, pos):
        self.prev, self.pos, self.t = self.pos, pos, 0.0
        self.trail.append(pos)

    def draw_pos(self):
        return (self.prev[0] + (self.pos[0] - self.prev[0]) * self.t,
                self.prev[1] + (self.pos[1] - self.prev[1]) * self.t)


class Item:
    """미로 위에 놓인 아이템. kind: arrow(화살 보급)"""

    def __init__(self, kind, pos):
        self.kind = kind
        self.pos = pos


class Game:
    """게임 상태와 규칙. 화면이 없어도 update()로 돌릴 수 있다 (테스트용)."""

    def __init__(self, rng=None, records_path=None):
        self.rng = rng or random.Random()
        self.records_path = records_path   # 기록 파일 위치(없으면 기록을 저장하지 않음: 테스트용)
        self.records = records.load(records_path) if records_path else records.default_records()
        self.new_record = False            # 방금 끝낸 도전이 최단 시간 신기록인지
        self.mode = "standard"  # standard(표준 10단계) / quick(빠른 체험 6단계)
        self.stage = 1
        self.total_time = 0.0  # 지금까지 깬 단계들에 걸린 시간 합계
        self.kills = 0         # 이번 도전에서 처치한 추격자 수
        self.ammo = 0          # 가진 화살 수
        self.bombs = 0         # 가진 폭탄 수
        self.events = []       # 소리·연출용 사건 알림("fire", "bomb", "explode" ...): 화면 쪽이 가져가서 비운다
        self.facing = (1, 0)   # 바라보는 방향 (화살이 나가는 방향)
        self.state = "menu"  # menu / manual / play / clear / win / over
        self.menu_index = 0      # 메뉴에서 선택된 버튼
        self.mode_index = 0      # 모드 선택 화면에서 선택된 줄
        self.manual_page = 0     # 설명서 쪽 번호
        self.quit_requested = False  # 메뉴에서 '종료'를 골랐는지
        self.paused = False      # 게임 중 일시정지(P)
        self.pause_index = 0     # 일시정지 화면에서 선택한 줄
        self.start_stage()

    @property
    def rec(self):
        """지금 모드의 기록(표준은 최상위, 빠른 체험은 records['quick'])."""
        return self.records["quick"] if self.mode == "quick" else self.records

    @property
    def final_stage(self):
        """이 모드의 마지막 단계 번호."""
        return len(QUICK_LEVELS) if self.mode == "quick" else FINAL_STAGE

    @property
    def level(self):
        """난이도를 정하는 표준 단계 번호. 표준 모드는 보이는 단계와 같고, 빠른 체험은 변환표를 거친다."""
        return QUICK_LEVELS[self.stage - 1] if self.mode == "quick" else self.stage

    def start_stage(self):
        """미로와 추격자 위치를 만든다. 보통 사람이 최단 경로로 가도 잡히지 않되,
        단계가 오를수록 여유가 줄어들도록 추격자를 '여유 시간 범위'에 맞는 칸에 놓는다."""
        level = self.level
        cw, ch, n_chasers, self.chaser_step = stage_params(level)
        lo, hi = slack_window(level)
        n_patrol = patrol_count(level)
        start = (1, 1)
        picks, fallback = [], None
        protect = 0
        patrols, p_delay = [], 0.0
        for attempt in range(60):  # 판 자체를 다시 만드는 횟수
            self.grid = generate_maze(cw, ch, self.rng)
            self._reach = {}   # 이 미로에서 칸별 걸어서 거리 계산 결과 (pick_spread가 같은 계산을 반복하지 않게)
            self.exit = farthest_floor(self.grid, start)
            key_tiles = self.pick_keys(start, self.exit, stage_keys(level))
            # 순찰형(주황)의 길을 먼저 정한다: 쫓지는 않지만 길을 건널 때 기다려야 할 수 있어, 그 시간만큼 추격자 배치의 여유를 더 둔다
            patrols, p_delay = self.plan_patrols(start, self.exit, key_tiles, n_patrol)
            p_tiles = {q for path in patrols for q in path}
            base_len = len(route_nodes(self.grid, start, self.exit))  # 열쇠로 길어진 경로가 아니라 출구까지의 기본 경로 기준
            min_sep = max(10, int(0.7 * base_len / n_chasers))  # 추격자끼리는 경로 길이를 n등분한 만큼 이상 떨어져 출발
            # 열쇠를 거치는 경로를 '될 수 있는 만큼 길게' 공평하게 만든다: 경로가 길수록 추격자가 먼저 가서 막을 수 있는 칸이
            # 늘어 안전한 자리가 없어지므로, 안 되면 마지막 열쇠부터 하나씩 빼고 다시 시도한다 (남은 구간은 속도·화살·방패로 대응).
            # 먼저 미로를 새로 뽑아 가며 '열쇠를 모두 거치는 경로' 전체를 보장하는 판을 찾고(열쇠가 많을수록 어려우니 시도 횟수를 줄임),
            # 그래도 없으면 그때부터 보장 범위를 줄인다.
            full_tries = 40 // max(1, len(key_tiles)) ** 2
            lowest = len(key_tiles) if attempt < full_tries else 0
            for protect in range(len(key_tiles), lowest - 1, -1):
                slack, route = chaser_slack_map(self.grid, start, self.exit, HUMAN_STEP,
                                                self.chaser_step, GRACE, HUMAN_DELAY + p_delay, via=key_tiles[:protect])
                off_route = [p for p in slack if p not in route and p not in p_tiles]
                spots = [p for p in off_route if lo <= slack[p] <= hi]
                picks = self.pick_spread(spots, n_chasers, min_sep)
                if picks:
                    break
            if picks:
                break
            if fallback is None:  # 범위에 맞는 칸이 없을 때를 대비해 여유가 충분한 칸을 기억 (그 판의 미로와 함께)
                safe_enough = [p for p in off_route if slack[p] >= lo]
                fp = self.pick_spread(safe_enough, n_chasers, min_sep // 2)
                if fp:
                    fallback = (self.grid, self.exit, key_tiles, fp, route, patrols, p_delay)  # (이 경우 보장 구간은 0으로 본다)
        if not picks:
            protect = 0
            if fallback:
                self.grid, self.exit, key_tiles, picks, route, patrols, p_delay = fallback
            else:
                picks = sorted(off_route, key=lambda p: -slack[p])[:n_chasers]
        self.player = Mover(start)
        self.chasers = [Mover(p) for p in picks]
        for i, c in enumerate(self.chasers):  # 역할 배정: 사냥꾼, 길목 차단형
            self.assign_role(c, ROLE_ORDER[i % len(ROLE_ORDER)])
        self.chasers += [self.new_patroller(path) for path in patrols]   # 순찰형(주황): 쫓지 않고 정해진 길만 오간다
        self.patrol_paths = [list(path) for path in patrols]
        self.patrol_delay = p_delay   # 순찰자를 피해 기다려야 할 수 있는 시간(초): 추격자 배치의 여유에 이미 반영됨
        route_tiles = set(chain_route(self.grid, [start, *key_tiles, self.exit]))   # 아이템은 열쇠를 거치는 전체 경로에서 벗어난 곳에
        blocked = set(picks) | {start, self.exit} | set(key_tiles) | {q for path in patrols for q in path}
        self.items = [Item(k, p) for k, p in
                      place_items(self.grid, route_tiles, blocked, item_kinds(level), self.rng)]
        self.items += [Item("key", p) for p in key_tiles]   # 열쇠: 모두 모아야 출구가 열린다
        self.key_total, self.keys_got = len(key_tiles), 0
        self.key_order = list(key_tiles)   # 열쇠를 모으는 기준 순서
        self.protect_keys = protect        # 추격자 배치가 '열쇠 몇 개를 거치는 경로'까지 공평함을 보장하는지
        self._reach = {}
        self.ammo = 0       # 화살은 단계마다 새로 시작한다 (남은 화살을 다음 단계로 가져가지 않음)
        self.arrows = []    # 날아가는 화살들
        self.bombs = 0      # 폭탄도 단계마다 새로 시작
        self.bomb_shots = []  # 날아가는 폭탄들
        self.blasts = []      # 폭발 연출 [{'pos': 칸, 'age': 지난 시간}]
        self.fire_cd = 0.0  # 다음 발사까지 남은 시간
        self.item_respawns = []   # 먹은 아이템이 다시 나타나기까지 [남은 시간, 종류] 목록
        self.shield = False       # 방패를 들고 있는지 (단계가 바뀌면 초기화)
        self.shield_left = 0.0    # 방패가 깨진 뒤 남은 무적 시간(초)
        self.facing = (1, 0)
        self.respawns = []  # 처치된 추격자가 다시 나타나기까지 남은 시간(초) 목록
        self.respawn_roles = []  # 위 목록과 같은 순서의 역할(되살아날 때 같은 역할로)
        self.respawn_paths = []  # 위 목록과 같은 순서의 순찰 길(순찰형이 아니면 None)
        self.player_timer = 0.0
        self.chaser_timer = 0.0
        self.grace = GRACE
        self.elapsed = 0.0
        self.death_paths = []

    def pick_keys(self, start, goal, n):
        """열쇠 n개를 놓을 칸을 '가는 순서'대로 돌려준다. 시작점·출구에서 충분히 떨어지고 서로도 떨어진 곳을 고르며,
        자리가 없으면 개수를 줄인다. 순서는 시작점에서 가까운 것부터 차례로 (공평성 계산의 기준 경로가 된다)."""
        if n <= 0:
            return []
        d_start, d_goal = bfs_distances(self.grid, start), bfs_distances(self.grid, goal)
        cands = [p for p, d in d_start.items() if d >= KEY_MIN_DIST and p != goal and d_goal.get(p, 0) >= 4]
        for want in range(n, 0, -1):
            for sep in (KEY_SEP, KEY_SEP // 2):
                picks = self.pick_spread(cands, want, sep) if want > 1 else (self.rng.sample(cands, 1) if cands else [])
                if picks:
                    order, cur = [], start
                    left = list(picks)
                    while left:
                        dist = bfs_distances(self.grid, cur)
                        nxt = min(left, key=lambda q: dist.get(q, 1 << 30))
                        left.remove(nxt)
                        order.append(nxt)
                        cur = nxt
                    return order
        return []

    def respawn_items(self, dt):
        """먹은 화살·방패를 시간이 지나면 플레이어에게서 먼 곳(걸어서 ITEM_RESPAWN_FAR칸 이상)에 다시 놓는다."""
        for entry in list(self.item_respawns):
            entry[0] -= dt
            if entry[0] > 0:
                continue
            dist = bfs_distances(self.grid, self.player.pos)
            used = {it.pos for it in self.items} | {c.pos for c in self.chasers} | {self.exit, (1, 1)}
            cands = [p for p, d in dist.items() if d >= ITEM_RESPAWN_FAR and p not in used]
            if cands:   # 놓을 곳이 없으면 다음 프레임에 다시 시도
                self.items.append(Item(entry[1], self.rng.choice(cands)))
                self.item_respawns.remove(entry)

    def exit_open(self):
        """열쇠를 모두 모아 출구가 열렸는지."""
        return self.keys_got >= self.key_total

    def pick_spread(self, spots, n, min_sep):
        """spots에서 모든 쌍이 서로 '걸어서' min_sep칸 이상 떨어진 n곳을 무작위로 고른다 (없으면 빈 목록).
        화면상 거리가 아니라 걸어야 하는 거리를 쓴다: 벽 하나 사이로 가까워 보여도 길이 멀면 떨어진 것."""
        if len(spots) < n:
            return []
        for _ in range(60):
            picks = self.rng.sample(spots, n)
            if n == 1:
                return picks
            ok = True
            for i, a in enumerate(picks[:-1]):
                reach = self._reach.get(a)
                if reach is None:
                    reach = self._reach[a] = bfs_distances(self.grid, a)
                if any(reach.get(b, 1 << 30) < min_sep for b in picks[i + 1:]):
                    ok = False
                    break
            if ok:
                return picks
        return []

    def menu_move(self, d):
        self.menu_index = (self.menu_index + d) % len(MENU_LABELS)

    def menu_activate(self):
        """선택된 메뉴 버튼 실행: 0 게임 시작하기(모드 선택 화면으로) / 1 설명서 / 2 종료."""
        if self.menu_index == 0:
            self.state = "modes"
        elif self.menu_index == 1:
            self.manual_page = 0
            self.state = "manual"
        else:
            self.quit_requested = True

    def mode_move(self, d):
        self.mode_index = (self.mode_index + d) % len(MODE_CHOICES)

    def mode_activate(self):
        """모드 선택 화면에서 고른 줄 실행: 0 빠른 체험 / 1 표준 모드 / 2 뒤로."""
        if self.mode_index in (0, 1):
            self.mode = "quick" if self.mode_index == 0 else "standard"
            self.restart()
        else:
            self.to_menu()

    def manual_move(self, d):
        self.manual_page = max(0, min(len(MANUAL_PAGES) - 1, self.manual_page + d))

    def to_menu(self):
        self.state = "menu"
        self.paused = False

    def toggle_pause(self):
        """게임 중이면 일시정지/계속하기를 바꾼다. 바뀌었으면 True."""
        if self.state != "play":
            return False
        self.paused = not self.paused
        self.pause_index = 0
        return True

    def save_records(self):
        if self.records_path:
            records.save(self.records_path, self.records)

    def note_stage(self):
        """지금 단계에 들어섰음을 기록한다 (최고 단계)."""
        if self.stage > self.rec["best_stage"]:
            self.rec["best_stage"] = self.stage
            self.save_records()

    def record_win(self):
        """전체 클리어를 기록한다: 클리어 횟수와 최단 시간."""
        rec = self.rec
        rec["clears"] += 1
        best = rec["best_time"]
        self.new_record = best is None or self.total_time < best
        if self.new_record:
            rec["best_time"] = round(self.total_time, 1)
        self.save_records()

    def next_stage(self):
        self.stage += 1
        self.start_stage()
        self.paused = False
        self.state = "play"
        self.note_stage()

    def restart(self):
        self.stage = 1
        self.total_time = 0.0
        self.kills = 0
        self.ammo = 0
        self.new_record = False
        self.start_stage()
        self.paused = False
        self.state = "play"
        self.rec["attempts"] += 1  # 새로 시작할 때마다 도전 1회
        self.save_records()
        self.note_stage()

    def player_step(self):
        """플레이어가 한 칸 가는 데 걸리는 시간(초)."""
        return PLAYER_STEP

    def pickup(self):
        """플레이어가 서 있는 칸에 아이템이 있으면 먹는다."""
        for it in list(self.items):
            if it.pos == self.player.pos:
                self.items.remove(it)
                self.events.append({"shield": "shield", "key": "key"}.get(it.kind, "pickup"))
                if it.kind == "arrow":
                    self.ammo = min(ARROW_MAX, self.ammo + ARROW_PER_ITEM)
                    self.item_respawns.append([ITEM_RESPAWN_TIME, "arrow"])
                elif it.kind == "shield":
                    self.shield = True
                    self.item_respawns.append([ITEM_RESPAWN_TIME, "shield"])
                elif it.kind == "bomb":
                    self.bombs = min(BOMB_MAX, self.bombs + 1)
                    self.item_respawns.append([ITEM_RESPAWN_TIME, "bomb"])
                elif it.kind == "key":
                    self.keys_got += 1   # 열쇠는 다시 나오지 않는다

    def face(self, d):
        """바라보는 방향을 바꾼다 (방향키를 누르면, 벽에 막혀 못 가더라도 그쪽을 본다)."""
        self.facing = d

    def fire(self):
        """바라보는 방향으로 화살을 쏜다. 쏘았으면 True."""
        if self.state != "play" or self.paused or self.ammo <= 0 or self.fire_cd > 0:
            return False
        self.ammo -= 1
        self.fire_cd = FIRE_COOLDOWN
        px, py = self.player.pos
        self.arrows.append({"x": float(px), "y": float(py), "d": self.facing, "tile": (px, py)})
        self.events.append("fire")
        return True

    def fire_bomb(self):
        """바라보는 방향으로 폭탄을 던진다. 던졌으면 True."""
        if self.state != "play" or self.paused or self.bombs <= 0 or self.fire_cd > 0:
            return False
        self.bombs -= 1
        self.fire_cd = FIRE_COOLDOWN
        px, py = self.player.pos
        self.bomb_shots.append({"x": float(px), "y": float(py), "d": self.facing, "tile": (px, py), "left": float(BOMB_RANGE)})
        self.events.append("bomb")
        return True

    def blast_tiles(self, center):
        """폭발 범위: center에서 걸어서 BOMB_RADIUS칸 안의 길 칸들(벽을 돌아가야 하는 곳은 제외)."""
        seen, frontier = {center: 0}, [center]
        while frontier:
            cur = frontier.pop(0)
            if seen[cur] >= BOMB_RADIUS:
                continue
            for n in neighbors(self.grid, cur):
                if n not in seen:
                    seen[n] = seen[cur] + 1
                    frontier.append(n)
        return set(seen)

    def explode(self, tile):
        """tile에서 폭탄이 터진다: 범위 안의 추격자는 모두 쓰러진다. 플레이어는 다치지 않는다."""
        area = self.blast_tiles(tile)
        for c in list(self.chasers):
            dx, dy = c.draw_pos()
            if c.pos in area or (int(math.floor(dx + 0.5)), int(math.floor(dy + 0.5))) in area:
                self.kill_chaser(c)
        self.blasts.append({"pos": tile, "age": 0.0})
        self.events.append("explode")

    def advance_bombs(self, dt):
        """폭탄을 날린다: 추격자에 닿거나, 벽 앞에 닿거나, 사거리를 다 쓰면 그 자리에서 터진다."""
        for b in list(self.bomb_shots):
            dist = BOMB_SPEED * dt
            while dist > 0 and b in self.bomb_shots:
                step = min(0.25, dist, b["left"])
                dist -= step
                b["left"] -= step
                nx, ny = b["x"] + b["d"][0] * step, b["y"] + b["d"][1] * step
                tile = (int(math.floor(nx + 0.5)), int(math.floor(ny + 0.5)))
                if tile != b["tile"] and not is_floor(self.grid, tile):  # 벽: 직전 칸에서 터진다
                    self.bomb_shots.remove(b)
                    self.explode(b["tile"])
                    break
                b["x"], b["y"], b["tile"] = nx, ny, tile
                hit = any(math.hypot(c.draw_pos()[0] - nx, c.draw_pos()[1] - ny) <= ARROW_HIT_RADIUS for c in self.chasers)
                if hit or b["left"] <= 1e-9:
                    self.bomb_shots.remove(b)
                    self.explode(tile)
                    break
        for bl in list(self.blasts):
            bl["age"] += dt
            if bl["age"] >= BOMB_BLAST_TIME:
                self.blasts.remove(bl)

    def advance_arrows(self, dt):
        """화살을 날린다: 벽을 만나면 사라지고, 길에 있는 첫 추격자를 맞히면 그 추격자가 쓰러진다."""
        for a in list(self.arrows):
            dist = ARROW_SPEED * dt
            while dist > 0:
                step = min(0.25, dist)  # 작게 나눠 움직여 얇은 벽이나 추격자를 건너뛰지 않게 한다
                dist -= step
                a["x"] += a["d"][0] * step
                a["y"] += a["d"][1] * step
                tile = (int(math.floor(a["x"] + 0.5)), int(math.floor(a["y"] + 0.5)))
                if tile != a["tile"]:
                    a["tile"] = tile
                    if not is_floor(self.grid, tile):
                        self.arrows.remove(a)
                        break
                # 화면에 보이는 (부드럽게 움직이는) 위치로 맞았는지 매 걸음 검사한다.
                # 칸 단위로만 검사하면, 마주 오는 추격자가 화살이 있는 칸으로 걸어 들어올 때 화살이 그냥 통과해 버린다.
                hit = [c for c in self.chasers
                       if math.hypot(c.draw_pos()[0] - a["x"], c.draw_pos()[1] - a["y"]) <= ARROW_HIT_RADIUS]
                if hit:
                    best = min(hit, key=lambda c: math.hypot(c.draw_pos()[0] - a["x"], c.draw_pos()[1] - a["y"]))
                    self.kill_chaser(best)
                    self.arrows.remove(a)
                    break

    def flashlight_on(self):
        """손전등 시야가 켜지는 단계인지 (게임 오버·클리어 화면에서는 모두 보여 준다)."""
        return self.state == "play" and is_night(self.stage)

    def visible_chasers(self):
        """화면에 보일 추격자들. 손전등이 켜져 있으면 플레이어 주변 flash_radius칸 안의 추격자만."""
        if not self.flashlight_on():
            return list(self.chasers)
        px, py = self.player.draw_pos()
        return [c for c in self.chasers
                if math.hypot(c.draw_pos()[0] - px, c.draw_pos()[1] - py) <= flash_radius(self.level)]

    def assign_role(self, c, role):
        if role == "guard":
            c.role = "guard"
            c.post = c.pos       # 지키는 자리
            c.chasing = False

    def new_patroller(self, path):
        """순찰형(주황): path의 처음 칸에서 출발해 끝까지 갔다가 되돌아오기를 반복한다. 플레이어를 쫓지 않는다."""
        c = Mover(path[0])
        c.role = "patrol"
        c.patrol_path = list(path)
        return c

    def plan_patrols(self, start, goal, key_tiles, count):
        """순찰형 count명의 순찰 길을 정한다. 돌려주는 값: (길 목록, 그 길들 때문에 사람이 기다려야 하는 시간).

        순찰 길은 시작·출구에서 떨어져 있고, 플레이어가 지나가야 하는 길(열쇠를 거치는 경로)과는 건널목(PATROL_CROSS_MAX칸)까지만 겹친다.
        그리고 '순찰자 움직임을 시뮬레이션해서' 보통 사람이 기다려 가며 끝까지 갈 수 있는지(route_delay), 기다림이 PATROL_MAX_DELAY초
        이하인지 확인한 길만 쓴다. 조건에 맞는 길을 못 찾으면 그만큼 적게 둔다."""
        if count <= 0:
            return [], 0.0
        grid = self.grid
        pts = [start, *key_tiles, goal]
        walk = [start]
        for a, b in zip(pts, pts[1:]):
            walk += astar(grid, a, b)[1:]
        route = set(chain_route(grid, pts)) | set(walk)

        def bfs(p):
            r = self._reach.get(p)
            if r is None:
                r = self._reach[p] = bfs_distances(grid, p)
            return r

        def near(a, limit):
            """a에서 걸어서 limit칸 이내인 칸들의 거리(전체 BFS보다 훨씬 빠르다)."""
            seen, frontier = {a: 0}, [a]
            for d in range(1, limit + 1):
                nxt = []
                for cur in frontier:
                    for n in neighbors(grid, cur):
                        if n not in seen:
                            seen[n] = d
                            nxt.append(n)
                frontier = nxt
            return seen

        d_start, d_goal = bfs(start), bfs(goal)
        ok = lambda q: d_start.get(q, 0) >= PATROL_START_MIN and d_goal.get(q, 1 << 30) >= PATROL_EXIT_MIN
        floor = [q for q in d_start if ok(q)]
        paths, delay = [], 0.0
        for _ in range(count):
            if not floor:
                break
            used = {q for path in paths for q in path}
            cands = []
            for _try in range(PATROL_TRIES):
                a = self.rng.choice(floor)
                ends = [q for q, d in near(a, PATROL_LEN[1]).items() if d >= PATROL_LEN[0] and ok(q)]
                if not ends:
                    continue
                path = astar(grid, a, self.rng.choice(ends))
                if not path or not all(ok(q) for q in path):
                    continue
                cross = sum(1 for q in path if q in route)
                if cross > PATROL_CROSS_MAX or len(used & set(path)) > 2:
                    continue
                cands.append((0 if cross else 1, self.rng.random(), path))   # 건널목이 있는 길(마주칠 일이 있는 길)을 먼저
            cands.sort(key=lambda c: c[:2])
            for _, _, path in cands[:6]:
                d = route_delay(walk, paths + [path], HUMAN_STEP, HUMAN_DELAY, self.chaser_step, GRACE)
                if d is not None and d <= PATROL_MAX_DELAY:
                    paths.append(path)
                    delay = d
                    break
        return paths, delay

    def kill_chaser(self, c):
        self.chasers.remove(c)
        self.events.append("kill")
        self.kills += 1
        self.respawns.append(RESPAWN_TIME)
        self.respawn_roles.append(c.role)
        self.respawn_paths.append(c.patrol_path)

    def chaser_next_tile(self, c):
        """적 c가 이번 칸에 갈 곳. 사냥꾼은 항상 플레이어 쪽 최단 경로, 길목 차단형은 자리를 지키다 가까우면 추격,
        순찰형은 플레이어와 상관없이 정해진 길을 끝까지 갔다가 되돌아온다."""
        if c.role == "patrol":
            path = c.patrol_path
            if not path or len(path) < 2:
                return None
            ni = c.pidx + c.pdir
            if ni < 0 or ni >= len(path):
                c.pdir = -c.pdir
                ni = c.pidx + c.pdir
            c.pidx = ni
            return path[ni]
        path = astar(self.grid, c.pos, self.player.pos)
        if c.role == "hunter":
            return path[1] if path and len(path) > 1 else None
        d = len(path) - 1 if path else 1 << 30
        if not c.chasing and d <= GUARD_DETECT:  # 길목 차단형: 자리를 지키다가 가까이 오면 쫓고, 멀어지면 포기하고 돌아감
            c.chasing = True
        elif c.chasing and d > GUARD_LOSE:
            c.chasing = False
        if c.chasing:
            return path[1] if path and len(path) > 1 else None
        back = astar(self.grid, c.pos, c.post)
        return back[1] if back and len(back) > 1 else None

    def resolve_collisions(self):
        """플레이어와 추격자가 같은 칸이면 잡힘(게임 오버). 게임이 끝났으면 True."""
        if any(c.pos == self.player.pos for c in self.chasers):
            if self.shield_left > 0:      # 방패가 막 깨진 직후의 무적 시간
                return False
            if self.shield:               # 방패가 한 번 막아 준다: 깨지고 잠깐 무적
                self.shield = False
                self.shield_left = SHIELD_GRACE
                self.events.append("shield_break")
                return False
            self.finish_caught()
            return True
        return False

    def spawn_chaser(self, role="hunter", path=None):
        """처치된 적을 다시 내보낸다. 순찰형은 원래 순찰 길의 처음 칸에서, 나머지는 플레이어에게서 먼 곳(걸어서 20칸 이상,
        가능하면 미로의 먼 쪽)에서."""
        if role == "patrol" and path:
            self.chasers.append(self.new_patroller(path))
            return
        if role == "patrol":
            role = "hunter"
        dist = bfs_distances(self.grid, self.player.pos)
        far = max(dist.values())
        cands = [p for p, d in dist.items() if d >= max(20, 0.4 * far) and p != self.exit]
        pos = self.rng.choice(cands) if cands else max(dist, key=dist.get)
        c = Mover(pos)
        self.chasers.append(c)
        self.assign_role(c, role)

    def update(self, dt, held_dir):
        """dt초 진행. held_dir은 이동을 시도할 방향 하나 또는 우선순위 목록 (없으면 None)."""
        self.last_move_dir = None
        if self.state != "play" or self.paused:
            return
        self.elapsed += dt
        self.fire_cd = max(0.0, self.fire_cd - dt)
        self.shield_left = max(0.0, self.shield_left - dt)
        self.respawn_items(dt)
        self.advance_arrows(dt)
        self.advance_bombs(dt)
        for i in range(len(self.respawns) - 1, -1, -1):  # 처치된 적 재등장
            self.respawns[i] -= dt
            if self.respawns[i] > 0:
                continue
            role = self.respawn_roles[i] if i < len(self.respawn_roles) else "hunter"
            path = self.respawn_paths[i] if i < len(self.respawn_paths) else None
            if role == "patrol" and path:   # 플레이어가 순찰 길 가까이에 있으면 잠시 더 기다렸다가 나온다
                near = bfs_distances(self.grid, self.player.pos)
                if min(near.get(q, 1 << 30) for q in path) < PATROL_RESPAWN_CLEAR:
                    self.respawns[i] = 0.5
                    continue
            del self.respawns[i]
            if i < len(self.respawn_roles):
                del self.respawn_roles[i]
            if i < len(self.respawn_paths):
                del self.respawn_paths[i]
            self.spawn_chaser(role, path)
        for m in [self.player, *self.chasers]:
            m.t = min(1.0, m.t + dt / (self.player_step() if m is self.player else self.chaser_step))

        # 플레이어 이동
        self.player_timer = max(0.0, self.player_timer - dt)
        if self.player_timer <= 0:
            # 우선순위 순서대로 갈 수 있는 첫 방향으로 이동 (막힌 방향은 건너뜀)
            if not held_dir:  # None 또는 빈 목록: 누른 키 없음
                dirs = []
            elif isinstance(held_dir[0], int):
                dirs = [held_dir]
            else:
                dirs = held_dir
            for d in dirs:
                nxt = (self.player.pos[0] + d[0], self.player.pos[1] + d[1])
                if not is_floor(self.grid, nxt):
                    continue
                self.player.move_to(nxt)
                self.pickup()
                self.player_timer = self.player_step()
                self.last_move_dir = d
                if self.player.pos == self.exit and not self.exit_open():
                    self.events.append("locked")
                if self.player.pos == self.exit and self.exit_open():
                    self.total_time += self.elapsed
                    self.state = "win" if self.stage >= self.final_stage else "clear"
                    self.events.append("win" if self.state == "win" else "clear")
                    if self.state == "win":
                        self.record_win()
                    return
                if self.resolve_collisions():
                    return
                break

        # 추격자 이동 (출발 대기 후, 매 칸마다 A*로 최단 경로를 다시 계산)
        self.grace = max(0.0, self.grace - dt)
        if self.grace > 0:  # 출발 전에는 제자리
            return
        self.chaser_timer -= dt
        while self.chaser_timer <= 0:
            self.chaser_timer += self.chaser_step
            for c in self.chasers:
                nxt = self.chaser_next_tile(c)
                if nxt:
                    c.move_to(nxt)
            if self.resolve_collisions():
                return

    def finish_caught(self):
        self.state = "over"
        self.events.append("caught")
        self.death_paths = [c.trail for c in self.chasers if c.role != "patrol"]


class View:
    def __init__(self, screen):
        self.screen = screen
        name = pygame.font.match_font("malgungothic,malgun gothic,applegothic,nanumgothic")
        self.font = pygame.font.Font(name, 22)
        self.big = pygame.font.Font(name, 56)
        self.mid = pygame.font.Font(name, 28)
        self.head = pygame.font.Font(name, 24)
        self.body = pygame.font.Font(name, 20)
        self._maze_cache = None  # (grid, 칸 크기, Surface)
        self._shadow_cache = {}
        self._glow_cache = {}
        self._vig_cache = {}
        self._light_cache = {}
        self._arrow_state = {}
        self._deco = None
        self._toast = None
        self.levels = (4, 4)   # 일시정지 화면에 보여 줄 (효과음, 배경 음악) 크기
        self._deco_time = pygame.time.get_ticks() / 1000
        self._sparks = []
        self._blast_seen = set()
        self._fx_time = pygame.time.get_ticks() / 1000

    def show_toast(self, msg):
        self._toast = (msg, pygame.time.get_ticks() + 1500)

    def draw_toast(self):
        if self._toast and pygame.time.get_ticks() < self._toast[1]:
            img = self.mid.render(self._toast[0], True, TEXT_C)
            r = img.get_rect(center=(WIN_W // 2, WIN_H - 60)).inflate(40, 20)
            pygame.draw.rect(self.screen, (14, 18, 36), r, border_radius=12)
            pygame.draw.rect(self.screen, (96, 112, 180), r, 2, border_radius=12)
            self.screen.blit(img, img.get_rect(center=r.center))

    def text(self, font, msg, color, center):
        img = font.render(msg, True, color)
        self.screen.blit(img, img.get_rect(center=center))

    def maze_surface(self, grid, ts):
        """벽·바닥 그림(2.5D)을 Surface 하나로 만들어 둔다. 같은 미로·칸 크기면 다시 그리지 않는다."""
        if self._maze_cache is not None and self._maze_cache[0] is grid and self._maze_cache[1] == ts:
            return self._maze_cache[2]
        rows, cols = len(grid), len(grid[0])
        surf = pygame.Surface((ts * cols, ts * rows), pygame.SRCALPHA)
        h = max(4, int(ts * 0.3))  # 벽 옆면(앞면)의 높이

        def wall(x, y):
            return 0 <= y < rows and 0 <= x < cols and grid[y][x]

        def strip(w, hh, vertical, alpha):  # 한쪽이 진하고 반대쪽으로 옅어지는 그림자 띠
            st = pygame.Surface((w, hh), pygame.SRCALPHA)
            n = hh if vertical else w
            for i in range(n):
                a = int(alpha * (1 - i / n) ** 1.5)
                if vertical:
                    pygame.draw.line(st, (0, 0, 0, a), (0, i), (w, i))
                else:
                    pygame.draw.line(st, (0, 0, 0, a), (i, 0), (i, hh))
            return st

        shadow_s = strip(ts, int(h * 1.1), True, 130)    # 벽 앞면 아래쪽 바닥에 드리운 그림자
        shadow_e = strip(int(h * 0.7), ts, False, 90)    # 왼쪽 벽 옆 바닥의 옅은 그림자
        for y in range(rows):
            for x in range(cols):
                px, py = x * ts, y * ts
                if grid[y][x]:
                    continue
                pygame.draw.rect(surf, FLOOR_C if (x + y) % 2 == 0 else FLOOR_ALT_C, (px, py, ts, ts))
                if wall(x, y - 1):
                    surf.blit(shadow_s, (px, py))
                if wall(x - 1, y):
                    surf.blit(shadow_e, (px, py))
        for y in range(rows):
            for x in range(cols):
                if not grid[y][x]:
                    continue
                px, py = x * ts, y * ts
                if wall(x, y + 1):  # 아래도 벽이면 윗면이 칸 전체
                    pygame.draw.rect(surf, WALL_TOP_C, (px, py, ts, ts))
                else:               # 아래가 길이면 윗면 + 어두운 앞면
                    pygame.draw.rect(surf, WALL_TOP_C, (px, py, ts, ts - h))
                    pygame.draw.rect(surf, WALL_SIDE_C, (px, py + ts - h, ts, h))
                    pygame.draw.line(surf, WALL_EDGE_C, (px, py + ts - h), (px + ts - 1, py + ts - h))
                if not wall(x, y - 1):  # 위가 길이면 윗면 위쪽 모서리를 밝게
                    pygame.draw.line(surf, WALL_LIGHT_C, (px, py), (px + ts - 1, py), 2)
        self._maze_cache = (grid, ts, surf)
        return surf

    def draw(self, g):
        s = self.screen
        s.fill(BG)
        rows, cols = len(g.grid), len(g.grid[0])
        ts = min(WIN_W // cols, (WIN_H - HUD_H) // rows)
        ox = (WIN_W - ts * cols) // 2
        oy = HUD_H + (WIN_H - HUD_H - ts * rows) // 2

        def center(p):
            return (ox + (p[0] + 0.5) * ts, oy + (p[1] + 0.5) * ts)

        s.blit(self.maze_surface(g.grid, ts), (ox, oy))  # 벽·바닥은 단계마다 한 번만 그려 두고 재사용

        ex, ey = center(g.exit)
        self.draw_shadow((ex, ey + ts * 0.34), ts * 0.95, ts * 0.3, 110)
        eb = pygame.Rect(0, 0, ts * 0.8, ts * 0.8)
        eb.center = (ex, ey - ts * 0.05)
        if g.exit_open():  # 열린 출구: 은은하게 빛나는 초록 발판(윗면 + 앞면 두께)
            glow = int(40 + 25 * math.sin(g.elapsed * 4))
            self.draw_glow((ex, ey), ts * 1.1, EXIT_C, glow)
            pygame.draw.rect(s, (40, 130, 75), eb.move(0, ts * 0.1), border_radius=5)
            pygame.draw.rect(s, EXIT_C, eb, border_radius=5)
            pygame.draw.rect(s, (190, 255, 210), eb.inflate(-ts * 0.3, -ts * 0.3), max(2, ts // 14), border_radius=3)
        else:  # 잠긴 출구: 어두운 발판에 자물쇠 모양(테두리 + 가운데 점)
            pygame.draw.rect(s, (40, 48, 46), eb.move(0, ts * 0.1), border_radius=5)
            pygame.draw.rect(s, (70, 84, 78), eb, border_radius=5)
            pygame.draw.rect(s, ITEM_C["key"], eb, max(2, ts // 10), border_radius=5)
            pygame.draw.circle(s, ITEM_C["key"], eb.center, max(2, ts * 0.1))

        if g.state == "play" and not is_night(g.stage):  # 주간에는 순찰 길을 옅은 점선으로 미리 보여 준다(야간엔 숨김)
            s.blit(self.patrol_hint(g, ts), (ox, oy))

        for it in g.items:
            self.draw_item(it.kind, center(it.pos), ts)

        if g.state == "over":  # AI가 어떤 길로 쫓아왔는지 보여 준다
            for path in g.death_paths:
                if len(path) > 1:
                    pygame.draw.lines(s, PATH_C, False, [center(p) for p in path], max(2, ts // 6))

        r = ts * 0.36
        for c in g.visible_chasers():
            col = GUARD_C if c.role == "guard" and not c.chasing else PATROL_C if c.role == "patrol" and not c.chasing else CHASER_C
            cc = center(c.draw_pos())
            pp = center(g.player.draw_pos())
            self.draw_ball(cc, r, col, (pp[0] - cc[0], pp[1] - cc[1]))  # 추격자는 플레이어 쪽을 노려본다
        pc = center(g.player.draw_pos())
        self.draw_ball(pc, r, PLAYER_C, g.facing)
        if g.state == "play" and (g.shield or g.shield_left > 0):  # 방패: 플레이어를 감싸는 고리 (깨진 뒤 무적 동안은 깜빡임)
            if g.shield or int(g.shield_left * 10) % 2 == 0:
                pygame.draw.circle(s, ITEM_C["shield"], pc, r * 1.55, max(2, ts // 8))
        if g.state == "play" and g.ammo > 0:  # 화살을 들고 있으면 바라보는 쪽에 조준점 표시
            fx, fy = g.facing
            pygame.draw.circle(s, ITEM_C["arrow"], (pc[0] + fx * ts * 0.55, pc[1] + fy * ts * 0.55), max(2, ts // 8))
        self.draw_arrow_fx(g, center, ts)
        self.draw_bomb_fx(g, center, ts)

        area = pygame.Rect(ox, oy, ts * cols, ts * rows)
        if g.flashlight_on():
            self.draw_night(area, center(g.player.draw_pos()), flash_radius(g.level) * ts)
        s.blit(self.vignette(area.size), area.topleft)

        # 상단 정보줄
        pygame.draw.rect(s, (12, 14, 20), (0, 0, WIN_W, HUD_H))
        self.text(self.font, f"단계 {g.stage}/{g.final_stage}", TEXT_C, (90, HUD_H // 2))
        self.text(self.font, f"{g.elapsed:5.1f}초", TEXT_C, (WIN_W - 70, HUD_H // 2))
        if g.state == "play":
            msg = f"추격자 출발까지 {g.grace:.1f}초" if g.grace > 0 else "도망쳐!"
            if g.player.pos == g.exit and not g.exit_open():
                msg = f"열쇠가 {g.key_total - g.keys_got}개 더 필요해요!"
            self.text(self.font, msg, CHASER_C if g.grace <= 0 else TEXT_C, (460, HUD_H // 2))
            self.draw_effects(g)

        if g.state == "menu":
            self.draw_menu(g)
        elif g.state == "modes":
            self.draw_modes(g)
        elif g.state == "manual":
            self.draw_manual(g)
        elif g.state == "clear":
            self.panel(pygame.Rect(WIN_W // 2 - 320, 240, 640, 230))
            self.heading(f"단계 {g.stage} 탈출 성공!", EXIT_C, (WIN_W // 2, 320))
            self.text(self.font, "Enter: 다음 단계", TEXT_C, (WIN_W // 2, 400))
        elif g.state == "win":
            self.panel(pygame.Rect(WIN_W // 2 - 380, 215, 760, 330))
            self.heading("전체 탈출 성공!", EXIT_C, (WIN_W // 2, 280))
            self.text(self.mid, f"{g.final_stage}개 단계를 모두 통과했습니다", TEXT_C, (WIN_W // 2, 365))
            self.text(self.mid, f"총 걸린 시간  {g.total_time:.1f}초", PATH_C, (WIN_W // 2, 415))
            self.text(self.font, ("신기록!  " if g.new_record else "") + record_line(g.rec), EXIT_C if g.new_record else (170, 190, 230), (WIN_W // 2, 455))
            self.text(self.font, "Enter 또는 스페이스: 처음부터 다시   |   Esc: 메뉴", TEXT_C, (WIN_W // 2, 500))
        elif g.state == "over":
            band = pygame.Surface((WIN_W, 230), pygame.SRCALPHA)  # 글자가 잘 읽히게 얇은 어두운 띠(추격 경로는 비쳐 보임)
            band.fill((8, 10, 24, 150))
            s.blit(band, (0, 250))
            self.heading("잡혔다!", CHASER_C, (WIN_W // 2, 300))
            self.text(self.font, f"{g.stage}단계에서 종료  |  주황색 선: 쫓아온 길", TEXT_C, (WIN_W // 2, 370))
            self.text(self.font, "R 또는 Enter: 1단계부터 다시   |   Esc: 메뉴", PATH_C, (WIN_W // 2, 410))
            self.text(self.font, record_line(g.rec), (170, 190, 230), (WIN_W // 2, 450))
        if g.paused:
            self.draw_pause(g)
        self.draw_toast()

    def draw_button(self, rect, label, selected):
        """입체 버튼: 아래 그림자 + 두께(앞면) + 윗면. 선택하면 윗면이 밝아지고 살짝 눌린다."""
        s = self.screen
        depth = 7
        top = rect.move(0, 3 if selected else 0)
        self.draw_shadow((rect.centerx, rect.bottom + 6), rect.w * 1.02, 22, 140)
        pygame.draw.rect(s, (22, 26, 48), top.move(0, depth), border_radius=12)
        pygame.draw.rect(s, (86, 104, 176) if selected else (54, 62, 100), top, border_radius=12)
        pygame.draw.rect(s, (130, 150, 220) if selected else (82, 92, 134), top, 2, border_radius=12)
        pygame.draw.line(s, (170, 188, 240) if selected else (104, 116, 160), (top.x + 14, top.y + 3), (top.right - 14, top.y + 3), 2)
        if selected:
            pygame.draw.rect(s, PATH_C, top, 3, border_radius=12)
        self.text(self.mid, label, TEXT_C if selected else (176, 184, 210), top.center)

    def deco_maze(self):
        """메뉴 배경용 장식 미로와 그 안을 달리는 구 캐릭터들(플레이어를 추격자 셋이 줄줄이 쫓는다)."""
        if self._deco is None:
            rng = random.Random(11)
            grid = generate_maze(12, 9, rng)
            floor = [(x, y) for y, row in enumerate(grid) for x, v in enumerate(row) if not v]
            start = rng.choice(floor)
            self._deco = {"grid": grid, "rng": rng, "trail": [start] * 60, "cur": start, "prev": None, "t": 0.0}
        return self._deco

    def draw_deco(self, dt):
        d = self.deco_maze()
        grid, ts = d["grid"], 38
        ox, oy = (WIN_W - ts * len(grid[0])) // 2, (WIN_H - ts * len(grid)) // 2
        self.screen.blit(self.maze_surface(grid, ts), (ox, oy))
        d["t"] += dt * 6.0  # 칸/초
        while d["t"] >= 1.0:  # 한 칸 이동: 막다른 길이 아니면 되돌아가지 않는 쪽으로
            d["t"] -= 1.0
            opts = list(neighbors(grid, d["cur"]))
            fwd = [n for n in opts if n != d["prev"]] or opts
            d["prev"], d["cur"] = d["cur"], d["rng"].choice(fwd)
            d["trail"].append(d["cur"])
            del d["trail"][:-80]
        def pos_at(back):  # 궤적에서 back칸 전 위치(부드럽게 보간)
            tr = d["trail"]
            i = len(tr) - 1 - back
            a, b = tr[i - 1], tr[i]
            f = d["t"]
            return (a[0] + (b[0] - a[0]) * f + 0.5, a[1] + (b[1] - a[1]) * f + 0.5)
        r = ts * 0.36
        for back, col in ((24, GUARD_C), (16, PATROL_C), (9, CHASER_C), (0, PLAYER_C)):
            x, y = pos_at(back)
            ahead = pos_at(max(0, back - 1)) if back else (x + 1, y)
            self.draw_ball((ox + x * ts, oy + y * ts), r, col, (ahead[0] - x, ahead[1] - y))

    def title_text(self, msg, center):
        """제목 글자: 깊은 그림자 + 두께(여러 번 겹침) + 밝은 앞면."""
        for i in range(10, 0, -1):
            self.text(self.big, msg, (20, 24, 50) if i > 4 else (50, 62, 120), (center[0] + i * 0.7, center[1] + i))
        self.text(self.big, msg, (250, 252, 255), center)

    def panel(self, rect):
        """결과 화면용 입체 패널: 화면을 어둡게 하고 그림자·두께가 있는 판을 올린다."""
        self.overlay()
        self.draw_shadow((rect.centerx, rect.bottom + 8), rect.w * 1.05, 36, 160)
        pygame.draw.rect(self.screen, (18, 22, 44), rect.move(0, 8), border_radius=18)
        pygame.draw.rect(self.screen, (40, 48, 86), rect, border_radius=18)
        pygame.draw.rect(self.screen, (96, 112, 180), rect, 3, border_radius=18)
        pygame.draw.line(self.screen, (130, 148, 215), (rect.x + 22, rect.y + 4), (rect.right - 22, rect.y + 4), 2)

    def heading(self, msg, color, center):
        """색이 있는 큰 제목: 그림자 + 두께 + 앞면."""
        dark = tuple(int(v * 0.3) for v in color)
        mid = tuple(int(v * 0.55) for v in color)
        for i in range(8, 0, -1):
            self.text(self.big, msg, dark if i > 3 else mid, (center[0] + i * 0.6, center[1] + i))
        self.text(self.big, msg, color, center)

    def draw_pause(self, g):
        self.panel(PAUSE_PANEL)
        self.heading("일시정지", TEXT_C, (WIN_W // 2, 200))
        for i, (r, label) in enumerate(zip(pause_rects(), PAUSE_LABELS)):
            sel = i == g.pause_index
            if i in (1, 2):
                self.draw_button(r, "", sel)
                top = r.move(0, 3 if sel else 0)
                img = self.mid.render(label, True, TEXT_C if sel else (176, 184, 210))
                self.screen.blit(img, img.get_rect(midleft=(r.x + 26, top.centery)))
                bar, lvl = pause_bar(top), self.levels[i - 1]
                for k in range(10):  # 10칸 막대: 채워진 만큼이 현재 크기
                    cell = pygame.Rect(bar.x + k * 24, bar.y, 20, bar.h)
                    pygame.draw.rect(self.screen, (PATH_C if sel else (120, 150, 230)) if k < lvl else (30, 34, 58), cell, border_radius=4)
                    pygame.draw.rect(self.screen, (20, 24, 44), cell, 1, border_radius=4)
            else:
                self.draw_button(r, label, sel)
        self.text(self.body, "위/아래: 선택   좌/우: 소리 크기   P 또는 Esc: 계속하기   M: 소리 끄기", (150, 160, 190), (WIN_W // 2, 578))

    def draw_modes(self, g):
        self.menu_background()
        self.title_text("모드 선택", (WIN_W // 2, 150))
        self.text(self.mid, "어떻게 즐길까요?", (190, 206, 245), (WIN_W // 2, 232))
        for i, (r, (name, desc)) in enumerate(zip(mode_rects(), MODE_CHOICES)):
            sel = i == g.mode_index
            if i == 2:
                self.draw_button(r, name, sel)
                continue
            self.draw_button(r, "", sel)
            top = r.move(0, 3 if sel else 0)
            self.text(self.mid, name, TEXT_C if sel else (176, 184, 210), (top.centerx, top.y + 31))
            self.text(self.body, desc, (255, 220, 120) if sel else (140, 150, 180), (top.centerx, top.y + 64))
        rec = g.records["quick"] if g.mode_index == 0 else g.records
        if g.mode_index < 2:
            self.text(self.body, ("[빠른 체험] " if g.mode_index == 0 else "[표준 모드] ") + record_line(rec), (170, 190, 230), (WIN_W // 2, 606))
        self.text(self.body, "위/아래 방향키로 선택,  Enter 로 시작  |  Esc = 뒤로", (130, 138, 160), (WIN_W // 2, 650))

    def draw_menu(self, g):
        self.menu_background()
        self.title_text("AI 추격 미로 탈출", (WIN_W // 2, 140))
        self.text(self.mid, "길을 찾아 쫓아오는 AI를 피해 출구까지 탈출하세요", (190, 206, 245), (WIN_W // 2, 232))
        for i, (r, label) in enumerate(zip(menu_rects(), MENU_LABELS)):
            self.draw_button(r, label, i == g.menu_index)
        self.text(self.body, "게임 조작:  이동 = 방향키 / W A S D   |   화살 = N   |   폭탄 = B   |   Esc = 메뉴", (255, 220, 120), (WIN_W // 2, 616))
        self.text(self.body, "위/아래 방향키로 선택,  Enter 로 확인 (마우스도 가능)   |   M = 소리 켜기/끄기", (130, 138, 160), (WIN_W // 2, 650))

    def wrap_text(self, text, font, maxw):
        """줄바꿈: 되도록 띄어쓰기에서 나누고(한 글자만 다음 줄로 떨어지지 않게), 띄어쓰기가 없으면 글자 단위로 나눈다."""
        lines, cur = [], ""
        for ch in text:
            if cur and font.size(cur + ch)[0] > maxw:
                cut = cur.rfind(" ")
                if cut > 0 and len(cur) - cut <= 8:  # 끝에서 8글자 안에 띄어쓰기가 있으면 거기서 나눈다
                    lines.append(cur[:cut])
                    cur = cur[cut + 1:] + ch
                else:
                    lines.append(cur)
                    cur = ch.lstrip()
            else:
                cur += ch
        if cur:
            lines.append(cur)
        return lines

    def draw_icon(self, kind, c):
        s = self.screen
        if kind == "player":
            self.draw_ball(c, 14, PLAYER_C, (0, 1))
        elif kind in ("red", "orange", "purple"):
            self.draw_ball(c, 14, {"red": CHASER_C, "orange": PATROL_C, "purple": GUARD_C}[kind], (0, 1))
        elif kind == "exit":
            pygame.draw.rect(s, EXIT_C, (c[0] - 13, c[1] - 13, 26, 26), border_radius=4)
        elif kind == "bomb":
            self.draw_bomb(c, 11)
        elif kind in ("arrow", "shield", "key"):
            self.draw_item(kind, c, 36)
        else:
            pygame.draw.circle(s, (90, 96, 124), c, 5)

    def menu_background(self):
        now = pygame.time.get_ticks() / 1000
        dt = max(0.0, min(0.05, now - self._deco_time))
        self._deco_time = now
        self.screen.fill(BG)
        self.draw_deco(dt)
        self.screen.blit(self.vignette((WIN_W, WIN_H)), (0, 0))
        dim = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
        dim.fill((8, 10, 24, 190))
        self.screen.blit(dim, (0, 0))

    def draw_manual(self, g):
        self.menu_background()
        page = g.manual_page
        title, entries = MANUAL_PAGES[page]
        self.text(self.mid, f"설명서 ({page + 1}/{len(MANUAL_PAGES)})   {title}", PATH_C, (WIN_W // 2, 72))
        y = 125
        for icon, head, body in entries:
            self.draw_icon(icon, (70, y + 14))
            img = self.head.render(head, True, TEXT_C)
            self.screen.blit(img, (110, y))
            lines = self.wrap_text(body, self.body, WIN_W - 110 - 50)
            for i, line in enumerate(lines):
                self.screen.blit(self.body.render(line, True, (190, 196, 214)), (110, y + 34 + i * 26))
            y += 34 + len(lines) * 26 + 20
        for name, label in (("prev", "< 이전"), ("next", "다음 >"), ("back", "메뉴로 돌아가기")):
            if manual_hit(MANUAL_BTNS[name].center, page) == name:
                self.draw_button(MANUAL_BTNS[name], label, name == "back")
        self.text(self.body, "좌/우 방향키로 쪽 넘기기,  Esc 로 메뉴", (130, 138, 160), (WIN_W // 2, 706))

    def vignette(self, size):
        """미로 화면 가장자리를 어둡게 하는 막(크기별로 한 번만 만든다)."""
        v = self._vig_cache.get(size)
        if v is None:
            n = 48
            small = pygame.Surface((n, n), pygame.SRCALPHA)
            for yy in range(n):
                for xx in range(n):
                    d = math.hypot((xx - n / 2 + 0.5) / (n / 2), (yy - n / 2 + 0.5) / (n / 2))  # 가운데 0, 모서리 1.41
                    small.set_at((xx, yy), (0, 0, 0, int(max(0.0, min(1.0, (d - 0.75) / 0.66)) ** 1.6 * 150)))
            v = pygame.transform.smoothscale(small, size)
            self._vig_cache[size] = v
        return v

    def patrol_hint(self, g, ts):
        """순찰 길을 따라 옅은 주황 점을 찍은 반투명 Surface(판마다 한 번 그려 재사용). 양 끝은 큰 점."""
        key = (id(g.grid), ts, tuple(tuple(p) for p in g.patrol_paths))
        if getattr(self, "_hint_key", None) != key:
            cols, rows = len(g.grid[0]), len(g.grid)
            surf = pygame.Surface((cols * ts, rows * ts), pygame.SRCALPHA)
            for path in g.patrol_paths:
                for i, (x, y) in enumerate(path):
                    pt = ((x + 0.5) * ts, (y + 0.5) * ts)
                    end = i in (0, len(path) - 1)
                    if True:
                        pygame.draw.circle(surf, (*PATROL_C, 210 if end else 160), pt, max(2, ts * (0.27 if end else 0.13)))
            self._hint_key, self._hint_surf = key, surf
        return self._hint_surf

    def draw_night(self, area, pc, radius):
        """밤: 미로 전체를 어둡게 덮고, 플레이어 둘레만 부드럽게 밝힌다(손전등 빛번짐)."""
        key = int(radius)
        mask = self._light_cache.get(key)
        if mask is None:
            mask = pygame.Surface((key * 2, key * 2), pygame.SRCALPHA)
            for i in range(key, 0, -2):
                a = int(NIGHT_DARK * min(1.0, (1 - i / key) * 1.6))  # 가운데는 완전히 밝게, 가장자리는 서서히
                pygame.draw.circle(mask, (0, 0, 0, a), (key, key), i)
            self._light_cache[key] = mask
        dark = pygame.Surface(area.size, pygame.SRCALPHA)
        dark.fill((6, 8, 24, NIGHT_DARK))
        dark.blit(mask, (pc[0] - area.x - key, pc[1] - area.y - key), special_flags=pygame.BLEND_RGBA_SUB)
        self.screen.blit(dark, area.topleft)

    def draw_bomb(self, c, r, shadow=False):
        """폭탄: 어두운 쇠구슬 + 하이라이트 + 타들어 가는 심지(불꽃이 깜빡인다)."""
        s = self.screen
        if shadow:
            self.draw_shadow((c[0], c[1] + r * 1.5), r * 2.0, r * 0.8, 120)
        pygame.draw.circle(s, (20, 22, 30), c, r)
        pygame.draw.circle(s, (58, 62, 80), (c[0] - r * 0.12, c[1] - r * 0.12), r * 0.82)
        pygame.draw.circle(s, (110, 118, 150), (c[0] - r * 0.4, c[1] - r * 0.42), max(1.5, r * 0.24))
        top = (c[0] + r * 0.15, c[1] - r * 0.95)
        pygame.draw.rect(s, (90, 92, 110), (top[0] - r * 0.28, top[1] - r * 0.12, r * 0.56, r * 0.34), border_radius=2)
        tip = (c[0] + r * 0.7, c[1] - r * 1.55)
        pygame.draw.line(s, (200, 170, 110), (top[0], top[1] - r * 0.1), tip, max(2, int(r * 0.2)))
        fl = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 55)
        pygame.draw.circle(s, (255, 150 + int(90 * fl), 40), tip, max(2, r * (0.3 + 0.12 * fl)))
        pygame.draw.circle(s, (255, 245, 190), tip, max(1, r * 0.13))

    def draw_bomb_fx(self, g, center, ts):
        """날아가는 폭탄과 폭발(터진 칸에서 걸어서 갈 수 있는 곳으로만 번지는 불길)."""
        for b in g.bomb_shots:
            self.draw_bomb(center((b["x"], b["y"])), ts * 0.26, shadow=True)
            if self._sparks is not None and random.random() < 0.7:  # 심지에서 튀는 불꽃
                self.add_sparks((b["x"] - b["d"][0] * 0.2, b["y"] - b["d"][1] * 0.2 - 0.25), 1, 1.2, (255, 180, 60), None)
        for bl in g.blasts:
            k = id(bl)
            if k not in self._blast_seen:  # 터진 순간: 불꽃을 사방으로 튀긴다
                self._blast_seen.add(k)
                self.add_sparks(bl["pos"], 30, 7.0, (255, 170, 60), None)
                self.add_sparks(bl["pos"], 14, 4.0, (255, 240, 170), None)
            f = bl["age"] / BOMB_BLAST_TIME
            area = g.blast_tiles(bl["pos"])
            cx0, cy0 = bl["pos"]
            for tile in area:  # 터진 칸에서 번져 나간 길 칸마다 불덩이
                d = abs(tile[0] - cx0) + abs(tile[1] - cy0)
                power = (1 - f) ** 1.2 * (1.0 if d == 0 else 0.85 if d == 1 else 0.65)
                rad = int(ts * (0.75 + 0.45 * f) / 4) * 4
                a1 = min(255, int(255 * power) // 15 * 15 + 15)
                self.draw_glow(center(tile), rad, (255, 90, 20), a1, 0.8)
                self.draw_glow(center(tile), rad * 2 // 3 // 4 * 4, (255, 190, 70), a1, 0.8)
            if f < 0.6:
                self.draw_glow(center(bl["pos"]), int(ts * 0.6 * (1 - f)) // 4 * 4 + 4, (255, 250, 210), 255, 0.6)
        if len(self._blast_seen) > 200:
            self._blast_seen = {id(bl) for bl in g.blasts}

    def draw_arrow(self, c, d, length, shadow=True):
        """입체 화살: 바닥 그림자 + 몸통 + 반짝이는 화살촉 + 붉은 깃. d는 날아가는 방향."""
        s = self.screen
        dx, dy = d
        px, py = -dy, dx
        half = length / 2
        tail = (c[0] - dx * half, c[1] - dy * half)
        tip = (c[0] + dx * half, c[1] + dy * half)
        head = length * 0.34
        base = (tip[0] - dx * head, tip[1] - dy * head)
        if shadow:  # 공중에 떠 있는 느낌: 그림자는 아래로 떨어져 있다
            self.draw_shadow((c[0], c[1] + length * 0.55), abs(dx) * length * 0.8 + length * 0.25, abs(dy) * length * 0.8 + length * 0.18, 110)
        w = max(2, int(length * 0.1))
        pygame.draw.line(s, (120, 80, 40), tail, base, w + 1)
        pygame.draw.line(s, (214, 168, 96), (tail[0] - px * 0.6, tail[1] - py * 0.6), (base[0] - px * 0.6, base[1] - py * 0.6), max(1, w - 1))
        for sgn in (-1, 1):  # 깃
            p0 = (tail[0] + dx * length * 0.28, tail[1] + dy * length * 0.28)
            p1 = (tail[0] - dx * length * 0.08 + px * sgn * length * 0.19, tail[1] - dy * length * 0.08 + py * sgn * length * 0.19)
            p2 = (tail[0] + dx * length * 0.1, tail[1] + dy * length * 0.1)
            pygame.draw.polygon(s, (235, 80, 80) if sgn > 0 else (200, 55, 60), [p0, p1, p2])
        hw = length * 0.2
        pygame.draw.polygon(s, (190, 150, 30), [tip, (base[0] + px * hw, base[1] + py * hw), (base[0] - px * hw, base[1] - py * hw)])
        pygame.draw.polygon(s, (255, 240, 130), [tip, (base[0] + px * hw, base[1] + py * hw), (base[0] - dx * head * 0.15, base[1] - dy * head * 0.15)])

    def draw_arrow_fx(self, g, center, ts):
        """날아가는 화살(꼬리 잔상 포함), 발사 때 번쩍임, 맞거나 벽에 닿을 때 튀는 불꽃."""
        now = pygame.time.get_ticks() / 1000
        dt = max(0.0, min(0.05, now - self._fx_time))
        self._fx_time = now
        live = {}
        for a in g.arrows:
            k = id(a)
            old = self._arrow_state.get(k)
            if old is None:  # 새 화살 = 방금 발사: 플레이어 앞에서 번쩍
                self.add_sparks((a["x"] + a["d"][0] * 0.4, a["y"] + a["d"][1] * 0.4), 6, 3.5, (255, 240, 150), a["d"])
                old = {"trail": []}
            old["trail"].append((a["x"], a["y"]))
            del old["trail"][:-7]
            old["pos"] = (a["x"], a["y"])
            old["d"] = a["d"]
            live[k] = old
        for k, st in self._arrow_state.items():  # 사라진 화살 = 명중 또는 벽에 닿음: 불꽃
            if k not in live and g.state == "play":
                self.add_sparks(st["pos"], 18, 5.5, (255, 215, 90), None)
        self._arrow_state = live
        for st in live.values():
            tr = st["trail"]
            pts = [center(q) for q in tr]
            for i in range(len(pts) - 1):  # 꼬리: 오래될수록 가늘고 어둡게(바닥색에 섞임)
                f = (i + 1) / len(pts)
                col = tuple(int(b + (v - b) * f * 0.9) for b, v in zip(FLOOR_C, (255, 225, 120)))
                pygame.draw.line(self.screen, col, pts[i], pts[i + 1], max(1, int(ts * 0.16 * f)))
            for i, q in enumerate(pts[:-1]):
                f = (i + 1) / len(pts)
                self.draw_glow(q, max(4, int(ts * 0.3 * f)), (255, 225, 120), int(200 * f))
            x, y = st["pos"]
            self.draw_arrow(center((x, y)), st["d"], ts * 0.95)
        alive = []
        for sp in self._sparks:
            sp["life"] -= dt
            if sp["life"] <= 0:
                continue
            sp["x"] += sp["vx"] * dt
            sp["y"] += sp["vy"] * dt
            sp["vx"] *= 0.9
            sp["vy"] *= 0.9
            f = sp["life"] / sp["max"]
            col = tuple(int(v * (0.4 + 0.6 * f)) for v in sp["col"])
            pygame.draw.circle(self.screen, col, center((sp["x"], sp["y"])), max(1.5, ts * 0.2 * f))
            alive.append(sp)
        self._sparks = alive

    def add_sparks(self, pos, n, speed, col, bias):
        for _ in range(n):
            ang = random.uniform(0, math.tau)
            sp = random.uniform(0.4, 1.0) * speed
            vx, vy = math.cos(ang) * sp, math.sin(ang) * sp
            if bias:  # 발사 불꽃은 나가는 방향으로 더 많이
                vx += bias[0] * speed
                vy += bias[1] * speed
            life = random.uniform(0.25, 0.5)
            self._sparks.append({"x": pos[0], "y": pos[1], "vx": vx, "vy": vy, "life": life, "max": life, "col": col})

    def draw_shadow(self, c, w, h, alpha):
        """바닥에 깔리는 타원 그림자(중심 c). 같은 크기는 한 번만 만든다."""
        key = (int(w), int(h), alpha)
        sh = self._shadow_cache.get(key)
        if sh is None:
            sh = pygame.Surface((key[0] + 2, key[1] + 2), pygame.SRCALPHA)
            for i in range(4):  # 겹쳐 그려 가장자리를 부드럽게
                k = 1 - i * 0.2
                pygame.draw.ellipse(sh, (0, 0, 0, alpha // 4 + 4), ((1 + key[0] * (1 - k) / 2), (1 + key[1] * (1 - k) / 2), key[0] * k, key[1] * k))
            self._shadow_cache[key] = sh
        self.screen.blit(sh, (c[0] - sh.get_width() / 2, c[1] - sh.get_height() / 2))

    def draw_glow(self, c, radius, color, alpha, soft=2.0):
        """가운데가 밝고 바깥으로 옅어지는 빛번짐(soft가 작을수록 가장자리까지 진하다)."""
        key = (int(radius), color, alpha, soft)
        gl = self._glow_cache.get(key)
        if gl is None:
            rr = key[0]
            gl = pygame.Surface((rr * 2, rr * 2), pygame.SRCALPHA)
            for i in range(rr, 0, -2):
                pygame.draw.circle(gl, (*color, int(alpha * (1 - i / rr) ** soft) + 1), (rr, rr), i)
            self._glow_cache[key] = gl
        self.screen.blit(gl, (c[0] - gl.get_width() / 2, c[1] - gl.get_height() / 2))

    def draw_ball(self, c, r, color, look):
        """입체 구 캐릭터: 바닥 그림자 + 어두운 밑면 + 밝은 몸 + 하이라이트 + 눈(look 방향을 본다)."""
        s = self.screen
        self.draw_shadow((c[0], c[1] + r * 0.8), r * 2.0, r * 0.75, 150)
        cy = c[1] - r * 0.12
        dark = tuple(int(v * 0.55) for v in color)
        mid = tuple(int(v * 0.85) for v in color)
        pygame.draw.circle(s, dark, (c[0], cy), r)
        pygame.draw.circle(s, mid, (c[0] - r * 0.06, cy - r * 0.08), r * 0.9)
        pygame.draw.circle(s, color, (c[0] - r * 0.14, cy - r * 0.18), r * 0.68)
        hl = tuple(min(255, v + 110) for v in color)
        pygame.draw.circle(s, hl, (c[0] - r * 0.34, cy - r * 0.42), max(1.5, r * 0.2))
        lx, ly = look
        n = math.hypot(lx, ly)
        lx, ly = (lx / n, ly / n) if n > 1e-6 else (0.0, 1.0)
        for side in (-1, 1):  # 눈 두 개: 바라보는 쪽으로 약간 치우치고 눈동자도 그쪽을 본다
            ex = c[0] + side * r * 0.3 + lx * r * 0.25 - ly * side * 0.0
            ey = cy - r * 0.02 + ly * r * 0.2
            pygame.draw.circle(s, (250, 250, 255), (ex, ey), max(2, r * 0.24))
            pygame.draw.circle(s, (20, 22, 34), (ex + lx * r * 0.09, ey + ly * r * 0.09), max(1.5, r * 0.12))

    def draw_item(self, kind, c, ts):
        """아이템 도형: 화살 = 노란 화살표(위쪽을 향한 삼각형 머리 + 몸통)."""
        s, col, r = self.screen, ITEM_C[kind], ts * 0.38
        self.draw_shadow((c[0], c[1] + r * 0.85), r * 1.6, r * 0.5, 120)
        self.draw_glow(c, int(r * 1.8), col, 55)
        if kind == "key":  # 열쇠 = 동그란 머리 + 막대 + 이빨 두 개
            r = r * 1.35   # 작은 칸에서도 눈에 띄게 다른 아이템보다 크게
            pygame.draw.circle(s, col, (c[0] - r * 0.45, c[1]), r * 0.42, max(2, int(ts // 8)))
            pygame.draw.line(s, col, (c[0] - r * 0.05, c[1]), (c[0] + r * 0.85, c[1]), max(2, int(ts // 8)))
            pygame.draw.line(s, col, (c[0] + r * 0.55, c[1]), (c[0] + r * 0.55, c[1] + r * 0.4), max(2, int(ts // 9)))
            pygame.draw.line(s, col, (c[0] + r * 0.85, c[1]), (c[0] + r * 0.85, c[1] + r * 0.4), max(2, int(ts // 9)))
            return
        if kind == "bomb":
            self.draw_bomb(c, ts * 0.3)
            return
        if kind == "shield":  # 방패 = 하늘색 고리 안에 점
            pygame.draw.circle(s, col, c, r, max(2, int(ts // 7)))
            pygame.draw.circle(s, col, c, r * 0.3)
            return
        self.draw_arrow(c, (0.7071, -0.7071), r * 2.5, shadow=False)

    def draw_effects(self, g):
        """위쪽 정보줄: 열쇠 개수, 가진 무기(화살 N / 폭탄 B)와 방패. 무기는 오른쪽(시간 왼쪽)에 모아 오른쪽 맞춤으로 늘어놓는다."""
        if g.key_total:
            done = g.exit_open()
            self.text(self.font, f"열쇠 {g.keys_got}/{g.key_total}" + ("  출구 열림!" if done else ""),
                      EXIT_C if done else ITEM_C["key"], (260 if not done else 290, HUD_H // 2))
        labels = []
        if g.ammo > 0:
            labels.append((f"화살 {g.ammo} [N]", ITEM_C["arrow"]))
        if g.bombs > 0:
            labels.append((f"폭탄 {g.bombs} [B]", ITEM_C["bomb"]))
        if g.shield:
            labels.append(("방패", ITEM_C["shield"]))
        x = WIN_W - 130
        for msg, col in reversed(labels):
            w = self.font.size(msg)[0]
            self.text(self.font, msg, col, (x - w / 2, HUD_H // 2))
            x -= w + 22

    def overlay(self):
        dim = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
        dim.fill((8, 10, 16, 190))
        self.screen.blit(dim, (0, 0))


class InputBuffer:
    """방향 입력 보관. 모퉁이 직전에 미리 누른 방향을 잠깐 기억했다가 갈 수 있게 되면 꺾는다."""

    TTL = 0.3  # 미리 누른 방향을 기억하는 시간(초)

    def __init__(self):
        self.order = []      # 방향키를 누른 순서
        self.queued = None   # 아직 못 쓴, 가장 최근에 누른 방향
        self.age = 0.0

    def keydown(self, key):
        self.order = [k for k in self.order if k != key] + [key]
        self.queued = KEY_DIRS[key]
        self.age = 0.0

    def tick(self, dt):
        self.age += dt
        if self.age > self.TTL:
            self.queued = None

    def candidates(self, pressed):
        """이동을 시도할 방향들 (우선순위 순): 미리 누른 방향 → 누르고 있는 키(최근 순)."""
        dirs = []
        if self.queued:
            dirs.append(self.queued)
        for k in reversed(self.order):
            if pressed[k] and KEY_DIRS[k] not in dirs:
                dirs.append(KEY_DIRS[k])
        return dirs

    def moved(self, d):
        """실제로 d 방향으로 움직였으면 미리 누른 입력은 사용된 것."""
        if d is not None and d == self.queued:
            self.queued = None


def record_line(rec):
    """기록 한 줄: '최고 7단계  |  최단 클리어 155.8초  |  도전 12번'."""
    if rec["attempts"] == 0 and rec["best_stage"] == 0:
        return "아직 기록이 없습니다. 첫 도전을 시작해 보세요!"
    best = f"{rec['best_time']:.1f}초" if rec["best_time"] else "아직 없음"
    return f"최고 {rec['best_stage']}단계  |  최단 클리어 {best}  |  도전 {rec['attempts']}번"


def music_for(g):
    """지금 상태에 맞는 배경 음악 이름: 메뉴·설명서·전체 클리어는 메뉴곡, 게임 중은 주간/야간곡, 게임 오버는 조용히."""
    if g.state in ("menu", "modes", "manual", "win"):   # (일시정지 중에는 상태가 play 그대로라 게임곡이 이어진다)
        return "menu"
    if g.state == "over":
        return None
    return "night" if is_night(g.stage) else "day"


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("AI 추격 미로 탈출")
    clock = pygame.time.Clock()
    view = View(screen)
    game = Game(records_path=records.records_path())
    audio = sound.Audio()
    settings_file = records.settings_path(records.records_path())
    audio.set_levels(*records.load_settings(settings_file))
    buf = InputBuffer()

    def set_level(row, value):
        """일시정지 화면에서 효과음(1)·배경 음악(2) 크기를 바꾸고 저장한다. 효과음은 바꾼 크기로 한 번 들려 준다."""
        value = max(0, min(10, value))
        if row == 1:
            audio.set_levels(sfx=value)
            audio.play("pickup")
        else:
            audio.set_levels(music=value)
        records.save_settings(settings_file, audio.sfx_level, audio.music_level)

    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.1)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.WINDOWFOCUSLOST and game.state == "play" and not game.paused:
                game.toggle_pause()   # 창을 벗어나면 자동으로 일시정지
            elif e.type == pygame.MOUSEMOTION and game.paused:
                row, val = pause_hit(e.pos)
                if row is not None:
                    game.pause_index = row
                    if e.buttons[0] and val is not None:   # 막대 위에서 누른 채 끌면 크기가 따라온다
                        set_level(row, val)
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and game.paused:
                row, val = pause_hit(e.pos)
                if row is not None:
                    game.pause_index = row
                    if val is not None:
                        set_level(row, val)
                    elif row == 0:
                        game.toggle_pause()
                    elif row == 3:
                        audio.play("select")
                        game.to_menu()
            elif e.type == pygame.MOUSEMOTION and game.state == "modes":
                hit = mode_hit(e.pos)
                if hit is not None:
                    if game.mode_index != hit:
                        audio.play("tick")
                    game.mode_index = hit
            elif e.type == pygame.MOUSEMOTION and game.state == "menu":
                hit = menu_hit(e.pos)
                if hit is not None:
                    if game.menu_index != hit:
                        audio.play("tick")
                    game.menu_index = hit
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if game.state == "menu":
                    hit = menu_hit(e.pos)
                    if hit is not None:
                        game.menu_index = hit
                        audio.play("select")
                        game.menu_activate()
                elif game.state == "modes":
                    hit = mode_hit(e.pos)
                    if hit is not None:
                        game.mode_index = hit
                        audio.play("select")
                        game.mode_activate()
                elif game.state == "manual":
                    btn = manual_hit(e.pos, game.manual_page)
                    if btn == "prev":
                        game.manual_move(-1)
                    elif btn == "next":
                        game.manual_move(1)
                    elif btn == "back":
                        game.to_menu()
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_m:  # 어느 화면에서든 M: 소리 켜기/끄기
                    view.show_toast("소리 끔" if audio.toggle_mute() else "소리 켬")
                elif game.paused:
                    n = len(PAUSE_LABELS)
                    if e.key in (pygame.K_UP, pygame.K_w):
                        game.pause_index = (game.pause_index - 1) % n
                        audio.play("tick")
                    elif e.key in (pygame.K_DOWN, pygame.K_s):
                        game.pause_index = (game.pause_index + 1) % n
                        audio.play("tick")
                    elif e.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d) and game.pause_index in (1, 2):
                        step = 1 if e.key in (pygame.K_RIGHT, pygame.K_d) else -1
                        set_level(game.pause_index, (audio.sfx_level if game.pause_index == 1 else audio.music_level) + step)
                    elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                        if game.pause_index == 0:
                            game.toggle_pause()
                        elif game.pause_index == 3:
                            audio.play("select")
                            game.to_menu()
                    elif e.key in (pygame.K_p, pygame.K_ESCAPE):
                        game.toggle_pause()
                elif e.key == pygame.K_p and game.state == "play":
                    game.toggle_pause()
                elif game.state == "menu":
                    if e.key in (pygame.K_UP, pygame.K_w):
                        game.menu_move(-1)
                        audio.play("tick")
                    elif e.key in (pygame.K_DOWN, pygame.K_s):
                        game.menu_move(1)
                        audio.play("tick")
                    elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                        audio.play("select")
                        game.menu_activate()
                    elif e.key == pygame.K_ESCAPE:
                        running = False
                elif game.state == "modes":
                    if e.key in (pygame.K_UP, pygame.K_w):
                        game.mode_move(-1)
                        audio.play("tick")
                    elif e.key in (pygame.K_DOWN, pygame.K_s):
                        game.mode_move(1)
                        audio.play("tick")
                    elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                        audio.play("select")
                        game.mode_activate()
                    elif e.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                        game.to_menu()
                elif game.state == "manual":
                    if e.key in (pygame.K_RIGHT, pygame.K_d):
                        game.manual_move(1)
                    elif e.key in (pygame.K_LEFT, pygame.K_a):
                        game.manual_move(-1)
                    elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                        if game.manual_page < len(MANUAL_PAGES) - 1:
                            game.manual_move(1)
                        else:
                            game.to_menu()
                    elif e.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                        game.to_menu()
                elif e.key == pygame.K_ESCAPE:
                    game.to_menu()
                elif e.key in KEY_DIRS:
                    buf.keydown(e.key)
                    game.face(KEY_DIRS[e.key])
                elif e.key == pygame.K_n and game.state == "play":
                    game.fire()
                elif e.key == pygame.K_b and game.state == "play":
                    game.fire_bomb()
                elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                    if game.state == "clear" and e.key != pygame.K_r:
                        game.next_stage()
                    elif game.state in ("over", "win"):
                        game.restart()
        if game.quit_requested:
            running = False
        buf.tick(dt)
        game.update(dt, buf.candidates(pygame.key.get_pressed()))
        buf.moved(game.last_move_dir)
        for ev in game.events:   # 게임 쪽에서 일어난 일을 소리로
            audio.play(ev)
        game.events.clear()
        audio.set_track(music_for(game))
        audio.update()
        view.levels = (audio.sfx_level, audio.music_level)
        view.draw(game)
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()

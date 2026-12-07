"""소리: 외부 음원 파일 없이, 코드로 파형을 만들어 쓰는 효과음과 배경 음악.

- 효과음은 시작할 때 한 번 만들어 둔다(아주 짧아서 금방 끝난다).
- 배경 음악(메뉴 / 주간 / 야간)은 뒤쪽 스레드에서 만들고, 다 만들어지면 재생한다(게임이 멈칫하지 않게).
- 소리 장치가 없거나 초기화에 실패하면 조용히 꺼진 채로 게임은 계속된다.
"""
import threading

import numpy as np
import pygame

RATE = 22050
_NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def hz(name):
    """'A4' -> 440.0, 'Bb3', 'F#4' 같은 음 이름을 주파수로."""
    n = _NAMES[name[0]]
    rest = name[1:]
    while rest and rest[0] in "#b":
        n += 1 if rest[0] == "#" else -1
        rest = rest[1:]
    midi = 12 * (int(rest) + 1) + n
    return 440.0 * 2 ** ((midi - 69) / 12)


def _time(dur):
    return np.arange(max(1, int(RATE * dur))) / RATE


def _noise(dur, seed=1):
    return np.random.default_rng(seed).uniform(-1, 1, max(1, int(RATE * dur)))


def _lowpass(x, k):
    k = max(1, int(k))
    return np.convolve(x, np.ones(k) / k, mode="same") if k > 1 else x


def _wave(freq, dur, kind="sine"):
    """freq는 숫자(고정 음높이) 또는 (시작, 끝) 튜플(음높이가 미끄러짐)."""
    t = _time(dur)
    if isinstance(freq, tuple):
        f = np.linspace(freq[0], freq[1], len(t))
    else:
        f = np.full(len(t), float(freq))
    ph = 2 * np.pi * np.cumsum(f) / RATE
    if kind == "square":
        return 0.5 * np.sign(np.sin(ph))
    if kind == "tri":
        return (2 / np.pi) * np.arcsin(np.sin(ph))
    if kind == "pluck":  # 통통 튀는 소리: 기본음 + 2배음
        return np.sin(ph) + 0.35 * np.sin(2 * ph)
    return np.sin(ph)


def _env(x, decay=8.0, attack=0.004):
    t = np.arange(len(x)) / RATE
    e = np.exp(-decay * t) * np.minimum(1.0, t / max(attack, 1e-4))
    fade = np.minimum(1.0, (len(x) - np.arange(len(x))) / (RATE * 0.01))  # 끝 10ms는 부드럽게(딱 소리 방지)
    return x * e * fade


def _mix(parts, total=None):
    """(소리, 시작 시각 초) 목록을 한 줄로 합친다."""
    end = max(int(RATE * st) + len(x) for x, st in parts)
    out = np.zeros(max(end, int(RATE * (total or 0))))
    for x, st in parts:
        i = int(RATE * st)
        out[i:i + len(x)] += x
    return out


def _sound(x, volume=0.6):
    peak = max(1e-6, float(np.max(np.abs(x))))
    pcm = (x / peak * 0.9 * 32767).astype(np.int16)
    snd = pygame.mixer.Sound(buffer=pcm.tobytes())
    snd.set_volume(volume)
    return snd


# ---------------------------------------------------------------- 효과음

def make_sfx():
    s = {}
    # 화살 발사: 짧은 바람 소리 + 내려가는 '핑'
    whoosh = _env(_noise(0.16) - _lowpass(_noise(0.16), 6), 14)
    s["fire"] = _sound(_mix([(whoosh * 0.7, 0), (_env(_wave((1100, 380), 0.14, "tri"), 18), 0)]), 0.55)
    # 폭탄 던지기: 낮고 묵직한 바람
    s["bomb"] = _sound(_mix([(_env(_lowpass(_noise(0.28, 2), 10), 7), 0), (_env(_wave((260, 140), 0.25), 9), 0)]), 0.6)
    # 폭발: 낮은 울림 + 타닥이는 잡음
    boom = _env(_lowpass(_noise(0.9, 3), 18), 4.5) * 1.0
    rumble = _env(_wave((95, 38), 0.9), 3.5) * 1.3
    crack = _env(_noise(0.12, 4), 28) * 0.8
    s["explode"] = _sound(_mix([(boom, 0), (rumble, 0), (crack, 0)]), 0.8)
    # 추격자 처치: 퐁!
    s["kill"] = _sound(_mix([(_env(_wave((520, 140), 0.18), 14), 0), (_env(_noise(0.05, 5), 40) * 0.5, 0)]), 0.55)
    # 아이템 먹기: 높아지는 두 음
    s["pickup"] = _sound(_mix([(_env(_wave(hz("E5"), 0.12, "pluck"), 12), 0), (_env(_wave(hz("B5"), 0.2, "pluck"), 9), 0.07)]), 0.5)
    # 열쇠: 맑은 세 음
    s["key"] = _sound(_mix([(_env(_wave(hz(n), 0.4, "pluck"), 6), 0.07 * i) for i, n in enumerate(["G5", "B5", "D6"])]), 0.5)
    # 방패 먹기: 올라가는 소리
    s["shield"] = _sound(_env(_wave((380, 900), 0.28, "tri"), 5), 0.5)
    # 방패 깨짐: 유리 깨지는 소리
    glass = _env(_noise(0.3, 6) - _lowpass(_noise(0.3, 6), 5), 12) * 0.8
    s["shield_break"] = _sound(_mix([(glass, 0), (_env(_wave((1400, 500), 0.25, "tri"), 10), 0)]), 0.6)
    # 잡힘: 내려가는 슬픈 소리
    s["caught"] = _sound(_mix([(_env(_wave((hz("A4"), hz("A3")), 0.5, "tri"), 3), 0), (_env(_wave((hz("E4"), hz("E3")), 0.7, "tri"), 2.5), 0.25)]), 0.6)
    # 단계 클리어: 경쾌한 오르막
    s["clear"] = _sound(_mix([(_env(_wave(hz(n), 0.35, "pluck"), 5), 0.09 * i) for i, n in enumerate(["C5", "E5", "G5", "C6"])]), 0.55)
    # 전체 클리어: 조금 더 긴 팡파르
    notes = ["C5", "E5", "G5", "C6", "G5", "C6", "E6"]
    s["win"] = _sound(_mix([(_env(_wave(hz(n), 0.5, "pluck"), 4), 0.12 * i) for i, n in enumerate(notes)]), 0.6)
    # 메뉴 움직임·선택
    s["tick"] = _sound(_env(_wave(900, 0.05, "tri"), 30), 0.4)
    s["select"] = _sound(_mix([(_env(_wave(hz("A5"), 0.1, "pluck"), 14), 0), (_env(_wave(hz("E6"), 0.15, "pluck"), 10), 0.06)]), 0.5)
    # 열쇠가 모자라 출구가 안 열림: 낮은 '부-웅'
    s["locked"] = _sound(_env(_wave((190, 140), 0.22, "square"), 9), 0.35)
    return s


# ---------------------------------------------------------------- 배경 음악

class _Track:
    """한 곡: bars마디를 beat_sec 박자로 깔아 둘 버퍼. 끝을 넘어간 소리는 처음으로 돌려 이어 붙여 반복이 자연스럽다."""

    def __init__(self, bpm, bars):
        self.beat = 60.0 / bpm
        self.n = int(RATE * self.beat * 4 * bars)
        self.buf = np.zeros(self.n)

    def add(self, x, beat_pos):
        i = int(RATE * self.beat * beat_pos)
        for k in range(0, len(x), self.n):  # 끝을 넘으면 처음부터 이어 붙인다
            seg = x[k:k + self.n]
            j = (i + k) % self.n
            first = min(len(seg), self.n - j)
            self.buf[j:j + first] += seg[:first]
            if first < len(seg):
                self.buf[:len(seg) - first] += seg[first:]

    def note(self, name, beat_pos, beats, amp=0.2, kind="pluck", decay=5.0):
        x = _env(_wave(hz(name) if isinstance(name, str) else name, self.beat * beats, kind), decay) * amp
        self.add(x, beat_pos)

    def kick(self, beat_pos, amp=0.5):
        self.add(_env(_wave((140, 48), 0.16), 16) * amp, beat_pos)

    def hat(self, beat_pos, amp=0.08):
        self.add(_env(_noise(0.04, 7) - _lowpass(_noise(0.04, 7), 4), 55) * amp, beat_pos)

    def sound(self, volume):
        return _sound(self.buf, volume)


def _chord(root, kind):
    """루트 음(예: 'A')과 종류로 3화음 이름 목록(옥타브 4 기준)을 만든다. 옥타브는 호출하는 쪽에서 붙인다."""
    return root, kind


# 코드표: (베이스 음, [코드 음들]) — 음 이름은 옥타브 포함
_MENU_BARS = [("A2", ["A3", "C4", "E4"]), ("F2", ["A3", "C4", "F4"]), ("C3", ["G3", "C4", "E4"]), ("G2", ["G3", "B3", "D4"]),
              ("A2", ["A3", "C4", "E4"]), ("F2", ["A3", "C4", "F4"]), ("D3", ["A3", "D4", "F4"]), ("E2", ["G#3", "B3", "E4"])]
_MENU_LEAD = [[("E5", 0, 2), ("C5", 2, 1), ("D5", 3, 1)], [("C5", 0, 2), ("A4", 2, 2)], [("E5", 0, 1), ("G5", 1, 1), ("E5", 2, 2)],
              [("D5", 0, 2), ("B4", 2, 2)], [("E5", 0, 2), ("A5", 2, 2)], [("G5", 0, 1), ("F5", 1, 1), ("E5", 2, 2)],
              [("D5", 0, 2), ("F5", 2, 2)], [("E5", 0, 3), ("B4", 3, 1)]]


def make_menu_music():
    tr = _Track(72, 8)
    for bar, (bass, chord) in enumerate(_MENU_BARS):
        b0 = bar * 4
        for nm in chord:  # 넓게 깔리는 화음
            tr.note(nm, b0, 4, 0.05, "sine", 0.9)
        tr.note(bass, b0, 2, 0.28, "tri", 2.5)
        tr.note(bass, b0 + 2, 2, 0.22, "tri", 2.5)
        for k in range(8):  # 8분음표 아르페지오
            nm = chord[[0, 1, 2, 1, 0, 1, 2, 1][k]]
            tr.note(nm[:-1] + str(int(nm[-1]) + 1), b0 + k * 0.5, 0.5, 0.07, "pluck", 9)
        for nm, st, ln in _MENU_LEAD[bar]:
            tr.note(nm, b0 + st, ln, 0.13, "tri", 2.2)
    return tr.sound(0.4)


def make_day_music():
    """주간: 쫓기는 느낌이되 너무 급하지 않게(킥 + 하이햇 + 달리는 베이스)."""
    tr = _Track(112, 8)
    bars = [("D3", ["D4", "F4", "A4"]), ("Bb2", ["D4", "F4", "Bb4"]), ("F3", ["C4", "F4", "A4"]), ("C3", ["C4", "E4", "G4"])] * 2
    bars[7] = ("A2", ["C#4", "E4", "A4"])
    for bar, (bass, chord) in enumerate(bars):
        b0 = bar * 4
        for k in range(4):
            tr.kick(b0 + k, 0.45)
            tr.hat(b0 + k + 0.5, 0.09)
        for k in range(8):  # 8분음표 베이스: 낮은음-높은음 번갈아
            nm = bass if k % 2 == 0 else bass[:-1] + str(int(bass[-1]) + 1)
            tr.note(nm, b0 + k * 0.5, 0.4, 0.16, "square", 9)
        for k in range(16):  # 16분음표 아르페지오
            nm = chord[[0, 1, 2, 1][k % 4]]
            tr.note(nm[:-1] + str(int(nm[-1]) + 1), b0 + k * 0.25, 0.25, 0.05, "pluck", 14)
    return tr.sound(0.33)


def make_night_music():
    """야간: 느리고 긴장되는 분위기(낮은 울림, 심장 박동 같은 킥, 띄엄띄엄 울리는 높은 음)."""
    tr = _Track(80, 8)
    bars = [("E2", ["E3", "G3", "B3"]), ("E2", ["E3", "G3", "B3"]), ("C2", ["C3", "E3", "G3"]), ("B1", ["B2", "D#3", "F3"])] * 2
    plinks = ["B5", "E6", "G5", "F#5", "B5", "D6", "E5", "F5"]
    for bar, (bass, chord) in enumerate(bars):
        b0 = bar * 4
        tr.note(bass, b0, 4, 0.35, "sine", 0.5)
        for nm in chord:
            tr.note(nm, b0, 4, 0.06, "tri", 0.7)
        tr.kick(b0, 0.5)         # 두근
        tr.kick(b0 + 0.75, 0.32)  # 두근
        tr.kick(b0 + 2, 0.4)
        tr.kick(b0 + 2.75, 0.26)
        tr.note(plinks[bar % len(plinks)], b0 + 1.5, 1.5, 0.08, "pluck", 4)
        tr.note(plinks[(bar * 3 + 2) % len(plinks)], b0 + 3.25, 1.0, 0.06, "pluck", 5)
    return tr.sound(0.42)


MAKERS = {"menu": make_menu_music, "day": make_day_music, "night": make_night_music}

# 게임 쪽 사건 이름 → 효과음
EVENT_SFX = {
    "fire": "fire", "bomb": "bomb", "explode": "explode", "kill": "kill",
    "pickup": "pickup", "key": "key", "shield": "shield", "shield_break": "shield_break",
    "caught": "caught", "clear": "clear", "win": "win", "locked": "locked",
}


MAX_LEVEL = 10
DEFAULT_LEVEL = 4   # 처음 크기: 너무 크다는 의견을 받아 최대(10)의 40%


class Audio:
    def __init__(self, enabled=True):
        self.ok = False
        self.muted = False
        self.sfx_level = DEFAULT_LEVEL    # 효과음 크기 0~10
        self.music_level = DEFAULT_LEVEL  # 배경 음악 크기 0~10
        self.base = {}                    # 효과음별 기본 음량(크기 10일 때)
        self.want = None      # 틀고 싶은 곡 이름(없으면 조용)
        self.playing = None   # 실제로 틀고 있는 곡
        self.tracks = {}      # 이름 -> pygame Sound (뒤 스레드가 만들면 채워진다)
        self.sfx = {}
        self.chan = None
        if not enabled:
            return
        try:
            # pygame.init()이 이미 기본값(44100Hz 스테레오)으로 믹서를 열어 놨을 수 있다. 그대로 두면 22050Hz 모노로 만든 소리가
            # 4배 빠르고 높게(스테레오로 잘못 읽혀) 재생되므로, 반드시 닫고 우리 형식으로 다시 연다.
            pygame.mixer.quit()
            pygame.mixer.init(RATE, -16, 1, 512, allowedchanges=0)
            if pygame.mixer.get_init()[:3] != (RATE, -16, 1):
                raise RuntimeError("믹서 형식이 맞지 않음")
            pygame.mixer.set_num_channels(16)
            pygame.mixer.set_reserved(1)
            self.chan = pygame.mixer.Channel(0)
            self.sfx = make_sfx()
            self.base = {k: v.get_volume() for k, v in self.sfx.items()}
            self.ok = True
        except Exception:
            self.ok = False
            return
        threading.Thread(target=self._build_tracks, daemon=True).start()

    def _build_tracks(self):
        for name, fn in MAKERS.items():
            try:
                self.tracks[name] = fn()
            except Exception:
                pass

    def play(self, name):
        """효과음 하나 재생(이벤트 이름 또는 효과음 이름)."""
        if not self.ok or self.muted:
            return
        key = EVENT_SFX.get(name, name)
        snd = self.sfx.get(key)
        if snd is not None and self.sfx_level > 0:
            snd.set_volume(self.base[key] * self.sfx_level / MAX_LEVEL)
            snd.play()

    def set_levels(self, sfx=None, music=None):
        """효과음·배경 음악 크기를 0~10으로 바꾼다(범위를 벗어나면 잘라 맞춘다)."""
        if sfx is not None:
            self.sfx_level = max(0, min(MAX_LEVEL, int(sfx)))
        if music is not None:
            self.music_level = max(0, min(MAX_LEVEL, int(music)))
        if self.ok:
            self.chan.set_volume(self.music_level / MAX_LEVEL)

    def set_track(self, name):
        self.want = name

    def update(self):
        """매 프레임 부른다: 틀고 싶은 곡이 바뀌었거나 이제 막 만들어졌으면 바꿔 튼다."""
        if not self.ok:
            return
        self.chan.set_volume(self.music_level / MAX_LEVEL)
        target = None if self.muted else self.want
        if target == self.playing:
            return
        if target is None:
            self.chan.fadeout(300)
            self.playing = None
        elif target in self.tracks:
            self.chan.fadeout(200) if self.chan.get_busy() else None
            self.chan.play(self.tracks[target], loops=-1, fade_ms=400)
            self.playing = target

    def toggle_mute(self):
        self.muted = not self.muted
        return self.muted

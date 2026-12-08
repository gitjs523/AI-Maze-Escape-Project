"""기록과 통계: 최고 단계, 최단 전체 클리어 시간, 도전 횟수를 로컬 파일(json)에 저장한다.
파일이 없거나 깨졌거나 쓸 수 없어도 게임은 멈추지 않는다 (기록만 저장되지 않음)."""
import json
import os

ENV_PATH = "AI_MAZE_RECORDS"   # 테스트 등에서 저장 위치를 바꾸는 환경변수


def _blank():
    return {"best_stage": 0, "best_time": None, "attempts": 0, "clears": 0}


def default_records():
    """표준 모드 기록은 최상위, 빠른 체험 모드 기록은 'quick' 안에 따로 둔다(옛 기록 파일은 그대로 표준 기록)."""
    rec = _blank()
    rec["quick"] = _blank()
    return rec


def _parse(data, rec):
    for key in ("best_stage", "attempts", "clears"):
        v = data.get(key)
        if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
            rec[key] = v
    t = data.get("best_time")
    if isinstance(t, (int, float)) and not isinstance(t, bool) and t > 0:
        rec["best_time"] = float(t)


def records_path():
    """기록 파일 위치: %APPDATA%\\AI추격미로\\records.json (없으면 홈 폴더 아래)."""
    env = os.environ.get(ENV_PATH)
    if env:
        return env
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "AI추격미로", "records.json")


def load(path):
    """기록을 읽는다. 파일이 없거나 내용이 이상하면 기본값(0)으로 시작한다."""
    rec = default_records()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            _parse(data, rec)
            if isinstance(data.get("quick"), dict):
                _parse(data["quick"], rec["quick"])
    except (OSError, ValueError):
        pass
    return rec


def save(path, rec):
    """기록을 저장한다. 실패해도 예외를 내지 않고 False를 돌려준다."""
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False)
        os.replace(tmp, path)  # 쓰다가 꺼져도 기존 파일이 깨지지 않게 임시 파일로 쓴 뒤 바꿔 치움
        return True
    except OSError:
        return False


def settings_path(rec_path):
    """소리 크기 같은 설정 파일: 기록 파일과 같은 폴더의 settings.json."""
    return os.path.join(os.path.dirname(rec_path) or ".", "settings.json")


def load_settings(path, default=(4, 4)):
    """(효과음 크기, 배경 음악 크기)를 읽는다. 없거나 이상하면 default."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        vals = []
        for key, d in (("sfx", default[0]), ("music", default[1])):
            v = data.get(key) if isinstance(data, dict) else None
            vals.append(v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 10 else d)
        return tuple(vals)
    except (OSError, ValueError, AttributeError):
        return tuple(default)


def save_settings(path, sfx, music):
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"sfx": int(sfx), "music": int(music)}, f)
        return True
    except OSError:
        return False

import tkinter as tk
import random
import math
import os
import sys
import wave
import struct
import atexit
import shutil
import tempfile
import subprocess
import threading

try:
    import winsound
except ImportError:
    winsound = None

# ==========================================================
# 1. 사운드 엔진 (효과음 + 8-bit/신스 오프닝 멜로디 BGM 루프)
# ==========================================================
SR = 22050
sound_on = True
bgm_on = True
SOUND_DIR = tempfile.mkdtemp(prefix="bleach_sfx_")
atexit.register(shutil.rmtree, SOUND_DIR, True)
SOUND_FILES = {}


def _osc(shape, ph):
    if shape == "square":
        return 1.0 if ph < 0.5 else -1.0
    if shape == "saw":
        return 2.0 * ph - 1.0
    if shape == "tri":
        return 4.0 * abs(ph - 0.5) - 1.0
    return math.sin(2 * math.pi * ph)


def tone(freq, dur, vol=0.35, shape="sine", end_freq=None, attack=0.004, power=2.0):
    n = max(1, int(SR * dur))
    out = []
    phase = 0.0
    for i in range(n):
        p = i / n
        f = freq if end_freq is None else freq + (end_freq - freq) * p
        phase += f / SR
        env = min(1.0, (i / SR) / max(0.0005, attack)) * (1.0 - p) ** power
        out.append(_osc(shape, phase % 1.0) * env * vol)
    return out


def noise(dur, vol=0.35, power=2.0, smooth=0.0):
    n = max(1, int(SR * dur))
    out = []
    last = 0.0
    for i in range(n):
        last = last * smooth + random.uniform(-1, 1) * (1.0 - smooth)
        out.append(last * vol * (1.0 - i / n) ** power)
    return out


def mix(*parts):
    total = max(int(SR * start) + len(s) for start, s in parts)
    buf = [0.0] * total
    for start, samples in parts:
        off = int(SR * start)
        for i, v in enumerate(samples):
            buf[off + i] += v
    return buf


def save_wav(name, samples, normalize_peak=True):
    path = os.path.join(SOUND_DIR, name + ".wav")
    if normalize_peak:
        peak = max(1.0, max(abs(v) for v in samples))
        scale = 30000.0 / peak
    else:
        scale = 26000.0
    data = [max(-32767, min(32767, int(v * scale))) for v in samples]
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(struct.pack("<%dh" % len(data), *data))
    SOUND_FILES[name] = path


def _note_samples(freq, dur, vol=0.22, shape="square"):
    n = max(1, int(SR * dur))
    out = []
    phase = 0.0
    for i in range(n):
        p = i / n
        phase += freq / SR
        att = min(1.0, (i / SR) / 0.008)
        rel = 1.0 if p < 0.85 else max(0.0, (1.0 - p) / 0.15)
        out.append(_osc(shape, phase % 1.0) * att * rel * vol)
    return out


def build_sounds():
    save_wav("click", mix(
        (0.00, tone(1850, 0.035, 0.25, "tri", end_freq=2400, power=1.5)),
        (0.00, noise(0.025, 0.18, power=2.0, smooth=0.2)),
    ))
    save_wav("shunpo", mix(
        (0.00, noise(0.18, 0.45, power=1.6, smooth=0.35)),
        (0.00, tone(620, 0.16, 0.28, "sine", end_freq=180, power=1.8)),
        (0.05, tone(1400, 0.12, 0.18, "tri", end_freq=2600, power=2.2)),
    ))
    save_wav("coin", mix(
        (0.00, tone(1319, 0.07, 0.26, "tri", power=0.6)),
        (0.06, tone(1976, 0.38, 0.28, "sine", power=1.6)),
        (0.06, tone(3951, 0.22, 0.09, "sine", power=2.0)),
    ))
    save_wav("deny", mix(
        (0.00, tone(185, 0.16, 0.34, "saw", end_freq=155, power=0.7)),
        (0.14, tone(138, 0.26, 0.34, "saw", end_freq=110, power=1.1)),
    ))
    save_wav("shop_open", mix(*[
        part for i, f in enumerate((659, 880, 1175, 1568)) for part in (
            (i * 0.08, tone(f, 0.65, 0.24, "sine", power=2.4)),
            (i * 0.08, tone(f * 2, 0.35, 0.07, "tri", power=3.0)),
        )
    ]))
    save_wav("obtain", mix(
        (0.00, tone(110, 0.55, 0.45, "sine", end_freq=330, power=1.1)),
        (0.05, noise(0.35, 0.28, power=1.5, smooth=0.55)),
        (0.20, tone(1760, 0.45, 0.24, "tri", end_freq=2217, power=1.8)),
        *[(0.22 + i * 0.055, tone(f, 0.42, 0.20, "sine", power=2.0))
          for i, f in enumerate((880, 1175, 1480, 1760, 2349))]
    ))
    save_wav("shikai", mix(
        (0.00, tone(95, 0.65, 0.55, "sine", end_freq=220, power=1.1)),
        (0.00, noise(0.55, 0.35, power=1.2, smooth=0.65)),
        (0.10, tone(280, 0.50, 0.28, "saw", end_freq=1320, power=1.2)),
        (0.42, noise(0.24, 0.48, power=2.2, smooth=0.15)),
        (0.42, tone(2400, 0.38, 0.30, "tri", end_freq=920, power=1.8)),
        (0.48, tone(1319, 0.65, 0.24, "sine", power=2.0)),
        (0.48, tone(1976, 0.65, 0.16, "sine", power=2.0)),
    ))
    save_wav("bankai", mix(
        (0.00, tone(68, 1.35, 0.85, "sine", end_freq=28, power=1.0)),
        (0.00, noise(1.10, 0.55, power=1.3, smooth=0.82)),
        (0.12, tone(110, 0.95, 0.32, "saw", end_freq=880, power=1.0)),
        (0.75, noise(0.35, 0.65, power=2.0, smooth=0.12)),
        (0.75, tone(2800, 0.45, 0.32, "saw", end_freq=660, power=1.6)),
        *[(0.82, tone(f, 1.15, 0.22, "saw", power=1.4)) for f in (220, 261.6, 329.6, 440, 523.2)],
        *[(0.82, tone(f * 2, 1.15, 0.09, "sine", power=1.6)) for f in (220, 329.6, 440)],
    ))
    save_wav("failure", mix(
        (0.00, tone(311, 0.34, 0.34, "saw", end_freq=155, power=1.0)),
        (0.00, tone(293, 0.34, 0.28, "saw", end_freq=146, power=1.0)),
        (0.24, tone(146, 0.48, 0.38, "saw", end_freq=73, power=1.1)),
        (0.00, noise(0.18, 0.28, power=1.6, smooth=0.4)),
    ))
    save_wav("destroy", mix(
        (0.00, noise(0.70, 0.72, power=1.4, smooth=0.22)),
        (0.00, tone(95, 0.80, 0.72, "sine", end_freq=32, power=1.0)),
        (0.04, tone(1650, 0.50, 0.28, "saw", end_freq=95, power=1.2)),
        (0.12, noise(0.32, 0.55, power=2.8, smooth=0.05)),
    ))
    save_wav("protect", mix(
        (0.00, noise(0.32, 0.16, power=1.1, smooth=0.85)),
        (0.00, tone(440, 0.58, 0.24, "tri", power=1.5)),
        (0.07, tone(659, 0.58, 0.24, "tri", power=1.5)),
        (0.14, tone(880, 0.68, 0.26, "tri", power=1.5)),
        (0.14, tone(1760, 0.68, 0.12, "sine", power=2.0)),
    ))
    save_wav("training", mix(
        (0.00, tone(210, 0.11, 0.45, "square", end_freq=85, power=1.5)),
        (0.00, noise(0.07, 0.36, power=2.0, smooth=0.2)),
        (0.13, tone(240, 0.11, 0.45, "square", end_freq=90, power=1.5)),
        (0.13, noise(0.07, 0.36, power=2.0, smooth=0.2)),
        (0.28, tone(659, 0.34, 0.22, "sine", power=2.0)),
        (0.36, tone(988, 0.45, 0.24, "sine", power=2.0)),
    ))
    save_wav("sell", mix(*[
        part for i, (a, b) in enumerate(((1568, 2093), (1760, 2349), (2093, 2794))) for part in (
            (i * 0.10, tone(a, 0.06, 0.24, "tri", power=0.6)),
            (i * 0.10 + 0.05, tone(b, 0.28, 0.24, "sine", power=1.6)),
        )
    ]))
    # --- 레이드 전용 시네마틱 효과음: 저역 충격 + 선명한 에너지 레이어 ---
    save_wav("cero", mix(
        (0.00, tone(42, 1.55, 0.52, "sine", end_freq=28, power=1.0)),
        (0.08, noise(1.15, 0.34, power=1.8, smooth=0.42)),
        (0.28, tone(130, 1.05, 0.34, "saw", end_freq=720, power=1.3)),
        (0.72, tone(980, 0.50, 0.20, "tri", end_freq=180, power=1.5)),
    ))
    save_wav("clash", mix(
        (0.00, tone(48, 0.85, 0.62, "sine", end_freq=26, power=1.2)),
        (0.00, noise(0.72, 0.62, power=2.2, smooth=0.12)),
        (0.04, tone(2100, 0.28, 0.28, "saw", end_freq=240, power=1.8)),
        (0.16, tone(392, 0.48, 0.18, "sine", end_freq=98, power=1.4)),
    ))
    save_wav("victory", mix(
        (0.00, tone(65, 0.85, 0.34, "sine", end_freq=45, power=0.8)),
        *[(i * 0.10, tone(f, 0.78, 0.22, "sine", power=1.7))
          for i, f in enumerate((392, 523, 659, 784, 1047, 1319))],
        (0.56, noise(0.34, 0.16, power=1.0, smooth=0.65)),
        (0.64, tone(1568, 0.95, 0.18, "tri", power=1.4)),
    ))
    # 소환 전용 오리지널 사운드: 저음 임팩트 뒤 금속성 종소리와 짧은 화음
    summon_parts = [
        (0.00, tone(48, 1.35, 0.48, "sine", end_freq=36, power=0.8)),
        (0.00, noise(0.42, 0.28, power=1.9, smooth=0.18)),
        (0.12, tone(196, 0.75, 0.22, "saw", end_freq=392, power=1.2)),
        (0.36, tone(784, 0.55, 0.22, "sine", end_freq=1175, power=1.8)),
        (0.48, tone(1175, 0.62, 0.17, "tri", end_freq=1568, power=1.8)),
        (0.58, tone(1568, 0.82, 0.14, "sine", power=1.6)),
        (0.60, tone(523, 0.72, 0.12, "sine", power=1.2)),
        (0.60, tone(659, 0.72, 0.12, "sine", power=1.2)),
    ]
    save_wav("summon_theme", mix(*summon_parts), normalize_peak=True)

    step = 0.165
    lead_notes = [
        (659.25, 1.5), (783.99, 0.5), (880.00, 1.0), (659.25, 1.0),
        (587.33, 1.0), (659.25, 1.0), (523.25, 2.0),
        (659.25, 1.5), (783.99, 0.5), (987.77, 1.0), (880.00, 1.0),
        (783.99, 1.5), (659.25, 0.5), (783.99, 2.0),
        (880.00, 1.5), (1046.50, 0.5), (1174.66, 1.0), (1046.50, 1.0),
        (880.00, 1.0), (783.99, 1.0), (659.25, 2.0),
        (587.33, 1.5), (659.25, 0.5), (783.99, 1.0), (659.25, 1.0),
        (587.33, 2.0), (493.88, 2.0),
    ]
    bass_line = [
        130.81, 130.81, 164.81, 196.00,
        146.83, 146.83, 130.81, 130.81,
        130.81, 130.81, 174.61, 196.00,
        164.81, 164.81, 196.00, 196.00,
        174.61, 174.61, 196.00, 196.00,
        164.81, 164.81, 130.81, 130.81,
        146.83, 146.83, 164.81, 164.81,
        146.83, 146.83, 123.47, 123.47,
    ]
    bgm_parts = []
    t_cur = 0.0
    for freq, beats in lead_notes:
        bgm_parts.append((t_cur, _note_samples(freq, beats * step * 0.92, vol=0.14, shape="square")))
        t_cur += beats * step
    for idx_b, bf in enumerate(bass_line):
        bgm_parts.append((idx_b * step * 2, _note_samples(bf, step * 1.8, vol=0.18, shape="tri")))
        if idx_b % 2 == 1:
            bgm_parts.append((idx_b * step * 2 + step, noise(0.045, vol=0.09, power=2.5, smooth=0.1)))
    save_wav("bleach_op_bgm", mix(*bgm_parts), normalize_peak=True)


threading.Thread(target=build_sounds, daemon=True).start()


def _play_sound_worker(path):
    try:
        if winsound:
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        elif sys.platform == "darwin":
            subprocess.Popen(["afplay", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            for player in (["paplay"], ["aplay", "-q"], ["play", "-q"]):
                if shutil.which(player[0]):
                    subprocess.Popen(player + [path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    break
    except Exception:
        pass


def play_sound(name):
    if not sound_on:
        return
    path = SOUND_FILES.get(name)
    if not path:
        return
    threading.Thread(target=_play_sound_worker, args=(path,), daemon=True).start()


_bgm_proc = None
_bgm_stop_event = threading.Event()


def _bgm_loop():
    while not _bgm_stop_event.is_set():
        path = SOUND_FILES.get("bleach_op_bgm")
        if path and bgm_on and sound_on:
            try:
                if sys.platform == "darwin":
                    p = subprocess.Popen(["afplay", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    while p.poll() is None and not _bgm_stop_event.is_set() and bgm_on and sound_on:
                        _bgm_stop_event.wait(0.25)
                    if p.poll() is None:
                        p.terminate()
                elif not winsound:
                    player_cmd = None
                    for candidate in (["paplay"], ["aplay", "-q"], ["play", "-q"]):
                        if shutil.which(candidate[0]):
                            player_cmd = candidate + [path]
                            break
                    if player_cmd:
                        p = subprocess.Popen(player_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        while p.poll() is None and not _bgm_stop_event.is_set() and bgm_on and sound_on:
                            _bgm_stop_event.wait(0.25)
                        if p.poll() is None:
                            p.terminate()
                    else:
                        _bgm_stop_event.wait(1.0)
                else:
                    _bgm_stop_event.wait(1.0)
            except Exception:
                _bgm_stop_event.wait(1.0)
        else:
            _bgm_stop_event.wait(0.4)


threading.Thread(target=_bgm_loop, daemon=True).start()


def stop_bgm():
    global _bgm_proc
    if _bgm_proc and _bgm_proc.poll() is None:
        try:
            _bgm_proc.terminate()
        except Exception:
            pass
    _bgm_proc = None


atexit.register(stop_bgm)


# ==========================================================
# 2. 참백도 데이터 (16종 · 천타/시해/만해)
# ==========================================================
SWORDS = [
    {"name": "류인약화", "power": 100, "price": 240_000, "rarity": "초월", "color": "#ff5a26",
     "accent": "#ffd166", "kind": "fire", "shikai": "류인약화 · 만상일체 잿더미로", "bankai": "잔화태도 · 동서남북"},
    {"name": "참월", "power": 98, "price": 210_000, "rarity": "전설", "color": "#f4f6ff",
     "accent": "#ff3b5c", "kind": "zangetsu", "shikai": "참월 · 월아천충", "bankai": "천쇄참월 · 검은 월아"},
    {"name": "경화수월", "power": 95, "price": 195_000, "rarity": "전설", "color": "#5ce1ff",
     "accent": "#c8f4ff", "kind": "water", "shikai": "경화수월 · 오감지배", "bankai": "완전최면 · 몽환의 늪"},
    {"name": "천본앵", "power": 92, "price": 185_000, "rarity": "전설", "color": "#ff94c8",
     "accent": "#ffe0f0", "kind": "sakura", "shikai": "천본앵 · 흩날려라", "bankai": "천본앵경엄 · 섬경"},
    {"name": "경국대천", "power": 91, "price": 182_000, "rarity": "전설", "color": "#ffd166",
     "accent": "#ffffff", "kind": "mirror", "shikai": "경국대천 · 천지개벽", "bankai": "황금 빛의 단죄"},
    {"name": "빙륜환", "power": 86, "price": 155_000, "rarity": "영웅", "color": "#4ce8ff",
     "accent": "#ffffff", "kind": "ice", "shikai": "빙륜환 · 상천에 내려앉아라", "bankai": "대홍련빙륜환"},
    {"name": "신창", "power": 82, "price": 140_000, "rarity": "영웅", "color": "#a8e84c",
     "accent": "#e8ffad", "kind": "spear", "shikai": "신창 · 꿰뚫어 죽여라", "bankai": "신살창 · 무답"},
    {"name": "화천광골", "power": 80, "price": 135_000, "rarity": "영웅", "color": "#b983ff",
     "accent": "#ff5e8e", "kind": "dual", "shikai": "화천광골 · 꽃바람 흐트러져", "bankai": "화천광골 고송심중"},
    {"name": "백로", "power": 78, "price": 128_000, "rarity": "영웅", "color": "#9be8ff",
     "accent": "#ffffff", "kind": "thunder_snow", "shikai": "백로 · 칠뢰광", "bankai": "백로 절정의 섬광"},
    {"name": "홍희", "power": 76, "price": 122_000, "rarity": "영웅", "color": "#ff6b6b",
     "accent": "#ffe066", "kind": "crimson_blade", "shikai": "홍희 · 꿰뚫어라", "bankai": "진홍의 관통"},
    {"name": "수백설", "power": 70, "price": 105_000, "rarity": "희귀", "color": "#e6f7ff",
     "accent": "#7cdbff", "kind": "snow", "shikai": "수백설 · 춤추어라", "bankai": "백하벌"},
    {"name": "뇌공", "power": 68, "price": 100_000, "rarity": "희귀", "color": "#73c2fb",
     "accent": "#fff3b0", "kind": "lightning", "shikai": "뇌공 · 울려 퍼져라", "bankai": "천뢰 진동"},
    {"name": "흑승", "power": 66, "price": 96_000, "rarity": "희귀", "color": "#a29bfe",
     "accent": "#fd79a8", "kind": "shadow_wrap", "shikai": "흑승 · 감싸 안아라", "bankai": "심연의 구속"},
    {"name": "미생문", "power": 64, "price": 92_000, "rarity": "희귀", "color": "#74b9ff",
     "accent": "#dfe6e9", "kind": "scabbard", "shikai": "미생문 · 갈라라", "bankai": "청람의 절단"},
    {"name": "천견", "power": 62, "price": 88_000, "rarity": "희귀", "color": "#ffeaa7",
     "accent": "#fab1a0", "kind": "shrine_bell", "shikai": "천견 · 울려라", "bankai": "천계의 울림"},
    {"name": "비매", "power": 60, "price": 85_000, "rarity": "희귀", "color": "#55efc4",
     "accent": "#ffffff", "kind": "snake_whip", "shikai": "비매 · 찢어발겨라", "bankai": "비연의 맹독"},
]

SELL_MULTIPLIERS = (0.45, 0.85, 1.45)

RARITY_ORDER = ["초월", "전설", "영웅", "희귀"]
RARITY_COLORS = {"초월": "#ff7a45", "전설": "#ffd166", "영웅": "#c08bff", "희귀": "#65caff"}

# 레이드 보스 설정 (승리 조건: 보관함 총 전투력이 power 이상)
RAID_BOSS = {
    "name": "우르키오라 시퍼",
    "title": "제4 에스파다",
    "power": 1200,                 # 내부 판정값 · 화면에는 비공개
    "first_reward": 150_000,
    "repeat_reward": 45_000,
    "first_points": 60,
    "repeat_points": 20,
    "ticket_chance": 0.07,         # 레이드 승리 시 7% 확률로 티켓 1장
}

SUMMON_COST = 30_000

# ==========================================================
# 3. 컬러 팔레트
# ==========================================================
BG = "#08090f"
PANEL = "#10121c"
CARD = "#161927"
BORDER = "#2a2f47"
CRIMSON = "#e63950"
GOLD = "#f5c85c"
CYAN = "#58d5ff"
WHITE = "#f4f6fc"
MUTED = "#8d93ad"

# ==========================================================
# 4. 게임 상태
# ==========================================================
MAX_STORAGE = 6
stored_swords = []
active_idx = None

points = 50
coins = 30_000  # 첫 참백도 소환을 위한 시작 자금
collection = set()
animation_running = False
anim_job_id = None
summon_count = 0
raid_cleared = False

inventory = {"protect": 0, "boost": {10: 0, 20: 0, 30: 0}, "awaken": 0}
selected_boost = 0

SHOP_ITEMS = [
    {"id": "pt10", "cat": "강화 포인트", "name": "영압 결정  小", "jp": "靈壓結晶",
     "desc": "강화 포인트 +10  (강화 2회분)\n수련 없이 바로 강화하고 싶을 때!",
     "price": 10_000, "icon": "crystal", "size": 1, "color": "#5ec8ff", "give": ("points", 10)},
    {"id": "pt50", "cat": "강화 포인트", "name": "영압 결정  中", "jp": "靈壓結晶",
     "desc": "강화 포인트 +50  (강화 10회분)",
     "price": 45_000, "icon": "crystal", "size": 2, "color": "#5ec8ff", "give": ("points", 50), "badge": "10% 할인"},
    {"id": "pt150", "cat": "강화 포인트", "name": "영압 결정  大", "jp": "靈壓結晶",
     "desc": "강화 포인트 +150  (강화 30회분)",
     "price": 120_000, "icon": "crystal", "size": 3, "color": "#5ec8ff", "give": ("points", 150), "badge": "20% 할인"},

    {"id": "protect", "cat": "수호 부적", "name": "파괴 방지권", "jp": "護符",
     "desc": "파괴 판정이 나오면 자동 발동!\n참백도가 소멸하지 않고 '실패'로 처리됩니다. (1회용)",
     "price": 65_000, "icon": "talisman", "size": 1, "color": "#ff6b81", "give": ("protect", 1)},

    {"id": "boost10", "cat": "성공확률업권", "name": "성공확률업권  +10%p", "jp": "幸運符",
     "desc": "강화 성공 확률 +10%p  (실패 확률부터 차감)\n우측 '강화 제단'에서 선택해 사용 (1회용)",
     "price": 20_000, "icon": "ticket", "size": 1, "color": "#55d69e", "give": ("boost", 10)},
    {"id": "boost20", "cat": "성공확률업권", "name": "성공확률업권  +20%p", "jp": "幸運符",
     "desc": "강화 성공 확률 +20%p  (실패 확률부터 차감)\n우측 '강화 제단'에서 선택해 사용 (1회용)",
     "price": 45_000, "icon": "ticket", "size": 2, "color": "#65caff", "give": ("boost", 20)},
    {"id": "boost30", "cat": "성공확률업권", "name": "성공확률업권  +30%p", "jp": "幸運符",
     "desc": "강화 성공 확률 +30%p  (실패 확률부터 차감)\n우측 '강화 제단'에서 선택해 사용 (1회용)",
     "price": 85_000, "icon": "ticket", "size": 3, "color": "#c08bff", "give": ("boost", 30)},

    {"id": "awaken", "cat": "특별 상품", "name": "영압 각성권", "jp": "覺醒",
     "desc": "다음 참백도 소환 시 '전설' 이상 등급이 확정됩니다. (1회용)",
     "price": 160_000, "icon": "awaken", "size": 1, "color": "#ff9a3c", "give": ("awaken", 1)},
]

SHOP_CATEGORIES = [
    ("강화 포인트", "靈壓結晶"),
    ("수호 부적", "護符"),
    ("성공확률업권", "幸運符"),
    ("특별 상품", "特選"),
]


def get_active():
    if active_idx is None or not (0 <= active_idx < len(stored_swords)):
        return None
    return stored_swords[active_idx]


def calc_item_power(entry):
    return entry["sword"]["power"] * (entry["level"] + 1)


def calc_total_power():
    return sum(calc_item_power(item) for item in stored_swords)


def calc_sell_price(entry):
    return int(entry["sword"]["price"] * SELL_MULTIPLIERS[entry["level"]])


def get_rates(lv, boost=0, rarity="희귀"):
    # 시해는 안정적(기본 75%), 만해는 낮은 확률(기본 35%) + 등급이 높을수록 크게 감소
    if lv == 0:
        base = 75
        rarity_factor = {"희귀": 1.00, "영웅": 0.90, "전설": 0.78, "초월": 0.65}.get(rarity, 1.00)
    else:
        base = 35
        rarity_factor = {"희귀": 1.00, "영웅": 0.75, "전설": 0.52, "초월": 0.32}.get(rarity, 1.00)
    success = max(1, round(base * rarity_factor))
    rem = 100 - success
    if lv == 0:
        destroy = min(8, rem // 4)
        failure = rem - destroy
    else:
        destroy = min(23, round(rem * 0.31))
        failure = rem - destroy
    # 성공 확률 상향분은 파괴보다 실패 확률에서 먼저 차감
    new_success = min(100, success + boost)
    gain = new_success - success
    take = min(failure, gain)
    failure -= take
    destroy -= gain - take
    return new_success, failure, destroy


def grant_item(item):
    global points
    kind, value = item["give"]
    if kind == "points":
        points += value
    elif kind == "protect":
        inventory["protect"] += value
    elif kind == "boost":
        inventory["boost"][value] += 1
    elif kind == "awaken":
        inventory["awaken"] += value


def inventory_text():
    return (f"방지권 {inventory['protect']}   ·   "
            f"확률업 {sum(inventory['boost'].values())}   ·   "
            f"각성권 {inventory['awaken']}")


# ==========================================================
# 5. 메인 윈도우 & 헬퍼
# ==========================================================
root = tk.Tk()
root.title("블리치 · BLEACH : ZANPAKUTO SOUL FORGE")
root.geometry("1260x990")
root.minsize(1240, 960)
root.configure(bg=BG)


def label(parent, text, size=11, color=WHITE, bg=None, bold=True, **kwargs):
    return tk.Label(parent, text=text, font=("맑은 고딕", size, "bold" if bold else "normal"),
                    fg=color, bg=bg or parent.cget("bg"), **kwargs)


def make_card(parent, padx=14, pady=6, border=BORDER):
    f = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=border)
    f.pack(fill="x", padx=padx, pady=pady)
    return f


def make_btn(parent, text, cmd, bg_col, accent_col=None, width=16, height=2):
    hover_col = accent_col or "#3c4363"
    b = tk.Button(
        parent, text=text, command=cmd,
        font=("맑은 고딕", 10, "bold"), bg=bg_col, fg=WHITE,
        activebackground=hover_col, activeforeground=WHITE,
        relief="flat", bd=0, width=width, height=height,
        cursor="hand2", padx=6
    )
    b.bind("<Enter>", lambda _e: b.configure(bg=hover_col))
    b.bind("<Leave>", lambda _e: b.configure(bg=bg_col))
    return b


class FancyButton(tk.Frame):
    """제목 + 보조설명 2줄 버튼. 호버/눌림 색 변화, 상단 포인트 라인, 비활성 상태 지원."""

    def __init__(self, parent, title, sub, color, hover, command=None, width=116, height=60):
        super().__init__(parent, bg=color, width=width, height=height,
                         highlightthickness=1, highlightbackground=hover, cursor="hand2")
        self.pack_propagate(False)
        self._cmd = command
        self._color = color
        self._hover = hover
        self._press = self._shade(color, 0.68)
        self._enabled = True
        self.stripe = tk.Frame(self, bg=hover, height=3)
        self.stripe.pack(fill="x", side="top")
        self.t = tk.Label(self, text=title, font=("맑은 고딕", 11, "bold"), fg=WHITE, bg=color)
        self.t.pack(fill="x", pady=(6, 0))
        self.s = tk.Label(self, text=sub, font=("맑은 고딕", 8), fg="#d3d8ef", bg=color)
        self.s.pack(fill="x", pady=(0, 4))
        for w in (self, self.t, self.s, self.stripe):
            w.bind("<Enter>", self._enter, add="+")
            w.bind("<ButtonPress-1>", self._down, add="+")
            w.bind("<ButtonRelease-1>", self._up, add="+")
        self.bind("<Leave>", self._leave, add="+")

    @staticmethod
    def _shade(hexcol, f):
        r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
        return "#%02x%02x%02x" % (int(r * f), int(g * f), int(b * f))

    def configure(self, cnf=None, **kw):
        if "command" in kw:
            self._cmd = kw.pop("command")
        if cnf or kw:
            return super().configure(cnf, **kw)
        return None

    def set_texts(self, title=None, sub=None):
        if title is not None:
            self.t.config(text=title)
        if sub is not None:
            self.s.config(text=sub)

    def set_enabled(self, flag):
        self._enabled = bool(flag)
        col = self._color if flag else "#2a2e42"
        self._paint(col)
        self.config(cursor="hand2" if flag else "arrow")
        self.t.config(fg=WHITE if flag else "#6b7190")
        self.s.config(fg="#d3d8ef" if flag else "#555b75")

    def _paint(self, col):
        for w in (self, self.t, self.s):
            try:
                w.config(bg=col)
            except tk.TclError:
                pass

    def _inside(self):
        try:
            w = self.winfo_containing(*self.winfo_pointerxy())
        except Exception:
            return False
        while w is not None:
            if w is self:
                return True
            w = getattr(w, "master", None)
        return False

    def _enter(self, _e=None):
        if self._enabled:
            self._paint(self._hover)

    def _leave(self, _e=None):
        if self._enabled and not self._inside():
            self._paint(self._color)

    def _down(self, _e=None):
        if self._enabled:
            self._paint(self._press)

    def _up(self, _e=None):
        if not self._enabled:
            return
        inside = self._inside()
        self._paint(self._hover if inside else self._color)
        if inside and self._cmd:
            self._cmd()


# ==========================================================
# 6. 상단 블리치 타이틀 배너
# ==========================================================
banner = tk.Canvas(root, height=96, bg="#06070c", highlightthickness=0)
banner.pack(fill="x", padx=18, pady=(10, 6))


def draw_bleach_banner(event=None):
    w = max(800, banner.winfo_width())
    h = 96
    banner.delete("all")
    banner.create_rectangle(0, 0, w, h, fill="#07080e", outline="")

    banner.create_polygon(0, 0, w * 0.27, 0, w * 0.21, h, 0, h, fill="#111320", outline="")
    banner.create_polygon(w, 0, w * 0.73, 0, w * 0.79, h, w, h, fill="#111320", outline="")
    banner.create_polygon(w * 0.24, 0, w * 0.26, 0, w * 0.20, h, w * 0.18, h, fill=CRIMSON, outline="")
    banner.create_polygon(w * 0.74, 0, w * 0.76, 0, w * 0.82, h, w * 0.80, h, fill=CRIMSON, outline="")

    cx = w * 0.5
    banner.create_text(w * 0.11, h * 0.50, text="死神代行", fill="#25293d", font=("맑은 고딕", 20, "bold"))
    banner.create_text(w * 0.89, h * 0.50, text="護廷十三隊", fill="#25293d", font=("맑은 고딕", 18, "bold"))

    banner.create_line(cx - 250, h * 0.62, cx + 250, h * 0.34, fill="#591320", width=10)
    banner.create_line(cx - 280, h * 0.64, cx + 280, h * 0.32, fill=CRIMSON, width=2)

    banner.create_text(cx + 4, h * 0.43 + 4, text="블  리  치", fill="#3d0b15", font=("맑은 고딕", 38, "bold"))
    banner.create_text(cx - 2, h * 0.43 - 1, text="블  리  치", fill=CRIMSON, font=("맑은 고딕", 38, "bold"))
    banner.create_text(cx, h * 0.43, text="블  리  치", fill=WHITE, font=("맑은 고딕", 38, "bold"))

    banner.create_text(cx, h * 0.82, text="B L E A C H   :   Z A N P A K U T O   S O U L   F O R G E",
                       fill=GOLD, font=("Arial", 10, "bold"))

    banner.create_rectangle(1, 1, w - 1, h - 1, outline="#2e334d", width=1)
    banner.create_line(0, h - 2, w, h - 2, fill=CRIMSON, width=2)


banner.bind("<Configure>", draw_bleach_banner)
root.after_idle(draw_bleach_banner)

# ==========================================================
# 7. 상단 상태 바
# ==========================================================
statusbar = tk.Frame(root, bg="#121420", height=46, highlightthickness=1, highlightbackground=BORDER)
statusbar.pack(fill="x", padx=18, pady=(0, 10))
statusbar.pack_propagate(False)

coin_label = label(statusbar, "◎  0", 13, GOLD, "#121420")
coin_label.pack(side="left", padx=(18, 16))

point_label = label(statusbar, "⚡ 영압 포인트  50", 12, CYAN, "#121420")
point_label.pack(side="left", padx=14)

inv_label = label(statusbar, "", 10, "#c8cde3", "#121420")
inv_label.pack(side="left", padx=14)

sound_btn = tk.Button(statusbar, text="♪ SOUND ON", command=lambda: toggle_sound(),
                      font=("맑은 고딕", 9, "bold"), bg="#1f2336", fg=GOLD,
                      activebackground="#323854", activeforeground=GOLD,
                      relief="flat", bd=0, padx=10, cursor="hand2")
sound_btn.pack(side="right", padx=(4, 14), pady=8)

def _nav_btn(parent, text, bg_c, hover_c, fg_c=WHITE):
    b = tk.Button(parent, text=text, font=("맑은 고딕", 9, "bold"), bg=bg_c, fg=fg_c,
                  activebackground=hover_c, activeforeground=WHITE,
                  relief="flat", bd=0, padx=10, cursor="hand2")
    b.bind("<Enter>", lambda _e: b.configure(bg=hover_c))
    b.bind("<Leave>", lambda _e: b.configure(bg=bg_c))
    return b

raid_btn = _nav_btn(statusbar, "☠ 레이드 [7]", "#1b5e44", "#2fae78", "#a8ffcf")
raid_btn.pack(side="right", padx=3, pady=8)

shop_btn = _nav_btn(statusbar, "浦 상점 [6]", "#23546b", "#317696")
shop_btn.pack(side="right", padx=3, pady=8)

collection_btn = _nav_btn(statusbar, "▣ 도감 [5]", "#453869", "#5f4e8f")
collection_btn.pack(side="right", padx=(8, 3), pady=8)

total_power_badge = tk.Frame(statusbar, bg="#26131c", highlightthickness=1, highlightbackground=CRIMSON)
total_power_badge.pack(side="right", padx=8, pady=6)
total_power_label = label(total_power_badge, "⚔ 총 전투력  0", 11, WHITE, "#26131c")
total_power_label.pack(padx=10, pady=2)

# ==========================================================
# 8. 메인 3단 그리드 레이아웃 (좌측 보관함 · 중앙 검/조작 · 우측 상태/제단)
# ==========================================================
main = tk.Frame(root, bg=BG)
main.pack(fill="both", expand=True, padx=18, pady=(0, 14))
main.grid_columnconfigure(0, weight=23)
main.grid_columnconfigure(1, weight=44)
main.grid_columnconfigure(2, weight=33)
main.grid_rowconfigure(0, weight=1)

left_col = tk.Frame(main, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 7))

mid_col = tk.Frame(main, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
mid_col.grid(row=0, column=1, sticky="nsew", padx=7)

right_col = tk.Frame(main, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
right_col.grid(row=0, column=2, sticky="nsew", padx=(7, 0))

stor_head = tk.Frame(left_col, bg=PANEL)
stor_head.pack(fill="x", padx=14, pady=(14, 4))
label(stor_head, "斬魄刀  보관함", 15, GOLD, PANEL).pack(side="left")
storage_count_label = label(stor_head, "0 / 6", 11, CYAN, PANEL)
storage_count_label.pack(side="right")

label(left_col, "보유한 모든 참백도의 전투력이 합산됩니다.\n만해(卍解) 참백도는 금색 테두리로 표시됩니다.",
      9, MUTED, PANEL, bold=False, justify="left").pack(anchor="w", padx=14, pady=(0, 8))

storage_list_frame = tk.Frame(left_col, bg=PANEL)
storage_list_frame.pack(fill="both", expand=True, padx=12, pady=(0, 6))

slot_widgets = []
for idx in range(MAX_STORAGE):
    box = tk.Frame(storage_list_frame, bg=CARD, highlightthickness=1, highlightbackground=BORDER, cursor="hand2")
    box.pack(fill="x", pady=4)
    stripe = tk.Frame(box, bg="#2b3048", width=5)
    stripe.pack(side="left", fill="y")

    inner = tk.Frame(box, bg=CARD)
    inner.pack(side="left", fill="both", expand=True, padx=9, pady=7)

    top_r = tk.Frame(inner, bg=CARD)
    top_r.pack(fill="x")
    s_title = label(top_r, f"SLOT 0{idx + 1}  ·  비어 있음", 11, MUTED, CARD)
    s_title.pack(side="left")
    s_badge = label(top_r, "", 8, GOLD, CARD)
    s_badge.pack(side="right")

    bot_r = tk.Frame(inner, bg=CARD)
    bot_r.pack(fill="x", pady=(2, 0))
    s_sub = label(bot_r, "참백도 소환으로 영혼을 각성시키세요", 9, "#636982", CARD, bold=False)
    s_sub.pack(side="left")
    s_pwr = label(bot_r, "", 9, CYAN, CARD)
    s_pwr.pack(side="right")

    slot_widgets.append((box, stripe, inner, top_r, bot_r, s_title, s_badge, s_sub, s_pwr))

storage_summary = make_card(left_col, padx=12, pady=10, border="#352636")
sum_power_lbl = label(storage_summary, "보관함 누적 전투력 :  0", 11, GOLD, CARD)
sum_power_lbl.pack(anchor="w")
sum_value_lbl = label(storage_summary, "보관함 총 매각 가치 :  0 코인", 9, MUTED, CARD, bold=False)
sum_value_lbl.pack(anchor="w", pady=(2, 0))

top_title_bar = tk.Frame(mid_col, bg=PANEL)
top_title_bar.pack(fill="x", padx=18, pady=(12, 4))

rarity_pill = tk.Label(top_title_bar, text="등급  -", font=("맑은 고딕", 11, "bold"),
                       bg="#23273b", fg=MUTED, padx=12, pady=5)
rarity_pill.pack(side="left")

stage_label = label(top_title_bar, "천타 (淺打)", 12, CRIMSON, PANEL)
stage_label.pack(side="right")

name_label = label(mid_col, "장착된 참백도 없음", 23, WHITE, PANEL)
name_label.pack(pady=(0, 4))

canvas_frame = tk.Frame(mid_col, bg="#070911", highlightthickness=2, highlightbackground="#2d324d")
canvas_frame.pack(padx=16, pady=4)
canvas = tk.Canvas(canvas_frame, width=500, height=370, bg="#070911", highlightthickness=0)
canvas.pack()

description = label(mid_col, "참백도를 소환해 사신의 힘을 해방하세요.", 11, "#d0d5eb", PANEL)
description.pack(pady=(6, 2))

status_box = tk.Frame(mid_col, bg="#191c2b", highlightthickness=1, highlightbackground="#313652")
status_box.pack(fill="x", padx=16, pady=(4, 6))
status_label = label(status_box, "◆ 참백도를 소환하고 만해까지 해방하세요! ◆", 11, GOLD, "#191c2b", height=2)
status_label.pack(fill="x", padx=8)

# --- 핵심 육성 액션 영역 (1줄 4버튼 · 단축키 1~4 / 상단 메뉴 5~7) ---
button_area = tk.Frame(mid_col, bg=PANEL)
button_area.pack(pady=(8, 14))

obtain_btn = FancyButton(button_area, "✦ 소환", "[1] 30,000 코인", "#9e253b", "#c9344f", width=118, height=64)
upgrade_btn = FancyButton(button_area, "⚔ 강화", "[2] 포인트 5 소모", "#2d528f", "#3e6db8", width=118, height=64)
training_btn = FancyButton(button_area, "✧ 수련", "[3] 5초 · +5 Pt", "#2e6b7d", "#3f8ca3", width=118, height=64)
sell_btn = FancyButton(button_area, "◈ 판매", "[4] 장착검 환전", "#8c5c26", "#b37734", width=118, height=64)

obtain_btn.grid(row=0, column=0, padx=5, pady=4)
upgrade_btn.grid(row=0, column=1, padx=5, pady=4)
training_btn.grid(row=0, column=2, padx=5, pady=4)
sell_btn.grid(row=0, column=3, padx=5, pady=4)

label(right_col, "斬魄刀  STATUS", 17, GOLD, PANEL).pack(pady=(14, 1))
label(right_col, "장착 참백도 스탯 및 해방 제단", 9, MUTED, PANEL, bold=False).pack(pady=(0, 6))

current_card = make_card(right_col, 14, 6)
current_name = label(current_card, "참백도 미보유", 18, WHITE, CARD)
current_name.pack(anchor="w", pady=(2, 2))
current_rarity = label(current_card, "등급  -   ·   기준가  -", 10, MUTED, CARD)
current_rarity.pack(anchor="w")
current_price = label(current_card, "판매 환전가  -", 14, GOLD, CARD)
current_price.pack(anchor="w", pady=(8, 2))
current_power = label(current_card, "개별 전투력  0   (총 전투력에 합산됨)", 11, CYAN, CARD)
current_power.pack(anchor="w", pady=(0, 2))

prob_card = make_card(right_col, 14, 6)
label(prob_card, "영압 해방 확률", 13, GOLD, CARD).pack(anchor="w", pady=(0, 3))
prob_stage = label(prob_card, "참백도를 소환하면 확률이 표시됩니다.", 9, MUTED, CARD)
prob_stage.pack(anchor="w", pady=(0, 4))

prob_big = label(prob_card, "—", 30, WHITE, CARD)
prob_big.pack(anchor="w", pady=(0, 2))

prob_bars = tk.Frame(prob_card, bg=CARD)
prob_bars.pack(fill="x", pady=3)


def probability_meter(parent, title, color):
    line = tk.Frame(parent, bg=CARD)
    line.pack(fill="x", pady=4)
    top = tk.Frame(line, bg=CARD)
    top.pack(fill="x")
    label(top, title, 10, WHITE, CARD).pack(side="left")
    val_lbl = label(top, "0%", 10, color, CARD)
    val_lbl.pack(side="right")
    track = tk.Frame(line, bg="#282d42", height=10)
    track.pack(fill="x", pady=(2, 0))
    fill = tk.Frame(track, bg=color, height=10, width=0)
    fill.place(x=0, y=0, relheight=1, width=0)
    return val_lbl, fill, track


success_value, success_fill, success_track = probability_meter(prob_bars, "성공 (단계 해방)", "#4ce09b")
failure_value, failure_fill, failure_track = probability_meter(prob_bars, "실패 (단계 유지)", "#f0bc59")
destroy_value, destroy_fill, destroy_track = probability_meter(prob_bars, "파괴 (도신 소멸)", "#f25268")

action_card = make_card(right_col, 14, 6)
label(action_card, "강화 제단 옵션", 12, GOLD, CARD).pack(anchor="w", pady=(0, 4))
label(action_card, "강화 소모  5 포인트   ·   수련 획득  +5 포인트", 10, WHITE, CARD).pack(anchor="w", pady=1)
label(action_card, "파괴 방지권 보유 시 파괴 판정을 자동 방어합니다.", 9, MUTED, CARD, bold=False).pack(anchor="w", pady=1)

boost_row = tk.Frame(action_card, bg=CARD)
boost_row.pack(fill="x", pady=(6, 2))
label(boost_row, "성공확률업권", 10, GOLD, CARD).pack(side="left")
boost_var = tk.StringVar(value="사용 안 함")
boost_menu = tk.OptionMenu(boost_row, boost_var, "사용 안 함")
boost_menu.config(font=("맑은 고딕", 9, "bold"), bg="#252a40", fg=WHITE,
                  activebackground="#383f5e", activeforeground=WHITE,
                  highlightthickness=0, relief="flat", bd=0, width=16, cursor="hand2")
boost_menu["menu"].config(bg="#252a40", fg=WHITE, font=("맑은 고딕", 9), activebackground="#525c87")
boost_menu.pack(side="right")

stage_card = make_card(right_col, 14, 6)
label(stage_card, "해방 계보", 12, GOLD, CARD).pack(anchor="w", pady=(0, 4))
stage_progress = label(stage_card, "○ ─── ○ ─── ○     천타 → 시해 → 만해", 10, WHITE, CARD)
stage_progress.pack(anchor="w", pady=2)
right_hint = label(stage_card, "해방 능력 : 미확인", 9, CYAN, CARD, bold=False, wraplength=330, justify="left")
right_hint.pack(anchor="w", pady=(2, 2))


# ==========================================================
# 9. 참백도 렌더링 엔진 (16종 · 천타/시해/만해)
# ==========================================================
def draw_slash_backdrop(cx, cy, color, accent, stage):
    r1 = 152 if stage == 2 else 130 if stage == 1 else 104
    r2 = 114 if stage == 2 else 96 if stage == 1 else 76
    canvas.create_oval(cx - r1, cy - r1, cx + r1, cy + r1,
                       outline=color, width=1, dash=(4, 6), tags="art")
    canvas.create_oval(cx - r2, cy - r2, cx + r2, cy + r2,
                       outline=accent, width=1, dash=(2, 8), tags="art")
    if stage >= 1:
        pts = []
        rad = 136 if stage == 2 else 112
        for i in range(6):
            ang = math.radians(i * 60 + 30)
            pts.extend([cx + rad * math.cos(ang), cy + rad * math.sin(ang)])
        canvas.create_polygon(pts, outline=color, fill="", width=1, dash=(6, 4), tags="art")
    if stage == 2:
        canvas.create_polygon(
            cx - 195, cy + 125, cx - 160, cy + 135,
            cx + 195, cy - 125, cx + 160, cy - 135,
            fill=color, stipple="gray25", outline="", tags="art"
        )
        canvas.create_line(cx - 185, cy + 130, cx + 185, cy - 130, fill=accent, width=2, tags="art")


def draw_tsuka(cx, guard_y, length, hilt_col, wrap_col, pommel_col, width=6, bandage=False):
    end_y = guard_y + length
    canvas.create_rectangle(cx - width, guard_y + 2, cx + width, end_y,
                            fill=hilt_col, outline="#0a0b10", width=1, tags="art")
    if bandage:
        for y in range(guard_y + 6, end_y - 4, 9):
            canvas.create_line(cx - width - 1, y, cx + width + 1, y + 5, fill=wrap_col, width=2, tags="art")
    else:
        for y in range(guard_y + 7, end_y - 7, 11):
            canvas.create_polygon(
                cx, y, cx + width, y + 5.5, cx, y + 11, cx - width, y + 5.5,
                fill=wrap_col, outline="", tags="art"
            )
    canvas.create_rectangle(cx - width - 1, end_y - 4, cx + width + 1, end_y + 3,
                            fill=pommel_col, outline="#111111", tags="art")
    return end_y


def draw_katana_base(cx, cy, blade_len, blade_w, blade_col, edge_col, guard_col, hilt_col, wrap_col,
                     curve=12, guard_style="oval", guard_size=22):
    tip_y = cy - blade_len // 2 - 22
    guard_y = cy + blade_len // 2 - 32

    canvas.create_polygon(
        cx - blade_w - 3, guard_y,
        cx - blade_w + curve - 3, tip_y + 18,
        cx + curve + 2, tip_y - 4,
        cx + blade_w + curve + 3, tip_y + 22,
        cx + blade_w + 3, guard_y,
        fill=edge_col, stipple="gray25", outline="", tags="art"
    )
    canvas.create_polygon(
        cx - blade_w, guard_y,
        cx - blade_w + curve, tip_y + 18,
        cx + curve, tip_y,
        cx + blade_w + curve, tip_y + 22,
        cx + blade_w, guard_y,
        fill=blade_col, outline=edge_col, width=1, tags="art"
    )
    canvas.create_line(cx + 1, guard_y - 6, cx + curve + 1, tip_y + 8, fill=edge_col, width=2, tags="art")
    canvas.create_rectangle(cx - blade_w - 1, guard_y - 10, cx + blade_w + 1, guard_y,
                            fill="#d9b45b", outline="#111111", tags="art")

    hilt_end_y = draw_tsuka(cx, guard_y, 72, hilt_col, wrap_col, guard_col, width=6)

    if guard_style == "rect":
        canvas.create_rectangle(cx - guard_size, guard_y - 4, cx + guard_size, guard_y + 5,
                                fill=guard_col, outline="#111111", width=1, tags="art")
    elif guard_style == "cross":
        canvas.create_rectangle(cx - guard_size, guard_y - 3, cx + guard_size, guard_y + 4,
                                fill=guard_col, outline="#111111", width=1, tags="art")
        canvas.create_rectangle(cx - 5, guard_y - 11, cx + 5, guard_y + 12,
                                fill=guard_col, outline="#111111", width=1, tags="art")
    elif guard_style == "star4":
        gs = guard_size
        canvas.create_polygon(
            cx, guard_y - 12, cx + 8, guard_y - 4, cx + gs, guard_y,
            cx + 8, guard_y + 4, cx, guard_y + 12, cx - 8, guard_y + 4,
            cx - gs, guard_y, cx - 8, guard_y - 4,
            fill=guard_col, outline="#111111", width=1, tags="art"
        )
    elif guard_style == "hex":
        gs = guard_size
        canvas.create_polygon(
            cx - gs, guard_y, cx - gs + 6, guard_y - 6, cx + gs - 6, guard_y - 6,
            cx + gs, guard_y, cx + gs - 6, guard_y + 6, cx - gs + 6, guard_y + 6,
            fill=guard_col, outline="#111111", width=1, tags="art"
        )
    else:
        canvas.create_oval(cx - guard_size, guard_y - 4, cx + guard_size, guard_y + 6,
                           fill=guard_col, outline="#111111", width=1, tags="art")

    return tip_y, guard_y, hilt_end_y


def render_sword_art(item, stage):
    cx, cy = 250, 178
    kind = item["kind"]
    col = item["color"]
    acc = item["accent"]
    draw_slash_backdrop(cx, cy, col, acc, stage)

    if kind == "zangetsu":
        if stage == 0:
            draw_katana_base(cx, cy, 186, 8, "#e3e8f5", "#ffffff", "#a8b2c7", "#181a24", "#c92a42",
                             curve=11, guard_style="rect", guard_size=24)
        elif stage == 1:
            guard_y = cy + 54
            tip_y = cy - 144
            canvas.create_polygon(
                cx, guard_y + 68, cx - 55, guard_y + 42, cx - 95, cy + 5,
                cx - 115, cy - 45, cx - 92, cy - 38, cx - 72, cy + 8, cx - 35, guard_y + 32,
                fill="#f2f5ff", outline="#b8c2db", width=1, tags="art"
            )
            canvas.create_polygon(
                cx - 19, guard_y, cx - 17, tip_y + 34, cx + 15, tip_y, cx + 23, tip_y + 42, cx + 16, guard_y,
                fill="#1b1e29", outline="#68728c", width=1, tags="art"
            )
            canvas.create_polygon(
                cx + 4, guard_y - 1, cx + 7, tip_y + 28, cx + 15, tip_y + 2, cx + 21, tip_y + 41, cx + 15, guard_y - 1,
                fill="#f7f9ff", outline="", tags="art"
            )
            draw_tsuka(cx, guard_y, 70, "#e6eaf5", "#9aa3bd", "#cfd6e8", width=7, bandage=True)
            canvas.create_arc(cx - 125, cy - 158, cx + 125, cy + 85, start=32, extent=116,
                              style="arc", outline="#5ce1ff", width=4, tags="art")
        else:
            tip_y, guard_y, hilt_end = draw_katana_base(
                cx, cy, 206, 5, "#0d0e14", "#ff2a4b", "#14161f", "#0d0e14", "#d92644",
                curve=7, guard_style="rect", guard_size=10
            )
            canvas.create_rectangle(cx - 24, guard_y - 3, cx + 24, guard_y + 3, fill="#161822", outline="#ff2a4b", tags="art")
            canvas.create_line(cx - 24, guard_y, cx - 24, guard_y - 11, fill="#ff2a4b", width=3, tags="art")
            canvas.create_line(cx + 24, guard_y, cx + 24, guard_y + 11, fill="#ff2a4b", width=3, tags="art")
            for i in range(6):
                oy = hilt_end + 3 + i * 7
                ox = cx + int(math.sin(i * 1.1) * 7)
                canvas.create_oval(ox - 4, oy - 3, ox + 4, oy + 3, outline="#c5cde0", width=2, tags="art")
            canvas.create_arc(cx - 138, cy - 168, cx + 138, cy + 92, start=25, extent=130,
                              style="arc", outline="#0b0c12", width=11, tags="art")
            canvas.create_arc(cx - 138, cy - 168, cx + 138, cy + 92, start=25, extent=130,
                              style="arc", outline="#ff2a4b", width=3, tags="art")

    elif kind == "fire":
        if stage == 0:
            draw_katana_base(cx, cy, 186, 7, "#e8edf7", "#ffffff", "#d9a441", "#2b1636", "#7a3b96",
                             curve=13, guard_style="oval", guard_size=22)
        elif stage == 1:
            tip_y, guard_y, _ = draw_katana_base(
                cx, cy, 190, 7, "#ff8c3b", "#fff099", "#e0a83b", "#3a1510", "#ff5722",
                curve=13, guard_style="oval", guard_size=23
            )
            for i in range(11):
                fy = guard_y - 10 - i * 16
                side = -1 if i % 2 == 0 else 1
                w_fl = 30 - i
                canvas.create_polygon(
                    cx, fy, cx + side * w_fl, fy - 9, cx + side * (w_fl * 0.45), fy - 24,
                    fill="#ff4d1a", outline="#ffd166", tags="art"
                )
        else:
            tip_y, guard_y, _ = draw_katana_base(
                cx, cy, 198, 6, "#171414", "#ff772b", "#b88228", "#24100c", "#ff4500",
                curve=11, guard_style="oval", guard_size=22
            )
            for yy in range(tip_y + 24, guard_y - 14, 22):
                canvas.create_line(cx - 2, yy, cx + 6, yy - 10, fill="#ff5500", width=2, tags="art")
            for r in (48, 86, 126):
                canvas.create_oval(cx - r, cy - 22 - r, cx + r, cy - 22 + r,
                                   outline="#ff5e1a", width=2, dash=(4, 5), tags="art")

    elif kind == "water":
        tip_y, guard_y, _ = draw_katana_base(
            cx, cy, 186, 6, "#e6f5ff", "#ffffff", "#94b8c7", "#17332b", "#2e7d67",
            curve=11, guard_style="hex", guard_size=23
        )
        if stage >= 1:
            for idx_w, w_rad in enumerate((52, 92, 134)):
                canvas.create_oval(cx - w_rad, guard_y + 8 - w_rad // 3,
                                   cx + w_rad, guard_y + 8 + w_rad // 3,
                                   outline="#5ce1ff" if idx_w % 2 == 0 else "#ffffff",
                                   width=2 if stage == 2 else 1, tags="art")
        if stage == 2:
            for shift in (-76, 76):
                canvas.create_line(cx + shift, guard_y - 8, cx + shift + 9, tip_y + 10,
                                   fill="#5ce1ff", width=3, dash=(4, 4), tags="art")
                canvas.create_polygon(
                    cx + shift - 16, guard_y - 8, cx + shift - 11, guard_y - 13,
                    cx + shift + 11, guard_y - 13, cx + shift + 16, guard_y - 8,
                    cx + shift + 11, guard_y - 3, cx + shift - 11, guard_y - 3,
                    outline="#a8ecff", fill="", width=1, tags="art"
                )

    elif kind == "sakura":
        if stage < 2:
            draw_katana_base(cx, cy, 185, 6, "#eef2fa" if stage == 0 else "#ffd6eb", "#ffffff",
                             "#c29b61", "#2c1d38", "#d982b5" if stage == 0 else "#ff85c0",
                             curve=11, guard_style="rect", guard_size=22)
        else:
            for bx, bh in ((-128, 92), (-82, 112), (-38, 124), (38, 124), (82, 112), (128, 92)):
                canvas.create_rectangle(cx + bx - 6, cy - bh + 20, cx + bx + 6, cy + bh,
                                        fill="#dce3f2", outline="#ff85c0", width=1, tags="art")
                canvas.create_polygon(cx + bx - 6, cy - bh + 20, cx + bx, cy - bh - 4, cx + bx + 6, cy - bh + 20,
                                        fill="#ffffff", outline="#ff85c0", tags="art")
            canvas.create_oval(cx - 26, cy - 26, cx + 26, cy + 26, fill="#ff85c0", stipple="gray50", outline="#ffffff", tags="art")

        petal_cnt = 0 if stage == 0 else (24 if stage == 1 else 45)
        rng = random.Random(77 + stage)
        for _ in range(petal_cnt):
            px = cx + rng.randint(-175, 175)
            py = cy + rng.randint(-140, 130)
            canvas.create_polygon(px - 4, py, px, py - 2, px + 4, py, px, py + 2,
                                  fill=rng.choice(["#ff85c0", "#ffb3d9", "#ffe6f2"]), outline="", tags="art")

    elif kind == "mirror":
        tip_y, guard_y, _ = draw_katana_base(
            cx, cy, 182, 6, "#fff5cc", "#ffd166", "#d4af37", "#3a2510", "#e09f3e",
            curve=10, guard_style="oval", guard_size=22
        )
        if stage >= 1:
            for ang_d in (0, 90, 180, 270):
                rad = math.radians(ang_d + 45)
                mx, my = cx + 92 * math.cos(rad), cy - 15 + 92 * math.sin(rad)
                canvas.create_rectangle(mx - 22, my - 14, mx + 22, my + 14,
                                        outline="#ffd166", fill="#fff3b0", stipple="gray25", width=2, tags="art")
        if stage == 2:
            canvas.create_oval(cx - 125, cy - 140, cx + 125, cy + 110,
                               outline="#ffffff", width=3, dash=(6, 4), tags="art")

    elif kind == "ice":
        tip_y, guard_y, hilt_end = draw_katana_base(
            cx, cy, 186, 7, "#d9f8ff" if stage >= 1 else "#e6edf7", "#ffffff",
            "#d9a441", "#163b4d", "#36b5c9", curve=11, guard_style="star4", guard_size=24
        )
        chain_pts = [(cx, hilt_end + 3), (cx + 22, hilt_end + 14), (cx + 46, hilt_end + 10), (cx + 66, hilt_end - 4)]
        canvas.create_line(chain_pts, fill="#c5d4e0", width=2, smooth=True, tags="art")
        mx, my = chain_pts[-1]
        canvas.create_arc(mx - 10, my - 10, mx + 10, my + 10, start=40, extent=220,
                          style="arc", outline="#e6f7ff", width=3, tags="art")
        if stage >= 1:
            for dx, dy in [(-68, -50), (68, -50), (-82, 22), (82, 22)]:
                canvas.create_polygon(
                    cx + dx, cy + dy - 13, cx + dx + 11, cy + dy,
                    cx + dx, cy + dy + 13, cx + dx - 11, cy + dy,
                    fill="#6be8ff", outline="#ffffff", width=1, tags="art"
                )
        if stage == 2:
            canvas.create_polygon(
                cx - 16, cy - 22, cx - 160, cy - 98, cx - 132, cy + 12, cx - 22, cy + 18,
                fill="#4ce8ff", stipple="gray50", outline="#ffffff", width=2, tags="art"
            )
            canvas.create_polygon(
                cx + 16, cy - 22, cx + 160, cy - 98, cx + 132, cy + 12, cx + 22, cy + 18,
                fill="#4ce8ff", stipple="gray50", outline="#ffffff", width=2, tags="art"
            )
            for fx, fy in [(cx - 72, cy - 108), (cx, cy - 132), (cx + 72, cy - 108)]:
                canvas.create_polygon(fx, fy - 13, fx + 11, fy, fx, fy + 13, fx - 11, fy,
                                      fill="#c93b6b", outline="#ffd6e7", width=1, tags="art")

    elif kind == "spear":
        b_len = 132 if stage == 0 else (198 if stage == 1 else 224)
        tip_y, guard_y, _ = draw_katana_base(
            cx, cy + (18 if stage == 0 else 0), b_len, 5, "#eef5e6", "#ffffff",
            "#c7d1c0", "#253b47", "#6eb5d9", curve=0, guard_style="rect", guard_size=22
        )
        canvas.create_arc(cx - 24, guard_y - 8, cx, guard_y + 8, start=0, extent=180,
                          style="arc", outline="#dce6d5", width=2, tags="art")
        canvas.create_arc(cx, guard_y - 8, cx + 24, guard_y + 8, start=180, extent=180,
                          style="arc", outline="#dce6d5", width=2, tags="art")
        if stage >= 1:
            for ry in (guard_y - 35, guard_y - 85, tip_y + 20):
                canvas.create_oval(cx - 24, ry - 5, cx + 24, ry + 5, outline="#a8e84c", width=2, tags="art")
        if stage == 2:
            canvas.create_line(cx, tip_y, cx, 10, fill="#ffffff", width=4, tags="art")
            canvas.create_line(cx, tip_y, cx, 10, fill="#a8e84c", width=10, stipple="gray50", tags="art")

    elif kind == "dual":
        specs = [(-38, 178, 12, -10), (42, 148, 26, 10)]
        for offset_x, b_len, y_shift, crv in specs:
            _, _, h_end = draw_katana_base(
                cx + offset_x, cy + y_shift, b_len, 6, "#ebe6f7", "#ffffff",
                "#d4af37", "#232533", "#4a4e69", curve=crv, guard_style="rect", guard_size=20
            )
            canvas.create_line(cx + offset_x, h_end + 3, cx + offset_x + (crv // 2), h_end + 18,
                               fill="#ff6b9d", width=3, tags="art")
        if stage >= 1:
            canvas.create_arc(cx - 120, cy - 95, cx + 120, cy + 95, start=15, extent=150,
                              style="arc", outline="#b983ff", width=3, tags="art")
        if stage == 2:
            canvas.create_oval(cx - 115, cy - 115, cx + 115, cy + 115,
                               outline="#ff2e55", width=2, tags="art")
            canvas.create_line(cx - 135, cy - 35, cx + 135, cy + 40, fill="#ff2e55", width=2, dash=(5, 3), tags="art")
            canvas.create_line(cx - 135, cy + 40, cx + 135, cy - 35, fill="#ff2e55", width=2, dash=(5, 3), tags="art")

    elif kind == "thunder_snow":
        for off_x, crv in ((-34, -8), (34, 8)):
            draw_katana_base(cx + off_x, cy + 14, 172, 5, "#e6f7ff", "#ffffff",
                             "#c5d4e0", "#1e2d3d", "#74b9ff", curve=crv, guard_style="oval", guard_size=18)
        if stage >= 1:
            canvas.create_line(cx - 34, cy + 86, cx, cy + 104, cx + 34, cy + 86,
                               fill="#9be8ff", width=2, tags="art")
            canvas.create_rectangle(cx - 7, cy + 98, cx + 7, cy + 116, fill="#ffffff", outline="#74b9ff", tags="art")
        if stage == 2:
            canvas.create_line(cx - 130, cy - 90, cx + 130, cy + 50, fill="#ffffff", width=3, tags="art")
            canvas.create_line(cx + 130, cy - 90, cx - 130, cy + 50, fill="#9be8ff", width=3, tags="art")

    elif kind == "crimson_blade":
        tip_y, guard_y, hilt_end = draw_katana_base(
            cx, cy, 184, 6, "#ffecec", "#ff6b6b", "#b83b3b", "#3d1414", "#c0392b",
            curve=6, guard_style="oval", guard_size=21
        )
        if stage >= 1:
            canvas.create_line(cx, hilt_end + 3, cx, hilt_end + 34, fill="#ff6b6b", width=4, tags="art")
            canvas.create_polygon(cx - 7, hilt_end + 34, cx, hilt_end + 48, cx + 7, hilt_end + 34,
                                  fill="#ff4d4d", outline="#ffe066", tags="art")
        if stage == 2:
            canvas.create_polygon(cx - 18, tip_y - 10, cx, tip_y - 34, cx + 18, tip_y - 10,
                                  fill="#ff6b6b", outline="#ffe066", width=2, tags="art")

    elif kind == "snow":
        tip_y, guard_y, hilt_end = draw_katana_base(
            cx, cy, 186, 6, "#ffffff", "#9be8ff", "#f2f7fc", "#ffffff", "#d9f2ff",
            curve=10, guard_style="rect", guard_size=22
        )
        canvas.create_line(
            cx, hilt_end + 2, cx - 26, hilt_end + 24, cx - 58, hilt_end + 10, cx - 82, hilt_end + 26,
            fill="#ffffff", width=3, smooth=True, tags="art"
        )
        if stage >= 1:
            canvas.create_oval(cx - 86, cy - 86, cx + 86, cy + 86,
                               outline="#ffffff", width=2, dash=(3, 5), tags="art")
        if stage == 2:
            canvas.create_rectangle(cx - 32, 14, cx + 32, 336,
                                    fill="#dff6ff", stipple="gray25", outline="#ffffff", width=1, tags="art")
            canvas.create_oval(cx - 48, tip_y - 16, cx + 48, tip_y + 16,
                               outline="#ffffff", width=2, tags="art")

    elif kind == "lightning":
        tip_y, guard_y, _ = draw_katana_base(
            cx, cy + 12, 152, 5, "#d8eeff", "#73c2fb", "#d4af37", "#182030", "#4b7bec",
            curve=6, guard_style="cross", guard_size=18
        )
        if stage >= 1:
            pts = [(cx - 75, cy - 55), (cx - 28, cy - 20), (cx - 50, cy - 10), (cx - 12, cy + 25)]
            canvas.create_line(pts, fill="#fff3b0", width=3, tags="art")
        if stage == 2:
            pts_r = [(cx + 75, cy - 55), (cx + 28, cy - 20), (cx + 50, cy - 10), (cx + 12, cy + 25)]
            canvas.create_line(pts_r, fill="#73c2fb", width=3, tags="art")
            canvas.create_oval(cx - 105, cy - 105, cx + 105, cy + 105, outline="#fff3b0", width=2, dash=(4, 4), tags="art")

    elif kind == "shadow_wrap":
        tip_y, guard_y, hilt_end = draw_katana_base(
            cx, cy, 184, 6, "#242238", "#a29bfe", "#6c5ce7", "#161424", "#a29bfe",
            curve=16, guard_style="oval", guard_size=21
        )
        if stage >= 1:
            canvas.create_arc(cx - 48, tip_y - 12, cx + 38, tip_y + 52, start=10, extent=170,
                              style="arc", outline="#a29bfe", width=4, tags="art")
        if stage == 2:
            canvas.create_line(cx, hilt_end + 4, cx - 45, hilt_end + 28, cx + 45, hilt_end + 36,
                               fill="#fd79a8", width=2, smooth=True, tags="art")

    elif kind == "scabbard":
        tip_y, guard_y, _ = draw_katana_base(
            cx, cy, 182, 6, "#e6f2ff", "#74b9ff", "#5c7cfa", "#1b263b", "#74b9ff",
            curve=10, guard_style="rect", guard_size=21
        )
        if stage >= 1:
            canvas.create_line(cx + 8, tip_y + 24, cx + 26, tip_y + 24, cx + 26, tip_y + 42,
                               fill="#74b9ff", width=3, tags="art")
        if stage == 2:
            canvas.create_line(cx - 8, tip_y + 58, cx - 26, tip_y + 58, cx - 26, tip_y + 76,
                               fill="#dfe6e9", width=3, tags="art")

    elif kind == "shrine_bell":
        tip_y, guard_y, _ = draw_katana_base(
            cx, cy, 194, 8, "#f5ecd7", "#ffeaa7", "#b8860b", "#2d2013", "#d4af37",
            curve=9, guard_style="oval", guard_size=25
        )
        if stage >= 1:
            canvas.create_oval(cx - 18, guard_y - 26, cx + 18, guard_y + 10,
                               outline="#ffeaa7", width=2, dash=(3, 3), tags="art")
        if stage == 2:
            for r in (62, 108):
                canvas.create_oval(cx - r, cy - 20 - r, cx + r, cy - 20 + r,
                                   outline="#fab1a0", width=2, dash=(5, 5), tags="art")

    elif kind == "snake_whip":
        guard_y = cy + 56
        draw_tsuka(cx, guard_y, 68, "#2b1919", "#c0392b", "#d4af37", width=6)
        canvas.create_rectangle(cx - 20, guard_y - 4, cx + 20, guard_y + 5,
                                fill="#d4af37", outline="#111111", width=1, tags="art")
        seg_cnt = 5 if stage == 0 else (9 if stage == 1 else 13)
        cur_x, cur_y = float(cx), float(guard_y - 4)
        for i in range(seg_cnt):
            nx = cx + math.sin(i * 0.85) * (12 if stage == 0 else 28)
            ny = cur_y - 16
            canvas.create_line(cur_x, cur_y, nx, ny, fill="#e6ecf5" if i % 2 == 0 else "#55efc4",
                               width=5 if i < seg_cnt - 1 else 3, tags="art")
            cur_x, cur_y = nx, ny
        canvas.create_polygon(cur_x - 6, cur_y, cur_x, cur_y - 18, cur_x + 6, cur_y,
                              fill="#55efc4", outline="#ffffff", tags="art")


# ==========================================================
# 10. 캔버스 및 UI 전체 동기화
# ==========================================================
def draw_sword():
    canvas.delete("all")
    active = get_active()
    if active is None:
        canvas.configure(bg="#090b14")
        canvas.create_oval(145, 80, 355, 290, outline="#22273d", width=1, dash=(4, 6))
        canvas.create_text(250, 155, text="NO ZANPAKUTO", fill="#4c5373", font=("Arial", 22, "bold"))
        canvas.create_text(250, 192, text="좌측 보관함에서 참백도를 선택하거나\n'✦ 참백도 소환'으로 영혼을 깨우세요",
                           fill=MUTED, font=("맑은 고딕", 10), justify="center")
        return

    sw = active["sword"]
    lv = int(active["level"])
    canvas.configure(bg="#190b14" if lv == 2 else "#0b1826" if lv == 1 else "#080b14")
    render_sword_art(sw, lv)

    stage_kor = ["천타 (淺打)", "시해 (始解)", "만해 (卍解)"][lv]
    canvas.create_rectangle(95, 332, 405, 360, fill="#0e111d", outline=GOLD if lv == 2 else sw["color"], width=2 if lv == 2 else 1, tags="art")
    canvas.create_text(250, 346, text=f"{stage_kor}   ·   {sw['name']}",
                       fill=GOLD if lv == 2 else WHITE, font=("맑은 고딕", 11, "bold"), tags="art")


def refresh_storage_panel():
    storage_count_label.config(text=f"{len(stored_swords)} / {MAX_STORAGE}")
    for idx, (box, stripe, inner, top_r, bot_r, s_title, s_badge, s_sub, s_pwr) in enumerate(slot_widgets):
        if idx < len(stored_swords):
            entry = stored_swords[idx]
            sw = entry["sword"]
            lv = int(entry["level"])
            is_eq = (idx == active_idx)
            is_bankai = (lv == 2)

            if is_bankai:
                bg_c = "#262010" if is_eq else "#1e1a0e"
                bd_c = GOLD
                hl_w = 3 if is_eq else 2
            else:
                bg_c = "#1f2438" if is_eq else CARD
                bd_c = sw["color"] if is_eq else BORDER
                hl_w = 2 if is_eq else 1

            box.config(bg=bg_c, highlightbackground=bd_c, highlightthickness=hl_w)
            stripe.config(bg=GOLD if is_bankai else sw["color"])
            for f in (inner, top_r, bot_r):
                f.config(bg=bg_c)
            for lb in (s_title, s_badge, s_sub, s_pwr):
                lb.config(bg=bg_c)

            st_txt = ["천타", "시해", "만해"][lv]
            s_title.config(text=f"{sw['name']}  [{st_txt}]", fg=GOLD if is_bankai else sw["color"])
            s_badge.config(text="★ 만해 장착중" if (is_bankai and is_eq) else ("★ 만해" if is_bankai else ("◀ 장착중" if is_eq else "클릭 장착")),
                           fg=GOLD if (is_bankai or is_eq) else MUTED)
            s_sub.config(text=f"등급 {sw['rarity']}  ·  판매 {calc_sell_price(entry):,}", fg=RARITY_COLORS.get(sw["rarity"], "#b7bdd6"))
            s_pwr.config(text=f"+{calc_item_power(entry):,}", fg=GOLD if is_bankai else CYAN)

            for w in (box, stripe, inner, top_r, bot_r, s_title, s_badge, s_sub, s_pwr):
                w.bind("<Button-1>", lambda _e, i=idx: equip_slot(i))
        else:
            box.config(bg="#0f111a", highlightbackground="#212538", highlightthickness=1)
            stripe.config(bg="#212538")
            for f in (inner, top_r, bot_r):
                f.config(bg="#0f111a")
            for lb in (s_title, s_badge, s_sub, s_pwr):
                lb.config(bg="#0f111a")

            s_title.config(text=f"SLOT 0{idx + 1}  ·  비어 있음", fg="#555b75")
            s_badge.config(text="")
            s_sub.config(text="보관 가능 슬롯", fg="#41465c")
            s_pwr.config(text="")

            for w in (box, stripe, inner, top_r, bot_r, s_title, s_badge, s_sub, s_pwr):
                w.unbind("<Button-1>")

    tot_pwr = calc_total_power()
    tot_val = sum(calc_sell_price(e) for e in stored_swords)
    sum_power_lbl.config(text=f"보관함 누적 전투력 :  {tot_pwr:,}")
    sum_value_lbl.config(text=f"보관함 총 매각 가치 :  {tot_val:,} 코인")


def rebuild_boost_menu():
    global selected_boost
    if selected_boost and inventory["boost"].get(selected_boost, 0) <= 0:
        selected_boost = 0
    menu = boost_menu["menu"]
    menu.delete(0, "end")

    def choose(value):
        global selected_boost
        selected_boost = value
        root.after_idle(update)

    menu.add_command(label="사용 안 함", command=lambda: choose(0))
    for pct in (10, 20, 30):
        have = inventory["boost"][pct]
        if have > 0:
            menu.add_command(label=f"+{pct}%p   (보유 {have}장)", command=lambda v=pct: choose(v))
    if selected_boost:
        boost_var.set(f"+{selected_boost}%p   (보유 {inventory['boost'][selected_boost]}장)")
    else:
        boost_var.set("사용 안 함")


def refresh_top():
    coin_label.config(text=f"◎  {coins:,}")
    point_label.config(text=f"⚡ 영압 포인트  {points}")
    inv_label.config(text=inventory_text())
    total_power_label.config(text=f"⚔ 총 전투력  {calc_total_power():,}")
    rebuild_boost_menu()
    if shop_win is not None and shop_win.winfo_exists():
        refresh_shop()
    if raid_win is not None and raid_win.winfo_exists():
        refresh_raid_info()


def sync_stage_display(lv):
    lv_i = int(lv)
    stage_text = ["천타 (淺打)", "시해 (始解)", "만해 (卍解)"][lv_i]
    stage_col = [CRIMSON, CYAN, GOLD][lv_i]
    stage_label.config(text=stage_text, fg=stage_col)
    stage_progress.config(text=[
        "● ─── ○ ─── ○     천타 → 시해 → 만해",
        "● ─── ● ─── ○     천타 → 시해 → 만해",
        "● ─── ● ─── ●     천타 → 시해 → 만해"
    ][lv_i])


def update():
    refresh_top()
    refresh_storage_panel()
    active = get_active()

    if active:
        sw = active["sword"]
        lv = int(active["level"])
        active["level"] = lv
        pwr = calc_item_power(active)
        sell_p = calc_sell_price(active)

        name_label.config(text=sw["name"], fg=sw["color"])
        sync_stage_display(lv)
        rarity_pill.config(text=f"등급  {sw['rarity']}", fg=sw["color"], bg="#22263b")

        skill = sw["shikai"] if lv == 1 else sw["bankai"] if lv == 2 else "아직 봉인된 상태 (강화로 시해 해방)"
        description.config(text=f"{['천타', '시해', '만해'][lv]}  ·  {skill}")

        current_name.config(text=sw["name"], fg=sw["color"])
        current_rarity.config(text=f"등급  {sw['rarity']}   ·   기준가  {sw['price']:,} 코인")
        current_price.config(text=f"판매 환전가  {sell_p:,} 코인  ({int(SELL_MULTIPLIERS[lv]*100)}%)")
        current_power.config(text=f"개별 전투력  {pwr:,}   (총 전투력 {calc_total_power():,})")

        boost_now = selected_boost if lv < 2 else 0
        if lv < 2:
            success, failure, destroy = get_rates(lv, boost_now, active["sword"]["rarity"])
            tag = f"  (+{boost_now}%p)" if boost_now else ""
            prob_stage.config(text=("천타 → 시해 해방 확률" if lv == 0 else "시해 → 만해 해방 확률") + tag)
            prob_big.config(text=f"{success}%", fg="#ffd45e" if boost_now else "#4ce09b")
        else:
            success, failure, destroy = 0, 0, 0
            prob_stage.config(text="최종 경지 · 만해(卍解) 해방 완료")
            prob_big.config(text="卍解", fg=GOLD)

        for val_lbl, fill, track, val in (
            (success_value, success_fill, success_track, success),
            (failure_value, failure_fill, failure_track, failure),
            (destroy_value, destroy_fill, destroy_track, destroy),
        ):
            val_lbl.config(text=f"{val}%")
            fill.place_configure(width=int(track.winfo_width() * val / 100))

        right_hint.config(text=f"해방 능력 : {skill}")
    else:
        name_label.config(text="장착된 참백도 없음", fg=WHITE)
        stage_label.config(text="미장착", fg=MUTED)
        rarity_pill.config(text="등급  -", fg=MUTED, bg="#1d2030")
        description.config(text="참백도를 소환하거나 좌측 보관함에서 장착하세요.")

        current_name.config(text="참백도 미장착", fg=WHITE)
        current_rarity.config(text="등급  -   ·   기준가  -")
        current_price.config(text="판매 환전가  -")
        current_power.config(text=f"보관 누적 총 전투력  {calc_total_power():,}")
        prob_stage.config(text="참백도를 장착하면 확률이 표시됩니다.")
        prob_big.config(text="—", fg=WHITE)
        for val_lbl, fill in (
            (success_value, success_fill),
            (failure_value, failure_fill),
            (destroy_value, destroy_fill),
        ):
            val_lbl.config(text="0%")
            fill.place_configure(width=0)
        stage_progress.config(text="○ ─── ○ ─── ○     천타 → 시해 → 만해")
        right_hint.config(text="해방 능력 : 미확인")

    draw_sword()


def message(text, color=GOLD):
    status_label.config(text=f"◆ {text} ◆", fg=color)


# ==========================================================
# 11. 이펙트 연출 (속도선 · 영압 기둥 · 베기 · 타이틀 카드 · 레터박스)
# ==========================================================
def play_effect(kind, title, subtitle, color=None):
    global animation_running, anim_job_id
    if anim_job_id is not None:
        try:
            root.after_cancel(anim_job_id)
        except Exception:
            pass
        anim_job_id = None
    animation_running = True
    play_sound("summon_theme" if kind == "obtain" else kind)

    active = get_active()
    base_col = color or (active["sword"]["color"] if active else GOLD)
    palettes = {
        "obtain": [WHITE, GOLD, CYAN],
        "shikai": [WHITE, base_col, CYAN],
        "bankai": [CRIMSON, WHITE, GOLD, base_col],
        "failure": ["#ff3b5c", "#7a1426", MUTED],
        "destroy": ["#ff2e4c", "#ff8c24", WHITE],
        "training": [GOLD, CYAN, WHITE],
        "sell": [GOLD, "#fff3b0", "#7ee2a8"],
        "protect": [CYAN, WHITE, GOLD],
    }
    palette = palettes.get(kind, [WHITE, GOLD])
    totals = {"bankai": 42, "shikai": 30, "destroy": 44, "obtain": 58,
              "failure": 40, "protect": 44, "training": 34, "sell": 36}
    total_frames = totals.get(kind, 36)
    heavy = kind in ("bankai", "destroy", "obtain")
    cinematic = kind in ("bankai", "shikai", "destroy", "obtain")
    CX, CY = 250, 180
    ghost = {"shikai": "始解", "bankai": "卍解", "destroy": "破砕", "obtain": "覚醒",
             "failure": "失敗", "protect": "護符", "training": "修練", "sell": "売却"}.get(kind, "")
    band_col = {"bankai": "#7a0f22", "destroy": "#5a0a18", "failure": "#2a0a12"}.get(kind, "#0b0d17")
    ghost_col = "#a31830" if kind == "bankai" else "#1f2336"

    rising = [[random.uniform(20, 480), random.uniform(200, 380), -random.uniform(1.2, 4.5),
               random.uniform(1.5, 4.5), random.uniform(0, 6.28)] for _ in range(46)]
    burst = []
    for _ in range(60):
        ang = random.uniform(0, 2 * math.pi)
        spd = random.uniform(3, 12) if heavy else random.uniform(1.5, 6)
        burst.append([float(CX), float(CY), math.cos(ang) * spd, math.sin(ang) * spd, random.randint(2, 6)])

    shards = []
    if kind == "destroy":
        for _ in range(16):
            ang = random.uniform(0, 2 * math.pi)
            spd = random.uniform(3, 10)
            shards.append([CX + random.randint(-30, 30), CY + random.randint(-60, 60),
                           math.cos(ang) * spd, math.sin(ang) * spd - 1.5,
                           random.uniform(5, 14), random.uniform(0, 6.28), random.uniform(-0.4, 0.4)])

    cracks = []
    if kind in ("destroy", "failure"):
        for _ in range(9 if kind == "destroy" else 5):
            ang = random.uniform(0, 2 * math.pi)
            x, y = float(CX), float(CY)
            pts = [(x, y)]
            for _ in range(random.randint(4, 7)):
                ang += random.uniform(-0.6, 0.6)
                ln = random.uniform(25, 60)
                x += math.cos(ang) * ln
                y += math.sin(ang) * ln
                pts.append((x, y))
            cracks.append(pts)

    slashes = []
    if kind in ("shikai", "bankai"):
        slashes = [(40, 320, 460, 40, 6), (60, 60, 440, 310, 14)]
        if kind == "bankai":
            slashes += [(30, 190, 470, 150, 22), (250, 10, 250, 360, 30)]

    frame = 0

    def finish_effect():
        global animation_running, anim_job_id
        animation_running = False
        anim_job_id = None
        try:
            canvas.delete("fx")
            draw_sword()
        except Exception:
            pass

    def draw_speed_lines(n, col):
        for _ in range(n):
            a = random.uniform(0, 2 * math.pi)
            r1 = random.uniform(70, 150)
            r2 = r1 + random.uniform(60, 190)
            canvas.create_line(CX + math.cos(a) * r1, CY + math.sin(a) * r1 * 0.8,
                               CX + math.cos(a) * r2, CY + math.sin(a) * r2 * 0.8,
                               fill=col, width=random.choice((1, 1, 2, 3)), tags="fx")

    def animate():
        nonlocal frame
        global animation_running, anim_job_id
        if not canvas.winfo_exists():
            finish_effect()
            return
        try:
            canvas.delete("fx")
            if frame >= total_frames:
                finish_effect()
                return
            f = frame
            left = total_frames - f

            # 화면 흔들림
            if heavy and f < 16:
                amp = 6 if kind == "bankai" else 5
                canvas.move("art", random.randint(-amp, amp), random.randint(-amp, amp))
            elif kind in ("shikai", "failure") and f < 10:
                canvas.move("art", random.randint(-2, 2), random.randint(-2, 2))

            # 부드러운 영압 플래시
            if f < 3 and cinematic:
                fl = CRIMSON if kind == "bankai" else base_col
                canvas.create_rectangle(0, 0, 500, 370, fill=fl, stipple="gray50" if f > 0 else "gray75", outline="", tags="fx")

            # 어둠 깔기
            if kind in ("bankai", "destroy") and 5 <= f < 20:
                canvas.create_rectangle(0, 0, 500, 370, fill="#000000", stipple="gray50", outline="", tags="fx")

            # 영압 기둥
            if kind in ("shikai", "bankai") and 4 <= f < total_frames - 10:
                w = min((f - 4) * 14, 150 if kind == "bankai" else 96)
                canvas.create_rectangle(CX - w, 0, CX + w, 370, fill=base_col, stipple="gray25", outline="", tags="fx")
                canvas.create_rectangle(CX - w * 0.45, 0, CX + w * 0.45, 370, fill=WHITE, stipple="gray50",
                                        outline="", tags="fx")

            # 집중선
            if cinematic and 3 <= f < total_frames - 12:
                draw_speed_lines(26 if heavy else 16, WHITE if f % 2 == 0 else base_col)
            if kind == "failure" and f < 14:
                draw_speed_lines(10, "#7a1426")

            # 베기
            for (x1, y1, x2, y2, st) in slashes:
                if f >= st:
                    age = f - st
                    prog = min(1.0, age / 3.0)
                    ex = x1 + (x2 - x1) * prog
                    ey = y1 + (y2 - y1) * prog
                    wd = max(2, (16 if kind == "bankai" else 11) - age)
                    if age < 14:
                        canvas.create_line(x1, y1, ex, ey, fill=base_col, width=wd + 8, tags="fx")
                        canvas.create_line(x1, y1, ex, ey, fill=WHITE, width=max(1, wd // 2), tags="fx")

            # 충격파 링 (부드러운 확산)
            if kind in ("bankai", "shikai", "obtain", "destroy", "protect", "failure"):
                for ring_i in range(2):
                    r = (f - ring_i * 6) * (10 if heavy else 7)
                    if 6 < r < 310:
                        ring_col = GOLD if (kind == "bankai" and ring_i == 0) else (WHITE if ring_i == 1 else base_col)
                        canvas.create_oval(CX - r, CY - r, CX + r, CY + r,
                                           outline=ring_col,
                                           width=max(1, 3 - ring_i), tags="fx")

            # 방어 결계
            if kind == "protect" and f < 30:
                pts = []
                for i in range(6):
                    ang = math.radians(i * 60 + f * 4)
                    pts.extend([CX + 115 * math.cos(ang), CY + 115 * math.sin(ang)])
                canvas.create_polygon(pts, outline=CYAN, fill=CYAN, stipple="gray25", width=3, tags="fx")

            # 균열
            if cracks and f >= 3:
                reveal = min(1.0, (f - 3) / 10.0)
                for pts in cracks:
                    n = max(2, int(len(pts) * reveal))
                    flat = [c for p in pts[:n] for c in p]
                    canvas.create_line(*flat, fill=WHITE, width=3, tags="fx")
                    canvas.create_line(*flat, fill="#ff2e4c", width=1, tags="fx")

            # 파편
            if shards and f >= 8:
                for s in shards:
                    s[0] += s[2]
                    s[1] += s[3]
                    s[3] += 0.35
                    s[5] += s[6]
                    pts = []
                    for k in range(3):
                        aa = s[5] + k * 2.1
                        pts += [s[0] + math.cos(aa) * s[4], s[1] + math.sin(aa) * s[4]]
                    canvas.create_polygon(pts, fill=WHITE if (f // 3) % 2 == 0 else base_col,
                                          outline="#ff2e4c", tags="fx")

            # 상승 영자 입자
            if kind not in ("destroy", "failure"):
                for p in rising:
                    p[1] += p[2]
                    p[0] += math.sin(f / 6.0 + p[4]) * 1.2
                    if p[1] < -6:
                        p[1] = 376
                    sz = p[3]
                    canvas.create_oval(p[0] - sz, p[1] - sz, p[0] + sz, p[1] + sz,
                                       fill=palette[int(p[4] * 3) % len(palette)], outline="", tags="fx")

            # 폭발 입자
            for p in burst:
                p[0] += p[2]
                p[1] += p[3]
                p[2] *= 0.94
                p[3] *= 0.94
                if kind == "failure":
                    p[3] += 0.2
                sz = max(1, p[4] * (1.0 - f / total_frames))
                canvas.create_oval(p[0] - sz, p[1] - sz, p[0] + sz, p[1] + sz,
                                   fill=palette[f % len(palette)], outline="", tags="fx")

            # 레터박스
            if cinematic or kind in ("protect", "failure"):
                bar = min(44, f * 8) if left > 8 else max(0, left * 5)
                canvas.create_rectangle(0, 0, 500, bar, fill="#000000", outline="", tags="fx")
                canvas.create_rectangle(0, 370 - bar, 500, 370, fill="#000000", outline="", tags="fx")
                if bar > 10:
                    canvas.create_line(0, bar, 500, bar, fill=base_col, width=2, tags="fx")
                    canvas.create_line(0, 370 - bar, 500, 370 - bar, fill=base_col, width=2, tags="fx")

            # 세련된 시네마틱 배너 (단색 미니멀 수평 패널 + 한자 워터마크 + 깔끔한 타이포)
            if f >= 5 and left > 4:
                sl = (max(0, 11 - f) ** 2) * 3.5
                panel_bg = "#0c0e18" if kind not in ("bankai", "destroy") else "#18080e"
                accent_line = GOLD if kind == "bankai" else ("#ff4757" if kind in ("destroy", "failure") else base_col)
                # 반투명 암전 스트립
                canvas.create_rectangle(0, 132, 500, 236, fill="#05060a", stipple="gray75", outline="", tags="fx")
                canvas.create_rectangle(0, 136, 500, 232, fill=panel_bg, outline="", tags="fx")
                # 상하단 얇은 네온 라인 & 코너 악센트
                canvas.create_line(36, 136, 464, 136, fill=accent_line, width=2, tags="fx")
                canvas.create_line(36, 232, 464, 232, fill=accent_line, width=2, tags="fx")
                canvas.create_line(36, 136, 36, 146, fill=WHITE, width=2, tags="fx")
                canvas.create_line(464, 222, 464, 232, fill=WHITE, width=2, tags="fx")
                # 은은한 한자 워터마크
                canvas.create_text(CX + sl * 0.4, 184, text=ghost, font=("맑은 고딕", 48, "bold"),
                                   fill="#1b1f30" if kind != "bankai" else "#38101c", tags="fx")
                # 정돈된 한글 메인 타이틀 & 서브타이틀 (번쩍임 제거)
                canvas.create_text(CX + 2 + sl, 169, text=title, fill="#05060a",
                                   font=("맑은 고딕", 24, "bold"), tags="fx")
                canvas.create_text(CX + sl, 167, text=title, fill=WHITE,
                                   font=("맑은 고딕", 24, "bold"), tags="fx")
                canvas.create_text(CX + sl, 205, text=subtitle, fill=accent_line if kind != "failure" else "#c8cde3",
                                   font=("맑은 고딕", 11, "bold"), tags="fx")

            frame += 1
            anim_job_id = root.after(28, animate)
        except Exception:
            finish_effect()

    animate()


# ==========================================================
# 12. 게임 액션 로직
# ==========================================================
def equip_slot(idx):
    global active_idx
    if 0 <= idx < len(stored_swords) and idx != active_idx:
        active_idx = idx
        sw = stored_swords[idx]["sword"]
        st = ["천타", "시해", "만해"][int(stored_swords[idx]["level"])]
        play_sound("shunpo")
        update()
        message(f"순보 교체!  [{sw['name']} · {st}] 장착 완료", CYAN)


def obtain():
    global active_idx, coins, summon_count
    if len(stored_swords) >= MAX_STORAGE:
        play_sound("deny")
        message(f"보관함이 가득 찼습니다! (최대 {MAX_STORAGE}자루) 기존 검을 판매해 비워주세요.", CRIMSON)
        return
    if coins < SUMMON_COST:
        play_sound("deny")
        message(f"소환 비용이 부족합니다. 참백도 1회 소환에 {SUMMON_COST:,} 코인이 필요합니다.", CRIMSON)
        return

    coins -= SUMMON_COST
    awakened = inventory["awaken"] > 0
    if awakened:
        inventory["awaken"] -= 1
        awaken_pool = [s for s in SWORDS if s["rarity"] in ("초월", "전설")]
        awaken_weight = {"전설": 5, "초월": 2}
        picked = random.choices(awaken_pool, weights=[awaken_weight.get(s["rarity"], 1) for s in awaken_pool], k=1)[0]
    else:
        # 등급이 높을수록 소환 확률이 낮아짐 (희귀 > 영웅 > 전설 > 초월)
        rarity_weight = {"희귀": 14, "영웅": 6, "전설": 2, "초월": 2}
        picked = random.choices(SWORDS, weights=[rarity_weight.get(s["rarity"], 1) for s in SWORDS], k=1)[0]

    stored_swords.append({"sword": picked, "level": 0})
    active_idx = len(stored_swords) - 1
    collection.add(picked["name"])
    summon_count += 1
    update()
    message(f"[{picked['name']}] 소환!  -{SUMMON_COST:,} 코인  ·  {picked['rarity']} 등급", GOLD)
    play_effect("obtain", "참백도 각성", f"{picked['name']}  ·  {picked['rarity']} 등급", picked["color"])


def upgrade():
    global points, active_idx
    active = get_active()
    if active is None:
        play_sound("deny")
        message("먼저 참백도를 소환하거나 보관함에서 장착하세요!", CRIMSON)
        return

    cur_lv = int(active["level"])
    if cur_lv >= 2:
        message("이미 최종 경지인 만해(卍解)를 해방했습니다!", GOLD)
        return
    if points < 5:
        play_sound("deny")
        message("영압 포인트가 부족합니다. 영압 수련이나 우라하라 상점을 이용하세요.", CRIMSON)
        return

    points -= 5
    boost = selected_boost
    if boost and inventory["boost"].get(boost, 0) > 0:
        inventory["boost"][boost] -= 1
    else:
        boost = 0
    tag = f" (확률업 +{boost}%p)" if boost else ""

    sw = active["sword"]
    old_color = sw["color"]
    success_rate, failure_rate, _ = get_rates(cur_lv, boost, sw["rarity"])
    roll = random.randint(1, 100)

    if roll <= success_rate:
        new_lv = cur_lv + 1
        active["level"] = new_lv
        sync_stage_display(new_lv)
        update()
        if new_lv == 1:
            message(f"시해 해방! {sw['shikai']}{tag}", CYAN)
            play_effect("shikai", "시해 해방", sw["shikai"], old_color)
        else:
            message(f"만해 해방! {sw['bankai']}{tag}", GOLD)
            play_effect("bankai", "만해 해방", sw["bankai"], old_color)
    elif roll <= success_rate + failure_rate:
        update()
        message(f"영압 역류! 강화에 실패했지만 단계는 유지됩니다.{tag}", CRIMSON)
        play_effect("failure", "영압 역류", "강화 실패 · 단계 유지", old_color)
    elif inventory["protect"] > 0:
        inventory["protect"] -= 1
        update()
        message(f"파괴 방지권 발동! [{sw['name']}] 소멸을 방어했습니다.{tag}", CYAN)
        play_effect("protect", "수호 발동", "파괴 방지권이 도신을 보호했습니다", old_color)
    else:
        destroyed_name = sw["name"]
        stored_swords.pop(active_idx)
        active_idx = (len(stored_swords) - 1) if stored_swords else None
        update()
        message(f"[{destroyed_name}] 도신 파괴! 보관함에서 소멸했습니다.{tag}", CRIMSON)
        play_effect("destroy", "도신 파쇄", f"{destroyed_name} 소멸", old_color)


training_busy = False

def training():
    global training_busy
    if training_busy:
        return
    training_busy = True
    training_btn.set_enabled(False)
    training_btn.set_texts("수련 중…", "영압을 모으는 중  0%")
    play_sound("training")
    started = [0]
    duration_ms = 5000

    def tick():
        global points, training_busy
        if not root.winfo_exists():
            training_busy = False
            return
        started[0] += 250
        pct = min(100, int(started[0] * 100 / duration_ms))
        training_btn.set_texts("수련 중…", f"영압 축적  {pct}%")
        if started[0] >= duration_ms:
            points += 5
            training_busy = False
            training_btn.set_enabled(True)
            training_btn.set_texts("✧ 수련", "[3] 5초 · +5 Pt")
            update()
            message("영압 수련 완료! 영압 포인트 +5", GOLD)
            play_effect("training", "수련 완료", "영압 포인트 +5 획득")
        else:
            root.after(250, tick)

    root.after(250, tick)


def sell_sword():
    global coins, active_idx
    active = get_active()
    if active is None:
        play_sound("deny")
        message("판매할 참백도가 장착되어 있지 않습니다!", CRIMSON)
        return

    sell_price = calc_sell_price(active)
    sold_name = active["sword"]["name"]
    old_color = active["sword"]["color"]

    coins += sell_price
    stored_swords.pop(active_idx)
    active_idx = (len(stored_swords) - 1) if stored_swords else None
    update()
    message(f"[{sold_name}] 판매 완료! +{sell_price:,} 코인 획득", GOLD)
    play_effect("sell", "환전 완료", f"+{sell_price:,} 코인 획득", old_color)


# ==========================================================
# 13. 참백도 도감 (전체 공개 · 등급순 · 보유 검 굵은 테두리)
# ==========================================================
collection_win = None


def show_collection():
    global collection_win
    if collection_win is not None and collection_win.winfo_exists():
        collection_win.lift()
        collection_win.focus_force()
        return
    play_sound("click")
    W, H = 820, 860
    win = tk.Toplevel(root)
    collection_win = win
    win.title("참백도 도감 · ZANPAKUTO ARCHIVE")
    win.configure(bg=BG)
    win.transient(root)
    win.minsize(700, 600)
    x = root.winfo_x() + max(0, (root.winfo_width() - W) // 2)
    y = root.winfo_y() + max(0, (root.winfo_height() - H) // 2)
    win.geometry(f"{W}x{H}+{x}+{max(0, y)}")

    held = {}
    for e in stored_swords:
        held.setdefault(e["sword"]["name"], []).append(["천타", "시해", "만해"][int(e["level"])])

    label(win, "斬魄刀  도감", 24, GOLD, BG).pack(pady=(14, 2))
    label(win, f"획득 기록  {len(collection)} / {len(SWORDS)}      ·      현재 보유  {len(stored_swords)}자루",
          13, WHITE, BG).pack(pady=(0, 2))
    label(win, "굵은 테두리 = 현재 보유 중   /   중간 테두리 = 획득 이력   /   얇은 테두리 = 미획득",
          10, "#c3c8de", BG, bold=False).pack(pady=(0, 8))

    bottom = tk.Frame(win, bg=BG)
    bottom.pack(side="bottom", fill="x")
    FancyButton(bottom, "닫기", "창 닫기", "#3a3f5c", "#525982",
                command=win.destroy, width=150, height=52).pack(pady=10)

    body = tk.Frame(win, bg=BG)
    body.pack(fill="both", expand=True)
    cv = tk.Canvas(body, bg=BG, highlightthickness=0)
    bar = tk.Scrollbar(body, orient="vertical", command=cv.yview)
    cv.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    cv.pack(side="left", fill="both", expand=True)
    inner = tk.Frame(cv, bg=BG)
    inner_id = cv.create_window((0, 0), window=inner, anchor="nw")
    inner.bind("<Configure>", lambda _e: cv.configure(scrollregion=cv.bbox("all")))
    cv.bind("<Configure>", lambda e: cv.itemconfigure(inner_id, width=e.width))

    def on_wheel(e):
        if e.num == 4:
            cv.yview_scroll(-2, "units")
        elif e.num == 5:
            cv.yview_scroll(2, "units")
        else:
            cv.yview_scroll(-1 if e.delta > 0 else 1, "units")
    win.bind("<MouseWheel>", on_wheel)
    win.bind("<Button-4>", on_wheel)
    win.bind("<Button-5>", on_wheel)

    ordered = sorted(SWORDS, key=lambda s: (RARITY_ORDER.index(s["rarity"]), -s["power"]))
    for rarity in RARITY_ORDER:
        group = [s for s in ordered if s["rarity"] == rarity]
        if not group:
            continue
        rc = RARITY_COLORS[rarity]
        got = sum(1 for s in group if s["name"] in collection)
        head = tk.Frame(inner, bg=BG)
        head.pack(fill="x", padx=16, pady=(14, 4))
        tk.Label(head, text=f" {rarity} ", font=("맑은 고딕", 12, "bold"), fg="#10121c", bg=rc).pack(side="left")
        label(head, f"{got} / {len(group)} 획득", 11, rc, BG).pack(side="left", padx=10)
        tk.Frame(head, bg=rc, height=2).pack(side="left", fill="x", expand=True, padx=8, pady=(8, 0))

        grid = tk.Frame(inner, bg=BG)
        grid.pack(fill="x", padx=12)
        grid.grid_columnconfigure(0, weight=1, uniform="col")
        grid.grid_columnconfigure(1, weight=1, uniform="col")

        for i, item in enumerate(group):
            is_held = item["name"] in held
            seen = item["name"] in collection
            if is_held:
                bg_c, bd_c, thick = "#1d2236", item["color"], 5
            elif seen:
                bg_c, bd_c, thick = CARD, "#7a819f", 2
            else:
                bg_c, bd_c, thick = "#0f111a", "#2a2f47", 1

            cell = tk.Frame(grid, bg=bg_c, highlightthickness=thick, highlightbackground=bd_c)
            cell.grid(row=i // 2, column=i % 2, sticky="nsew", padx=5, pady=5)

            r1 = tk.Frame(cell, bg=bg_c)
            r1.pack(fill="x", padx=12, pady=(9, 0))
            tk.Label(r1, text=item["name"], font=("맑은 고딕", 15, "bold"),
                     fg=item["color"] if (is_held or seen) else "#c9cee6", bg=bg_c).pack(side="left")
            if is_held:
                tk.Label(r1, text=" 보유 ", font=("맑은 고딕", 9, "bold"), fg="#10121c", bg=item["color"]).pack(side="right")
            elif seen:
                tk.Label(r1, text=" 획득 이력 ", font=("맑은 고딕", 9, "bold"), fg="#10121c", bg="#9aa1bf").pack(side="right")
            else:
                tk.Label(r1, text="미획득", font=("맑은 고딕", 9, "bold"), fg="#9aa1bf", bg=bg_c).pack(side="right")

            r2 = tk.Frame(cell, bg=bg_c)
            r2.pack(fill="x", padx=12, pady=(6, 0))
            tk.Label(r2, text="전투력", font=("맑은 고딕", 10, "bold"), fg="#b5bddb", bg=bg_c).pack(side="left", anchor="s", pady=(0, 3))
            tk.Label(r2, text=f"{item['power']}", font=("맑은 고딕", 24, "bold"),
                     fg=CYAN if (is_held or seen) else "#7fc4de", bg=bg_c).pack(side="left", padx=(8, 0))
            tk.Label(r2, text=f"만해 시 {item['power'] * 3}", font=("맑은 고딕", 10, "bold"),
                     fg=GOLD if (is_held or seen) else "#c4a85e", bg=bg_c).pack(side="right", anchor="s", pady=(0, 4))

            r3 = tk.Frame(cell, bg=bg_c)
            r3.pack(fill="x", padx=12, pady=(2, 0))
            tk.Label(r3, text="기준가", font=("맑은 고딕", 10, "bold"), fg="#b5bddb", bg=bg_c).pack(side="left")
            tk.Label(r3, text=f"◎ {item['price']:,}", font=("맑은 고딕", 13, "bold"),
                     fg=GOLD if (is_held or seen) else "#c4a85e", bg=bg_c).pack(side="left", padx=8)

            if is_held:
                state_txt = "보관 중 : " + ", ".join(held[item["name"]])
                state_col = "#7ee2a8"
            elif seen:
                state_txt = "현재 미보유 (소환 이력 있음)"
                state_col = "#c3c8de"
            else:
                state_txt = "아직 소환하지 못한 참백도"
                state_col = "#a4abc7"
            tk.Label(cell, text=state_txt, font=("맑은 고딕", 10, "bold"), fg=state_col, bg=bg_c).pack(anchor="w", padx=12, pady=(4, 10))

    tk.Frame(inner, bg=BG, height=8).pack()


def toggle_sound():
    global sound_on, bgm_on
    sound_on = not sound_on
    bgm_on = sound_on
    sound_btn.config(text="♪ SOUND ON" if sound_on else "♪ SOUND OFF", fg=GOLD if sound_on else MUTED)
    if sound_on:
        play_sound("click")
    else:
        stop_bgm()
        if winsound:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass


# ==========================================================
# 14. 우라하라 상점
# ==========================================================
WOOD = "#3a2418"
WOOD_ALT = "#33201a"
ROW_BG = "#141724"
LANTERN_RED = "#e63a2e"

shop_win = None
shop_msg = None
shop_widgets = {}


def draw_cells(c, cells, unit, ox=0, oy=0):
    for x, y, col in cells:
        c.create_rectangle(ox + x * unit, oy + y * unit, ox + (x + 1) * unit, oy + (y + 1) * unit,
                           fill=col, outline=col)


def icon_cells(item):
    kind, size, color = item["icon"], item["size"], item["color"]
    cells = []
    if kind == "crystal":
        radius = {1: 4, 2: 5, 3: 6}[size]
        for y in range(16):
            for x in range(16):
                d = abs(x - 7.5) + abs(y - 7.5)
                if d > radius:
                    continue
                if d == radius:
                    cells.append((x, y, "#2b6f9c"))
                elif d <= radius - 3:
                    cells.append((x, y, "#d8f4ff"))
                else:
                    cells.append((x, y, color))
        cells += [(6, 6, "#ffffff"), (5, 7, "#ffffff")]
        spark = [(2, 2), (1, 2), (3, 2), (2, 1), (2, 3)]
        if size >= 2:
            cells += [(x + 11, y + 1, "#ffffff") for x, y in spark]
        if size >= 3:
            cells += [(x, y + 11, "#bfeaff") for x, y in spark]
    elif kind == "talisman":
        for y in range(1, 15):
            for x in range(5, 11):
                edge = x in (5, 10) or y in (1, 14)
                cells.append((x, y, "#a89868" if edge else "#f1e7c6"))
        for x in range(6, 10):
            cells += [(x, 2, "#c8323f"), (x, 5, "#c8323f"), (x, 8, "#c8323f")]
        for y in range(3, 13):
            cells += [(7, y, "#c8323f"), (8, y, "#c8323f")]
        cells += [(6, 11, "#c8323f"), (9, 11, "#c8323f"), (6, 12, "#c8323f"), (9, 12, "#c8323f")]
        for y in range(4, 11, 2):
            cells += [(3, y, "#7fe3ff"), (12, y, "#7fe3ff")]
    elif kind == "ticket":
        dark = "#1b1d2c"
        for y in range(4, 12):
            for x in range(1, 15):
                edge = x in (1, 14) or y in (4, 11)
                cells.append((x, y, "#7a5a1e" if edge else color))
        cells += [(1, 7, dark), (1, 8, dark), (14, 7, dark), (14, 8, dark)]
        star = [(7, 6), (8, 6), (6, 7), (7, 7), (8, 7), (9, 7),
                (6, 8), (7, 8), (8, 8), (9, 8), (7, 9), (8, 9)]
        cells += [(x, y, "#ffffff") for x, y in star]
        for px_ in {1: [7], 2: [6, 8], 3: [5, 7, 9]}[size]:
            cells.append((px_ + 1, 10, "#fff3b0"))
        cells += [(3, 6, "#fff3b0"), (12, 6, "#fff3b0"), (3, 9, "#fff3b0"), (12, 9, "#fff3b0")]
    elif kind == "awaken":
        for k in range(9):
            cells += [(4 + k, 11 - k, "#f2f3fa"), (5 + k, 11 - k, "#cfd3ea")]
        cells += [(13, 3, "#ffffff"), (14, 2, "#fff3b0")]
        cells += [(1, 10, "#e5c58a"), (2, 11, "#e5c58a"), (3, 12, "#e5c58a"),
                  (4, 13, "#e5c58a"), (5, 14, "#e5c58a")]
        cells += [(2, 13, "#6b3a1e"), (1, 14, "#6b3a1e")]
        cells += [(10, 12, color), (12, 10, color), (13, 6, "#ff4a16"), (6, 3, "#ff4a16"),
                  (11, 11, "#ffcf55"), (7, 5, "#ffcf55"), (14, 8, color), (8, 1, color)]
    return cells


def draw_shop_header(win, width, height):
    c = tk.Canvas(win, width=width, height=height, bg=WOOD, highlightthickness=0)
    rng = random.Random(7)
    for i, y in enumerate(range(0, height, 18)):
        c.create_rectangle(0, y, width, y + 18, fill=WOOD if i % 2 == 0 else WOOD_ALT, outline="#1c100a")
        for _ in range(7):
            gx = rng.randint(0, width - 60)
            c.create_line(gx, y + rng.randint(4, 14), gx + rng.randint(25, 70), y + rng.randint(4, 14),
                          fill="#4a2f1f")
    c.create_rectangle(0, 0, width, 22, fill="#1a1f2e", outline="")
    for x in range(-13, width, 26):
        c.create_polygon(x, 22, x + 26, 22, x + 13, 36, fill="#232a3d", outline="#0e1119")
    c.create_rectangle(0, 20, width, 24, fill="#0e1119", outline="")

    cx = width // 2
    for dx in (-130, 130):
        c.create_line(cx + dx, 30, cx + dx, 56, fill="#c9a24a", width=3)
    c.create_rectangle(cx - 172, 54, cx + 172, 122, fill="#2a170e", outline="")
    c.create_rectangle(cx - 168, 50, cx + 168, 116, fill="#d9bf86", outline="#5a3a25", width=5)
    c.create_rectangle(cx - 158, 59, cx + 158, 107, outline="#b79a5c", width=2)
    for nx, ny in ((cx - 160, 56), (cx + 160, 56), (cx - 160, 110), (cx + 160, 110)):
        c.create_oval(nx - 3, ny - 3, nx + 3, ny + 3, fill="#3a2418", outline="")
    c.create_text(cx + 2, 85, text="浦原商店", fill="#8a6a35", font=("맑은 고딕", 34, "bold"))
    c.create_text(cx, 83, text="浦原商店", fill="#1a0f0a", font=("맑은 고딕", 34, "bold"))
    c.create_text(cx, 134, text="U R A H A R A   S H O P", fill=GOLD, font=("Arial", 9, "bold"))

    hat = []
    for y, hw in enumerate((3, 5, 6, 7, 7, 7)):
        for x in range(10 - hw, 10 + hw):
            hat.append((x, y, "#2f7d4f" if (x // 2) % 2 == 0 else "#f3f3e6"))
    hat += [(x, 5, "#1f2b24") for x in range(3, 17)]
    hat += [(x, 6, "#2f7d4f") for x in range(0, 20)] + [(x, 7, "#1f5a38") for x in range(1, 19)]
    draw_cells(c, hat, 6, 70, 80)
    c.create_oval(76, 130, 184, 140, fill="#1c100a", outline="", stipple="gray50")

    glows = []
    for lx, ch in ((60, "商"), (width - 60, "店")):
        glows.append(c.create_oval(lx - 34, 62, lx + 34, 134, fill="#ff7a3c", outline="", stipple="gray25"))
        c.create_line(lx, 30, lx, 52, fill="#c9a24a", width=2)
        c.create_rectangle(lx - 14, 50, lx + 14, 58, fill="#2a1a10", outline="#c9a24a")
        body = c.create_oval(lx - 22, 56, lx + 22, 128, fill=LANTERN_RED, outline="#7a1d16", width=2)
        for yy in (70, 82, 94, 106, 118):
            c.create_line(lx - 20 + abs(yy - 92) // 6, yy, lx + 20 - abs(yy - 92) // 6, yy, fill="#b02a20")
        c.create_text(lx, 92, text=ch, fill="#fff3b0", font=("맑은 고딕", 18, "bold"))
        c.create_rectangle(lx - 14, 126, lx + 14, 134, fill="#2a1a10", outline="#c9a24a")
        c.create_line(lx, 134, lx, 146, fill="#c9a24a", width=2)
        glows.append(body)

    petals = []
    for _ in range(22):
        x, y = rng.randint(0, width), rng.randint(36, height)
        size = rng.randint(3, 6)
        color = rng.choice(["#ff9ecb", "#ffc2dd", "#fff0f6", "#8beaff"])
        item = c.create_oval(x, y, x + size, y + size, fill=color, outline="")
        petals.append([item, rng.uniform(-0.8, -0.2), rng.uniform(0.4, 1.4)])

    state = {"t": 0}

    def tick():
        try:
            if not c.winfo_exists():
                return
            state["t"] += 1
            for p in petals:
                c.move(p[0], p[1] + 0.4 * math.sin(state["t"] / 9.0), p[2])
                x1, y1, x2, y2 = c.coords(p[0])
                if y1 > height:
                    c.move(p[0], 0, -(height - 36))
                if x2 < 0:
                    c.move(p[0], width, 0)
            if state["t"] % 6 == 0:
                shade = LANTERN_RED if (state["t"] // 6) % 2 == 0 else "#f04a3b"
                c.itemconfig(glows[1], fill=shade)
                c.itemconfig(glows[3], fill=shade)
            win.after(60, tick)
        except tk.TclError:
            pass

    tick()
    return c


def shop_message(text, color=GOLD):
    if shop_msg is not None:
        try:
            shop_msg.config(text=text, fg=color)
        except tk.TclError:
            pass


def refresh_shop():
    try:
        w = shop_widgets
        w["coins"].config(text=f"◎  {coins:,}")
        w["points"].config(text=f"영압 포인트  {points}")
        w["inv"].config(text=inventory_text())
        for item in SHOP_ITEMS:
            affordable = coins >= item["price"]
            w["btn_" + item["id"]].config(bg="#9e253b" if affordable else "#363a4f",
                                          fg="white" if affordable else "#8d93ad")
            kind, value = item["give"]
            if kind == "protect":
                w["own_" + item["id"]].config(text=f"보유 {inventory['protect']}장")
            elif kind == "boost":
                w["own_" + item["id"]].config(text=f"보유 {inventory['boost'][value]}장")
            elif kind == "awaken":
                w["own_" + item["id"]].config(text=f"보유 {inventory['awaken']}장")
    except (tk.TclError, KeyError):
        pass


def buy_item(item):
    global coins
    if coins < item["price"]:
        play_sound("deny")
        shop_message(f"코인이 부족합니다!   ({item['price'] - coins:,} 코인 부족)", CRIMSON)
        return
    coins -= item["price"]
    grant_item(item)
    play_sound("coin")
    shop_message(f"구매 완료!  {item['name'].replace('  ', ' ')}   (-{item['price']:,} 코인)", "#7ee2a8")
    refresh_top()
    message(f"상점 구매 : {item['name'].replace('  ', ' ')}", GOLD)
    coin_widget = shop_widgets.get("coins")
    if coin_widget is not None:
        coin_widget.config(fg="#ffffff")
        shop_win.after(160, lambda: coin_widget.winfo_exists() and coin_widget.config(fg=GOLD))


def open_shop():
    global shop_win, shop_msg
    if shop_win is not None and shop_win.winfo_exists():
        shop_win.lift()
        shop_win.focus_force()
        return
    play_sound("shop_open")
    W, H = 800, 880
    win = tk.Toplevel(root)
    shop_win = win
    win.title("浦原商店 - 우라하라 상점")
    win.configure(bg=BG)
    win.transient(root)
    win.minsize(W, 640)
    x = root.winfo_x() + max(0, (root.winfo_width() - W) // 2)
    y = root.winfo_y() + max(0, (root.winfo_height() - H) // 2)
    win.geometry(f"{W}x{H}+{x}+{max(0, y)}")

    draw_shop_header(win, W, 150).pack(fill="x")

    wallet = tk.Frame(win, bg="#121420", height=46)
    wallet.pack(fill="x")
    wallet.pack_propagate(False)
    shop_widgets["coins"] = label(wallet, "", 15, GOLD, "#121420")
    shop_widgets["coins"].pack(side="left", padx=18)
    shop_widgets["points"] = label(wallet, "", 11, CYAN, "#121420")
    shop_widgets["points"].pack(side="left", padx=10)
    shop_widgets["inv"] = label(wallet, "", 10, "#c8cde3", "#121420")
    shop_widgets["inv"].pack(side="right", padx=18)

    bottom = tk.Frame(win, bg=BG)
    bottom.pack(side="bottom", fill="x")
    shop_msg = label(bottom, "어서오세요~ 필요한 물건이 있으면 말씀하세요.", 11, GOLD, BG, height=2)
    shop_msg.pack(fill="x", padx=18, pady=(6, 0))
    make_btn(bottom, "닫기", lambda: (play_sound("click"), win.destroy()), "#3a3f5c", "#525982", width=14, height=2).pack(pady=(2, 12))

    body = tk.Frame(win, bg=BG)
    body.pack(fill="both", expand=True)
    lst = tk.Canvas(body, bg=BG, highlightthickness=0)
    bar = tk.Scrollbar(body, orient="vertical", command=lst.yview)
    lst.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    lst.pack(side="left", fill="both", expand=True)
    inner = tk.Frame(lst, bg=BG)
    inner_id = lst.create_window((0, 0), window=inner, anchor="nw")
    inner.bind("<Configure>", lambda _e: lst.configure(scrollregion=lst.bbox("all")))
    lst.bind("<Configure>", lambda e: lst.itemconfigure(inner_id, width=e.width))

    def on_wheel(e):
        if e.num == 4:
            lst.yview_scroll(-2, "units")
        elif e.num == 5:
            lst.yview_scroll(2, "units")
        else:
            lst.yview_scroll(-1 if e.delta > 0 else 1, "units")
    win.bind("<MouseWheel>", on_wheel)
    win.bind("<Button-4>", on_wheel)
    win.bind("<Button-5>", on_wheel)

    for cat, jp in SHOP_CATEGORIES:
        head = tk.Frame(inner, bg=BG)
        head.pack(fill="x", padx=16, pady=(12, 2))
        label(head, f"◆ {cat}", 12, GOLD, BG).pack(side="left")
        label(head, jp, 10, "#8a6a35", BG).pack(side="left", padx=8)
        tk.Frame(head, bg=BORDER, height=1).pack(side="left", fill="x", expand=True, padx=8, pady=(7, 0))

        for item in [i for i in SHOP_ITEMS if i["cat"] == cat]:
            row = tk.Frame(inner, bg=ROW_BG, highlightthickness=1, highlightbackground=BORDER)
            row.pack(fill="x", padx=16, pady=4)
            tk.Frame(row, bg=item["color"], width=5).pack(side="left", fill="y")

            icon = tk.Canvas(row, width=64, height=64, bg=ROW_BG, highlightthickness=0)
            icon.pack(side="left", padx=12, pady=10)
            icon.create_oval(6, 6, 58, 58, outline=item["color"], width=1, dash=(2, 4))
            draw_cells(icon, icon_cells(item), 4)

            info = tk.Frame(row, bg=ROW_BG)
            info.pack(side="left", fill="both", expand=True, pady=8)
            top = tk.Frame(info, bg=ROW_BG)
            top.pack(anchor="w")
            label(top, item["name"], 13, item["color"], ROW_BG).pack(side="left")
            label(top, item["jp"], 9, "#8a6a35", ROW_BG).pack(side="left", padx=8)
            if item.get("badge"):
                tk.Label(top, text=item["badge"], font=("맑은 고딕", 8, "bold"), fg="white", bg="#c0392b",
                         padx=5).pack(side="left", padx=4)
            label(info, item["desc"], 9, MUTED, ROW_BG, bold=False, justify="left",
                  wraplength=360).pack(anchor="w", pady=(3, 0))

            right = tk.Frame(row, bg=ROW_BG)
            right.pack(side="right", padx=14, pady=8)
            label(right, f"◎ {item['price']:,}", 14, GOLD, ROW_BG).pack(anchor="e")
            own = label(right, "", 9, MUTED, ROW_BG, bold=False)
            own.pack(anchor="e", pady=(0, 3))
            btn = tk.Button(right, text="구매", command=lambda it=item: buy_item(it),
                            font=("맑은 고딕", 11, "bold"), bg="#9e253b", fg="white",
                            activebackground="#525c87", activeforeground="white",
                            relief="flat", bd=0, width=10, height=1, cursor="hand2")
            btn.pack(anchor="e")
            shop_widgets["own_" + item["id"]] = own
            shop_widgets["btn_" + item["id"]] = btn

    tk.Frame(inner, bg=BG, height=10).pack()
    refresh_shop()


# ==========================================================
# 15. 레이드 : 우르키오라 시퍼 (연출형 · 총 전투력 판정)
# ==========================================================
RW, RH = 700, 400
BX, BY = 540, 235
RAID_FRAMES = 230

raid_win = None
raid_widgets = {}
raid_state = {"busy": False}


def _ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def raid_title(rc, f, start, end, title, sub, band, accent, ghost, ghost_col):
    if not (start <= f < end):
        return
    sl = max(0, (start + 8 - f)) * 60
    rc.create_polygon(-20 + sl, 150, 720 + sl, 126, 720 + sl, 236, -20 + sl, 260,
                      fill=band, outline=accent, width=3)
    rc.create_text(350 + sl, 196, text=ghost, font=("맑은 고딕", 54, "bold"), fill=ghost_col)
    rc.create_text(354 + sl, 186, text=title, font=("맑은 고딕", 34, "bold"), fill=accent)
    rc.create_text(350 + sl, 182, text=title, font=("맑은 고딕", 34, "bold"), fill=WHITE)
    rc.create_text(350 + sl, 232, text=sub, font=("맑은 고딕", 12, "bold"), fill=GOLD)


def draw_raid_frame(rc, f, snap, result, my_p, boss_p):
    rc.delete("all")
    bg_col = "#030307" if f < 15 else ("#05050b" if f < 30 else "#06060d")
    rc.create_rectangle(0, 0, RW, RH, fill=bg_col, outline="")

    # 허공의 밤하늘 · 달 · 사구 (stipple 미사용으로 렌더링 부하 방지)
    rc.create_oval(300, 30, 400, 130, fill="#e8ecf8", outline="#9aa3c4", width=2)
    rc.create_oval(318, 52, 346, 80, fill="#cfd6ea", outline="")
    rc.create_oval(360, 84, 380, 104, fill="#cfd6ea", outline="")
    rc.create_polygon(0, 400, 0, 300, 120, 270, 260, 305, 420, 272, 560, 300, 700, 268, 700, 400,
                      fill="#12121c", outline="")
    rc.create_polygon(0, 400, 0, 335, 180, 318, 360, 345, 540, 322, 700, 340, 700, 400,
                      fill="#0c0c14", outline="")
    for i in range(18):
        x = (i * 53 + f * (2 + i % 4)) % RW
        y = 250 + (i * 37) % 130
        rc.create_oval(x, y, x + 2, y + 2, fill="#4a4a66", outline="")

    if f < 45:
        txt = "虛圈  ·  HUECO MUNDO"
        n = min(len(txt), int(f * 0.5))
        if n > 0:
            rc.create_text(350, 205, text=txt[:n], fill="#c9d1f0", font=("맑은 고딕", 24, "bold"))

    # 판정용 게이지 위치
    total = my_p + boss_p
    base = my_p / float(total) if total else 0.5
    final = 0.94 if result else 0.06
    if f < 130:
        pos = base + 0.015 * math.sin(f / 4.0)
    else:
        t = _ease((f - 130) / 45.0)
        pos = base + (final - base) * t + 0.02 * math.sin(f * 0.9) * (1 - t)
    pos = max(0.03, min(0.97, pos))

    # 아군 참백도 (보관함 전체)
    if f >= 15:
        for i, (col, lv, pw) in enumerate(snap):
            x = 60 + i * 50
            h = 70 + lv * 24
            vis = _ease((f - 15 - i * 3) / 8.0)
            if vis <= 0:
                continue
            hh = h * vis
            edge = GOLD if lv == 2 else col
            bcol = col
            if f >= 180 and not result:
                bcol, edge = "#3a3d52", "#555b75"
            if f >= 30:
                rc.create_rectangle(x - 12, 330 - hh - 16, x + 12, 330, fill="", outline=edge, width=1)
            rc.create_polygon(x - 6, 330, x + 6, 330, x + 6, 330 - hh, x, 330 - hh - 14, x - 6, 330 - hh,
                              fill=bcol, outline=edge, width=2)
            rc.create_rectangle(x - 12, 326, x + 12, 332, fill="#d9b45b", outline="")
            rc.create_text(x, 346, text=f"+{pw}", fill=GOLD if lv == 2 else CYAN,
                           font=("맑은 고딕", 9, "bold"))

    # 전투력 카운터
    if f >= 30:
        val = int(my_p * _ease((f - 30) / 30.0))
        rc.create_text(22, 20, anchor="w", text="아군 총 전투력", fill="#9fb3ff", font=("맑은 고딕", 10, "bold"))
        rc.create_text(22, 48, anchor="w", text=f"{val:,}", fill=GOLD, font=("맑은 고딕", 26, "bold"))
    if f >= 65:
        bval = int(boss_p * _ease((f - 65) / 25.0))
        rc.create_text(678, 20, anchor="e", text="우르키오라 영압", fill="#8fe8b0", font=("맑은 고딕", 10, "bold"))
        rc.create_text(678, 48, anchor="e", text=f"{bval:,}", fill="#6df0a2", font=("맑은 고딕", 26, "bold"))

    # 보스의 영압 & 실루엣
    if f >= 65 and not (result and f >= 180):
        grow = _ease((f - 65) / 30.0)
        rel = _ease((f - 95) / 25.0)
        r = 28 + 38 * grow + 54 * rel
        rc.create_oval(BX - r, BY - r * 1.25, BX + r, BY + r * 1.25, fill="#07140e", outline="#3ddc84", width=2)
        rc.create_oval(BX - r * 0.6, BY - r * 0.75, BX + r * 0.6, BY + r * 0.75,
                       fill="#0b2418", outline="#8fffc0", width=1, dash=(4, 4))
        reveal = _ease((f - 75) / 30.0)
        bx, by = BX, BY + 8
        body = "#10251d" if f < 130 else "#173d2b"
        wing = "#0a1713"
        spread = 1.0 + 0.16 * math.sin(f * 0.22)
        rc.create_polygon(bx - 18, by - 24, bx - 92 * spread, by - 92, bx - 68 * spread, by + 48,
                          bx - 24, by + 70, fill=wing, outline="#3ddc84", width=2)
        rc.create_polygon(bx + 18, by - 24, bx + 92 * spread, by - 92, bx + 68 * spread, by + 48,
                          bx + 24, by + 70, fill=wing, outline="#3ddc84", width=2)
        rc.create_polygon(bx - 24, by - 40, bx + 24, by - 40, bx + 34, by + 62,
                          bx, by + 82, bx - 34, by + 62, fill=body, outline="#8fffc0", width=2)
        rc.create_oval(bx - 28, by - 94, bx + 28, by - 38, fill="#dce8df", outline="#8fffc0", width=2)
        rc.create_polygon(bx - 20, by - 82, bx - 48, by - 126 * reveal, bx - 8, by - 94,
                          fill="#dce8df", outline="#8fffc0", width=2)
        rc.create_polygon(bx + 20, by - 82, bx + 48, by - 126 * reveal, bx + 8, by - 94,
                          fill="#dce8df", outline="#8fffc0", width=2)
        rc.create_oval(bx - 17, by - 68, bx - 7, by - 61, fill="#24e68a", outline="")
        rc.create_oval(bx + 7, by - 68, bx + 17, by - 61, fill="#24e68a", outline="")

    if f >= 65:
        rc.create_text(690, 362, anchor="e", text=f"{RAID_BOSS['title']}  ·  {RAID_BOSS['name']}",
                       fill="#8fe8b0", font=("맑은 고딕", 10, "bold"))

    # 대치 게이지
    if f >= 65:
        gx = 20 + 660 * pos
        rc.create_rectangle(20, 384, 680, 396, fill="#1b1e2e", outline="#3a3f5c")
        rc.create_rectangle(20, 384, gx, 396, fill=CYAN, outline="")
        rc.create_rectangle(gx, 384, 680, 396, fill="#3ddc84", outline="")
        rc.create_rectangle(gx - 2, 380, gx + 2, 400, fill=WHITE, outline="")

    # 해방 연출 (95~130)
    if 105 <= f < 130:
        k = f - 105
        orb = 6 + k * 1.4
        rc.create_oval(BX - 40 - orb, BY - orb, BX - 40 + orb, BY + orb, fill="#3ddc84", outline="#d6ffe8", width=3)
    raid_title(rc, f, 98, 128, "解放 · RESURRECCIÓN", "봉인을 풀고 진정한 모습을 드러낸다",
               "#06160e", "#3ddc84", "解放", "#10321f")

    # 정면 충돌 (130~180)
    if 130 <= f < 180:
        thick = 24 + 8 * math.sin(f * 1.3)
        mx = RW * pos
        if mx > 260:
            rc.create_polygon(250, 235 - thick * 0.5, mx, 235 - thick, mx, 235 + thick, 250, 235 + thick * 0.5,
                              fill="#ffe08a", outline=WHITE, width=2)
        if mx < RW - 130:
            rc.create_polygon(RW - 120, 235 - thick * 0.5, mx, 235 - thick, mx, 235 + thick,
                              RW - 120, 235 + thick * 0.5, fill="#2fe08a", outline="#c6ffe0", width=2)
        rc.create_oval(mx - 28, 235 - 28, mx + 28, 235 + 28, fill=WHITE, outline="#ffe08a", width=2)

    # 결과 (180~)
    if f >= 180:
        k = f - 180
        if result:
            for i in range(40):
                ox = BX + ((i * 37) % 90) - 45
                oy = BY + ((i * 53) % 130) - 65
                x = ox - k * (0.6 + (i % 5) * 0.3)
                y = oy + k * (0.2 + (i % 4) * 0.3)
                sz = max(1, 4 - k / 20.0)
                rc.create_oval(x - sz, y - sz, x + sz, y + sz,
                               fill="#7a8a80" if i % 2 else "#cfd8d2", outline="")
            raid_title(rc, f, 188, RAID_FRAMES + 5, "VICTORY", f"{RAID_BOSS['name']} 격파",
                       "#1b1608", GOLD, "勝利", "#3a2f10")
        else:
            raid_title(rc, f, 188, RAID_FRAMES + 5, "DEFEAT", "영압의 격차에 밀려 패배",
                       "#2a0a12", "#ff3b5c", "敗北", "#4a1020")

    # 화면 흔들림
    if 130 <= f < 160 or 180 <= f < 186:
        rc.move("all", random.randint(-5, 5), random.randint(-4, 4))


def refresh_raid_info():
    try:
        w = raid_widgets
        my = calc_total_power()
        w["my"].config(text=f"현재 총 전투력   {my:,}")
        w["status"].config(text="도전 제한 없음  ·  승패는 전투력 차이에 따라 결정", fg="#8fe8b0")
        reward = RAID_BOSS["repeat_reward"] if raid_cleared else RAID_BOSS["first_reward"]
        pts = RAID_BOSS["repeat_points"] if raid_cleared else RAID_BOSS["first_points"]
        w["reward"].config(text=f"승리 보상   ◎ {reward:,} 코인  ·  ⚡ 영압 +{pts}  ·  티켓 드롭 {int(RAID_BOSS['ticket_chance']*100)}%")
        w["start"].set_texts("☠ 우르키오라 레이드", "전투 시작 · 도전 제한 없음")
    except (tk.TclError, KeyError):
        pass


def start_raid():
    if raid_state["busy"]:
        return
    my_p = calc_total_power()
    boss_p = RAID_BOSS["power"]
    w = raid_widgets
    if my_p <= 0:
        play_sound("deny")
        w["caption"].config(text="보관함에 참백도가 없습니다. 먼저 참백도를 소환하세요.", fg="#ff6b81")
        return

    snap = [(e["sword"]["color"], int(e["level"]), calc_item_power(e)) for e in stored_swords]
    result = my_p >= boss_p
    rc = w["canvas"]
    win = raid_win
    raid_state["busy"] = True
    w["start"].set_enabled(False)
    w["close"].set_enabled(False)

    def caption(text, col=WHITE):
        if w["caption"].winfo_exists():
            w["caption"].config(text=text, fg=col)

    applied = [False]
    preview_reward = RAID_BOSS["repeat_reward"] if raid_cleared else RAID_BOSS["first_reward"]

    def apply_result():
        global coins, points, raid_cleared, active_idx
        if applied[0]:
            return 0
        applied[0] = True
        if result:
            first = not raid_cleared
            reward = RAID_BOSS["first_reward"] if first else RAID_BOSS["repeat_reward"]
            point_reward = RAID_BOSS["first_points"] if first else RAID_BOSS["repeat_points"]
            raid_cleared = True
            coins += reward
            points += point_reward
            ticket_text = ""
            if random.random() < RAID_BOSS["ticket_chance"]:
                ticket_kind = random.choice(("protect", "boost10", "boost20", "boost30", "awaken"))
                if ticket_kind == "protect":
                    inventory["protect"] += 1
                    ticket_text = " · 파괴 방지권 1장"
                elif ticket_kind == "awaken":
                    inventory["awaken"] += 1
                    ticket_text = " · 영압 각성권 1장"
                else:
                    pct = int(ticket_kind.replace("boost", ""))
                    inventory["boost"][pct] += 1
                    ticket_text = f" · 성공확률업권 +{pct}%p 1장"
            message(f"레이드 승리! +{reward:,} 코인 · 영압 +{point_reward}{ticket_text}", GOLD)
            return reward

        loss_count = min(len(stored_swords), random.randint(2, 3))
        if loss_count:
            destroyed = random.sample(range(len(stored_swords)), loss_count)
            names = [stored_swords[i]["sword"]["name"] for i in destroyed]
            for i in sorted(destroyed, reverse=True):
                stored_swords.pop(i)
            active_idx = min(active_idx if active_idx is not None else 0, len(stored_swords) - 1) if stored_swords else None
            message(f"레이드 패배… 참백도 {loss_count}자루 파괴: {', '.join(names)}", CRIMSON)
        else:
            message("레이드 패배… 참백도를 잃었습니다.", CRIMSON)
        return 0

    frame = [0]

    def finish():
        apply_result()
        raid_state["busy"] = False
        try:
            if raid_win is not None and raid_win.winfo_exists():
                w["start"].set_enabled(True)
                w["close"].set_enabled(True)
                refresh_raid_info()
        except Exception:
            pass
        try:
            update()
        except Exception:
            pass

    def tick():
        try:
            if not rc.winfo_exists():
                apply_result()
                raid_state["busy"] = False
                root.after_idle(update)
                return
            f = frame[0]
            draw_raid_frame(rc, f, snap, result, my_p, boss_p)

            if f == 0:
                caption("허공(虛圈) — 달이 뜬 사막. 압도적인 영압이 앞을 가로막는다.", "#c9d1f0")
            elif f == 15:
                play_sound("shunpo")
            elif f == 30:
                caption(f"보관 중인 {len(snap)}자루의 참백도가 공명한다.  아군 총 전투력 {my_p:,}", CYAN)
                play_sound("shikai")
            elif f == 65:
                caption(f"{RAID_BOSS['title']}  {RAID_BOSS['name']}", "#8fe8b0")
                play_sound("shunpo")
            elif f == 95:
                caption("「…이 정도면 충분하겠군.」  우르키오라가 봉인을 푼다.", "#8fe8b0")
                play_sound("cero")
            elif f == 130:
                caption("녹색 영압포와 참백도의 힘이 정면으로 충돌한다!", WHITE)
                play_sound("clash")
            elif f == 180:
                if result:
                    caption(f"「…이건… 대체…」  우르키오라의 몸이 재가 되어 흩어진다.   (+{preview_reward:,} 코인)", GOLD)
                    play_sound("victory")
                else:
                    caption("「…이 정도인가.」  영압의 격차를 메우지 못했다.", "#ff6b81")
                    play_sound("failure")

            frame[0] += 1
            if f < RAID_FRAMES:
                root.after(33, tick)
            else:
                root.after(10, finish)
        except Exception:
            finish()

    tick()


def open_raid():
    global raid_win
    if raid_win is not None and raid_win.winfo_exists():
        raid_win.lift()
        raid_win.focus_force()
        return
    play_sound("shop_open")
    W, H = 740, 820
    win = tk.Toplevel(root)
    raid_win = win
    win.title("레이드 · 허공(虛圈) 원정")
    win.configure(bg=BG)
    win.transient(root)
    win.resizable(False, False)
    x = root.winfo_x() + max(0, (root.winfo_width() - W) // 2)
    y = root.winfo_y() + max(0, (root.winfo_height() - H) // 2)
    win.geometry(f"{W}x{H}+{x}+{max(0, y)}")

    def close():
        if raid_state["busy"]:
            return
        play_sound("click")
        win.destroy()

    win.protocol("WM_DELETE_WINDOW", close)

    label(win, "RAID  ·  虛圈 遠征", 18, "#6df0a2", BG).pack(pady=(14, 0))
    label(win, f"{RAID_BOSS['title']}  {RAID_BOSS['name']}", 14, WHITE, BG).pack(pady=(2, 8))

    info = tk.Frame(win, bg=CARD, highlightthickness=1, highlightbackground="#2f7d57")
    info.pack(fill="x", padx=20, pady=(0, 8))
    raid_widgets["need"] = label(info, "보스 영압   1???", 13, GOLD, CARD)
    raid_widgets["need"].pack(anchor="w", padx=14, pady=(8, 2))
    raid_widgets["my"] = label(info, "", 12, CYAN, CARD)
    raid_widgets["my"].pack(anchor="w", padx=14, pady=2)
    raid_widgets["status"] = label(info, "", 12, WHITE, CARD)
    raid_widgets["status"].pack(anchor="w", padx=14, pady=2)
    raid_widgets["reward"] = label(info, "", 11, "#e6d59e", CARD)
    raid_widgets["reward"].pack(anchor="w", padx=14, pady=(2, 8))

    rc = tk.Canvas(win, width=RW, height=RH, bg="#06060d", highlightthickness=2, highlightbackground="#2f7d57")
    rc.pack(padx=18, pady=4)
    raid_widgets["canvas"] = rc
    idle_snap = [(e["sword"]["color"], int(e["level"]), calc_item_power(e)) for e in stored_swords]
    draw_raid_frame(rc, 40, idle_snap, True, 0, RAID_BOSS["power"])
    rc.create_text(350, 150, text="READY", fill="#6df0a2", font=("Arial", 30, "bold"))

    raid_widgets["caption"] = label(win, "도전 개시를 누르면 레이드가 시작됩니다.  (연출 중에는 창을 닫을 수 없습니다)",
                                    11, "#c9d1f0", BG, wraplength=680, height=2)
    raid_widgets["caption"].pack(fill="x", padx=20, pady=(6, 0))

    btns = tk.Frame(win, bg=BG)
    btns.pack(pady=(4, 10))
    raid_widgets["start"] = FancyButton(btns, "☠ 우르키오라 레이드", "전투 시작 · 도전 제한 없음",
                                        "#1b5e44", "#2fae78", command=start_raid, width=250, height=60)
    raid_widgets["start"].grid(row=0, column=0, padx=8)
    raid_widgets["close"] = FancyButton(btns, "닫기", "창 닫기", "#3a3f5c", "#525982",
                                        command=close, width=150, height=60)
    raid_widgets["close"].grid(row=0, column=1, padx=8)
    refresh_raid_info()


# ==========================================================
# 16. 버튼 연결 · 단축키 · 시작
# ==========================================================
obtain_btn.configure(command=obtain)
upgrade_btn.configure(command=upgrade)
training_btn.configure(command=training)
sell_btn.configure(command=sell_sword)
collection_btn.configure(command=show_collection)
shop_btn.configure(command=open_shop)
raid_btn.configure(command=open_raid)

for _key, _fn in (("1", obtain), ("2", upgrade), ("3", training), ("4", sell_sword),
                  ("5", show_collection), ("6", open_shop), ("7", open_raid)):
    root.bind(_key, lambda _e, fn=_fn: fn())

update()
root.after(120, update)
root.mainloop()

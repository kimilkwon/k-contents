"""롤 클라이언트가 게임 중 내 PC에서 제공하는 공식 실시간 데이터(Live Client Data API)를 읽는다."""

from __future__ import annotations

import json
from pathlib import Path

import requests
import urllib3

URL = "https://127.0.0.1:2999/liveclientdata/allgamedata"

# 즉시 훈수를 부르는 이벤트. 모두 게임 안에서 전체 공지로 뜨는 것들이다.
GLOBAL_EVENTS = {
    "DragonKill": "용 처치",
    "HeraldKill": "전령 처치",
    "BaronKill": "바론 처치",
    "TurretKilled": "포탑 파괴",
    "InhibKilled": "억제기 파괴",
    "Ace": "에이스",
}


class LiveClient:
    def __init__(self, cert_path: str | None = None, mock_file: str | None = None):
        self.mock_file = mock_file
        # 롤 클라이언트는 자체 서명 인증서를 쓴다. Riot 루트 인증서(riotgames.pem)를
        # 내려받아 --riot-cert 로 넘기면 검증하고, 없으면 내 PC(127.0.0.1) 연결에 한해 검증을 생략한다.
        self.verify: str | bool = cert_path or False
        if not cert_path:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    def fetch(self) -> dict | None:
        """게임 중이면 전체 데이터, 아니면 None."""
        if self.mock_file:
            return json.loads(Path(self.mock_file).read_text(encoding="utf-8"))
        try:
            r = requests.get(URL, verify=self.verify, timeout=2)
        except requests.RequestException:
            return None
        if r.status_code != 200:
            return None
        data = r.json()
        return data if "activePlayer" in data else None


def _names(player: dict) -> set[str]:
    keys = ("riotId", "riotIdGameName", "summonerName")
    return {player[k] for k in keys if player.get(k)}


def my_names(data: dict) -> set[str]:
    names = _names(data.get("activePlayer", {}))
    for p in data.get("allPlayers", []):
        if _names(p) & names:
            names |= _names(p)
    # "이름#태그" 형태면 이름만도 추가한다. 이벤트에는 이름만 나온다.
    return names | {n.split("#")[0] for n in names}


def find_me(data: dict) -> dict | None:
    names = my_names(data)
    for p in data.get("allPlayers", []):
        if _names(p) & names:
            return p
    return None


def new_events(data: dict, last_event_id: int) -> list[dict]:
    events = data.get("events", {}).get("Events", [])
    return [e for e in events if e.get("EventID", -1) > last_event_id]


def describe_event(event: dict, names: set[str]) -> str | None:
    """훈수를 바로 불러야 하는 이벤트면 한국어 설명, 아니면 None."""
    name = event.get("EventName")
    if name == "ChampionKill":
        if event.get("VictimName") in names:
            return f"내가 {event.get('KillerName')}에게 죽음"
        if event.get("KillerName") in names:
            return f"내가 {event.get('VictimName')} 처치"
        if names & set(event.get("Assisters", [])):
            return f"{event.get('VictimName')} 처치에 어시스트"
        return None
    if name in GLOBAL_EVENTS:
        who = event.get("KillerName", "")
        return f"{GLOBAL_EVENTS[name]} ({who})" if who else GLOBAL_EVENTS[name]
    return None


def _player_line(p: dict) -> str:
    s = p.get("scores", {})
    items = ", ".join(i.get("displayName", "?") for i in p.get("items", [])) or "없음"
    dead = f" [사망, 부활 {p.get('respawnTimer', 0):.0f}초]" if p.get("isDead") else ""
    return (
        f"- {p.get('championName')} {p.get('position') or ''} 레벨{p.get('level')} "
        f"{s.get('kills', 0)}/{s.get('deaths', 0)}/{s.get('assists', 0)} "
        f"CS{s.get('creepScore', 0)}{dead} | {items}"
    )


def summarize(data: dict) -> str:
    """AI에게 넘길 상태 요약. 탭 점수판과 내 화면에서 볼 수 있는 정보만 담는다."""
    game = data.get("gameData", {})
    active = data.get("activePlayer", {})
    stats = active.get("championStats", {})
    me = find_me(data) or {}
    t = int(game.get("gameTime", 0))

    hp, max_hp = stats.get("currentHealth", 0), stats.get("maxHealth", 0) or 1
    lines = [
        f"게임 시간: {t // 60}분 {t % 60}초 ({game.get('gameMode', '?')})",
        f"나: {me.get('championName', '?')} 레벨{active.get('level', '?')}, "
        f"체력 {hp / max_hp:.0%}, 보유 골드 {active.get('currentGold', 0):.0f}",
    ]
    my_team = me.get("team")
    allies = [p for p in data.get("allPlayers", []) if p.get("team") == my_team]
    enemies = [p for p in data.get("allPlayers", []) if p.get("team") != my_team]
    lines.append("우리 팀:")
    lines += [_player_line(p) + (" <- 나" if p is me else "") for p in allies]
    lines.append("상대 팀:")
    lines += [_player_line(p) for p in enemies]
    return "\n".join(lines)

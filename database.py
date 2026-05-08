import json
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from sqlmodel import SQLModel, Session, create_engine, select

from models import Roster, Stats

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "mens_basketball.db"
ROSTER_SNIPPET_PATH = BASE_DIR / "snippet.html"
ROSTER_URL = "https://hurstathletics.com/sports/mens-basketball/roster"
STATS_URL = "https://hurstathletics.com/sports/mens-basketball/stats"

engine = create_engine(f"sqlite:///{DB_PATH}")


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    return " ".join(value.split()).strip()


def normalize_header(value: str) -> str:
    cleaned = value.lower().strip()
    allowed = "abcdefghijklmnopqrstuvwxyz0123456789%"
    return "".join(ch for ch in cleaned if ch in allowed)


def extract_player_rows_from_snippet(snippet_html: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(snippet_html, "html.parser")
    players: list[dict[str, str]] = []

    containers = soup.select("div.sidearm-roster-player-container")
    for container in containers:
        name_tag = container.select_one(".sidearm-roster-player-name h3 a") or container.select_one(".sidearm-roster-player-name a")
        name = normalize_text(name_tag.get_text(strip=True) if name_tag else "")

        number_tag = container.select_one(".sidearm-roster-player-jersey-number")
        number = normalize_text(number_tag.get_text(strip=True) if number_tag else "")

        academic = ""
        hometown = ""
        highschool = ""

        desktop_block = container.select_one(".sidearm-roster-player-other.hide-on-medium-down")
        if desktop_block:
            academic_tag = desktop_block.select_one(".sidearm-roster-player-academic-year")
            hometown_tag = desktop_block.select_one(".sidearm-roster-player-hometown")
            highschool_tag = desktop_block.select_one(".sidearm-roster-player-highschool")
            academic = normalize_text(academic_tag.get_text(strip=True) if academic_tag else "")
            hometown = normalize_text(hometown_tag.get_text(strip=True) if hometown_tag else "")
            highschool = normalize_text(highschool_tag.get_text(strip=True) if highschool_tag else "")

        if not academic:
            academic_tag = container.select_one(".sidearm-roster-player-academic-year")
            academic = normalize_text(academic_tag.get_text(strip=True) if academic_tag else "")
        if not hometown:
            hometown_tag = container.select_one(".sidearm-roster-player-hometown")
            hometown = normalize_text(hometown_tag.get_text(strip=True) if hometown_tag else "")
        if not highschool:
            highschool_tag = container.select_one(".sidearm-roster-player-highschool")
            highschool = normalize_text(highschool_tag.get_text(strip=True) if highschool_tag else "")

        if name:
            players.append(
                {
                    "name": name,
                    "number": number,
                    "academic_year": academic,
                    "hometown": hometown,
                    "highschool": highschool,
                }
            )

    return players


def dedupe_roster_players(players: list[dict[str, str]]) -> list[dict[str, str]]:
    unique: dict[str, dict[str, str]] = {}
    for player in players:
        key = normalize_text(player.get("name", "")).lower()
        if not key:
            continue
        unique[key] = player
    return list(unique.values())


def load_roster_players() -> list[dict[str, str]]:
    players: list[dict[str, str]] = []

    try:
        response = requests.get(ROSTER_URL, timeout=20)
        response.raise_for_status()
        players = extract_player_rows_from_snippet(response.text)
    except requests.RequestException:
        players = []

    # Fall back to local snippet if the website request fails or returns too few rows.
    if len(players) <= 1:
        snippet_html = ROSTER_SNIPPET_PATH.read_text(encoding="utf-8")
        snippet_players = extract_player_rows_from_snippet(snippet_html)
        players = dedupe_roster_players(players + snippet_players)

    return players


def map_stat_record(headers: list[str], row_values: list[str]) -> dict[str, str]:
    normalized_headers = [normalize_header(h) for h in headers]
    header_value_map = {normalized_headers[i]: row_values[i] for i in range(min(len(normalized_headers), len(row_values)))}

    player_name = ""
    for key in ("player", "name"):
        if key in header_value_map:
            player_name = header_value_map[key]
            break

    if not player_name and row_values:
        player_name = row_values[0]

    return {
        "player_name": normalize_text(player_name),
        "games_played": header_value_map.get("gp", ""),
        "games_started": header_value_map.get("gs", ""),
        "minutes": header_value_map.get("min", ""),
        "points": header_value_map.get("pts", ""),
        "rebounds": header_value_map.get("reb", header_value_map.get("trb", "")),
        "assists": header_value_map.get("ast", ""),
        "steals": header_value_map.get("stl", ""),
        "blocks": header_value_map.get("blk", ""),
        "field_goal_pct": header_value_map.get("fg%", ""),
        "three_point_pct": header_value_map.get("3pt%", ""),
        "free_throw_pct": header_value_map.get("ft%", ""),
        "raw_stats_json": json.dumps({headers[i]: row_values[i] for i in range(min(len(headers), len(row_values)))}, ensure_ascii=True),
    }


def extract_player_stats(stats_html: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(stats_html, "html.parser")
    stats: list[dict[str, str]] = []

    for table in soup.find_all("table"):
        header_cells = table.select("thead tr th")
        if not header_cells:
            header_cells = table.select("tr th")
        headers = [normalize_text(cell.get_text(" ", strip=True)) for cell in header_cells]
        if not headers:
            continue

        normalized_headers = [normalize_header(h) for h in headers]
        if "player" not in normalized_headers and "name" not in normalized_headers:
            continue

        body_rows = table.select("tbody tr")
        if not body_rows:
            body_rows = table.select("tr")

        for row in body_rows:
            value_cells = row.find_all("td")
            if not value_cells:
                continue

            row_values = [normalize_text(cell.get_text(" ", strip=True)) for cell in value_cells]
            stat_record = map_stat_record(headers, row_values)
            name = stat_record["player_name"]

            if not name:
                continue
            if normalize_header(name) in {"totals", "team"}:
                continue

            stats.append(stat_record)

        if stats:
            break

    return stats


def create_db_and_tables() -> dict[str, object]:
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)

    roster_players = load_roster_players()

    stats_data: list[dict[str, str]] = []
    stats_error = ""
    try:
        response = requests.get(STATS_URL, timeout=20)
        response.raise_for_status()
        stats_data = extract_player_stats(response.text)
    except requests.RequestException as exc:
        stats_error = str(exc)

    # If roster source is incomplete, backfill names from stats so all players are present.
    roster_name_keys = {normalize_text(p.get("name", "")).lower() for p in roster_players if p.get("name")}
    for stat in stats_data:
        stat_name = normalize_text(stat.get("player_name", ""))
        if stat_name and stat_name.lower() not in roster_name_keys:
            roster_players.append(
                {
                    "name": stat_name,
                    "number": "",
                    "academic_year": "",
                    "hometown": "",
                    "highschool": "",
                }
            )
            roster_name_keys.add(stat_name.lower())

    with Session(engine) as session:
        roster_lookup: dict[str, int] = {}
        for player in roster_players:
            row = Roster(
                name=player["name"],
                number=player["number"] or None,
                academic_class=player["academic_year"] or None,
                hometown=player["hometown"] or None,
                high_school=player["highschool"] or None,
            )
            session.add(row)

        session.commit()

        for person in session.exec(select(Roster)).all():
            if person.id is not None:
                roster_lookup[person.name] = person.id

        for stat in stats_data:
            row = Stats(
                roster_id=roster_lookup.get(stat["player_name"]),
                player_name=stat["player_name"],
                games_played=stat["games_played"] or None,
                games_started=stat["games_started"] or None,
                minutes=stat["minutes"] or None,
                points=stat["points"] or None,
                rebounds=stat["rebounds"] or None,
                assists=stat["assists"] or None,
                steals=stat["steals"] or None,
                blocks=stat["blocks"] or None,
                field_goal_pct=stat["field_goal_pct"] or None,
                three_point_pct=stat["three_point_pct"] or None,
                free_throw_pct=stat["free_throw_pct"] or None,
                raw_stats_json=stat["raw_stats_json"],
            )
            session.add(row)

        session.commit()

    return {
        "roster_count": len(roster_players),
        "stats_count": len(stats_data),
        "stats_error": stats_error,
    }

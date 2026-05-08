from fastapi import FastAPI
from sqlmodel import Session, select
from database import engine, create_db_and_tables
from models import Roster, Stats
from fastapi.staticfiles import StaticFiles


def initialize_database() -> dict[str, object]:
	return create_db_and_tables()


app = FastAPI(title="Hurst Men's Basketball API")


@app.on_event("startup")
def startup_event() -> None:
	create_db_and_tables()


@app.get("/api/roster")
def get_roster() -> dict[str, object]:
	with Session(engine) as session:
		rows = session.exec(select(Roster)).all()

	players = [
		{
			"name": row.name,
			"number": row.number,
			"academic_year": row.academic_class,
			"hometown": row.hometown,
			"highschool": row.high_school,
		}
		for row in rows
	]

	players.sort(key=lambda p: (int(p["number"]) if (p["number"] or "").isdigit() else 9999, p["name"]))
	return {"players": players, "count": len(players)}


@app.get("/api/stats")
def get_stats() -> dict[str, object]:
	with Session(engine) as session:
		rows = session.exec(select(Stats)).all()

	players = [
		{
			"player_name": row.player_name,
			"games_played": row.games_played,
			"games_started": row.games_started,
			"minutes": row.minutes,
			"points": row.points,
			"rebounds": row.rebounds,
			"assists": row.assists,
			"steals": row.steals,
			"blocks": row.blocks,
			"field_goal_pct": row.field_goal_pct,
			"three_point_pct": row.three_point_pct,
			"free_throw_pct": row.free_throw_pct,
		}
		for row in rows
	]

	players.sort(key=lambda p: p["player_name"])
	return {"players": players, "count": len(players)}


@app.post("/api/reload")
def reload_data() -> dict[str, object]:
	result = create_db_and_tables()
	if result["roster_count"] == 0:
		return {
			"ok": False,
			"message": "Roster table loaded 0 rows. Check snippet.html format.",
			**result,
		}
	return result


app.mount("/", StaticFiles(directory="static", html=True), name="static")

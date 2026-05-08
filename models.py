from typing import Optional

from sqlmodel import Field, SQLModel


class Roster(SQLModel, table=True):
    __tablename__ = "roster"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    number: Optional[str] = None
    academic_class: Optional[str] = None
    hometown: Optional[str] = None
    high_school: Optional[str] = None


class Stats(SQLModel, table=True):
    __tablename__ = "stats"

    id: Optional[int] = Field(default=None, primary_key=True)
    roster_id: Optional[int] = Field(default=None, foreign_key="roster.id")
    player_name: str
    games_played: Optional[str] = None
    games_started: Optional[str] = None
    minutes: Optional[str] = None
    points: Optional[str] = None
    rebounds: Optional[str] = None
    assists: Optional[str] = None
    steals: Optional[str] = None
    blocks: Optional[str] = None
    field_goal_pct: Optional[str] = None
    three_point_pct: Optional[str] = None
    free_throw_pct: Optional[str] = None
    raw_stats_json: Optional[str] = None

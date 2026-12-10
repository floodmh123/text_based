from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Game(Base):
    __tablename__ = "games"
    id: Mapped[int] = mapped_column(primary_key=True)
    player_name: Mapped[str]
    setting: Mapped[str]
    note: Mapped[str | None]
    owner_id: Mapped[str | None] = mapped_column(index=True)


class Turn(Base):
    __tablename__ = "turns"
    # TODO 2: game_id，既是外键又是主键之一
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"), primary_key=True)
    # TODO 3: turn_number，主键之一
    turn_number: Mapped[int] = mapped_column(primary_key=True)
    # TODO 4: action、narrative
    action: Mapped[str]
    narrative: Mapped[str | None]
    status: Mapped[str] = mapped_column(server_default="done", default="pending")


class LoreChunk(Base):
    __tablename__ = "lore_chunks"
    game_id: Mapped[int | None] = mapped_column(ForeignKey("games.id"), index=True)
    id: Mapped[int] = mapped_column(primary_key=True)
    content: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(Vector(1536))
    source: Mapped[str]

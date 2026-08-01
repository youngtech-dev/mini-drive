# ---------- IMPORTS ---------- #

from datetime import datetime, timezone
from typing import List, Optional

from nanoid import generate

from app.config import Config
from app.extensions import db

# ---------- FUNCTIONS ---------- #

def get_custom_nano_id() -> str:
    """Get a random Nano ID."""

    return generate(alphabet=Config.NANOID_ALPHABET, size=Config.NANOID_SIZE)

# ---------- USER TABLE ---------- #

class User(db.Model):
    __tablename__ = "users"

    id: db.Mapped[str] = db.mapped_column(db.String(12), primary_key=True, default=get_custom_nano_id)
    email: db.Mapped[str] = db.mapped_column(db.String(120), unique=True, nullable=False)
    password_hash: db.Mapped[str] = db.mapped_column(db.String(255), nullable=False)
    is_admin: db.Mapped[bool] = db.mapped_column(db.Boolean, nullable=False, default=False)

    # ----- relationships ----- #
    folders: db.Mapped[List["Folder"]] = db.relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    files: db.Mapped[List["File"]] = db.relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

# ---------- FOLDER TABLE ---------- #

class Folder(db.Model):
    __tablename__ = "folders"

    id: db.Mapped[str] = db.mapped_column(db.String(12), primary_key=True, default=get_custom_nano_id)
    foldername: db.Mapped[str] = db.mapped_column(db.String(255), nullable=False)
    is_root: db.Mapped[bool] = db.mapped_column(db.Boolean, default=False, nullable=False)

    # ----- user relationship ----- #
    user_id: db.Mapped[str] = db.mapped_column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user: db.Mapped["User"] = db.relationship(back_populates="folders")

    # ----- folder/subfolders self-relationship ----- #
    parent_id: db.Mapped[Optional[str]] = db.mapped_column(db.ForeignKey("folders.id", ondelete="CASCADE"))
    parent: db.Mapped[Optional["Folder"]] = db.relationship(back_populates="subfolders", remote_side=[id], foreign_keys=[parent_id])
    subfolders: db.Mapped[List["Folder"]] = db.relationship(
        back_populates="parent",
        cascade="all, delete-orphan",
        passive_deletes=True,
        single_parent=True,
        foreign_keys=[parent_id]
    )

    # ----- file relationship ----- #
    files: db.Mapped[List["File"]] = db.relationship(
        back_populates="folder",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

# ---------- FILE TABLE ---------- #

class File(db.Model):
    __tablename__ = "files"

    id: db.Mapped[str] = db.mapped_column(db.String(12), primary_key=True, default=get_custom_nano_id)
    filename: db.Mapped[str] = db.mapped_column(db.String(255), nullable=False)  # E.g., "my_resume"
    stored_name: db.Mapped[str] = db.mapped_column(db.String(255), unique=True,  nullable=False)  # E.g., "A1b2C3d4E5f6.pdf"
    extension: db.Mapped[str] = db.mapped_column(db.String(10), nullable=False) # E.g., "pdf"
    created_at: db.Mapped[datetime] = db.mapped_column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # ----- folder relationship ----- #
    folder_id: db.Mapped[Optional[str]] = db.mapped_column(db.ForeignKey("folders.id", ondelete="CASCADE"))
    folder: db.Mapped[Optional["Folder"]] = db.relationship(back_populates="files")

    # ----- user relationship ----- #
    user_id: db.Mapped[str] = db.mapped_column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user: db.Mapped["User"] = db.relationship(back_populates="files")

# ---------- TASKS TABLE ---------- #

class DeletionTask(db.Model):
    __tablename__ = "deletion_tasks"

    id: db.Mapped[int] = db.mapped_column(db.Integer, primary_key=True)
    file: db.Mapped[str] = db.mapped_column(db.String, nullable=True)
    status: db.Mapped[str] = db.mapped_column(db.String(20), default="pending")

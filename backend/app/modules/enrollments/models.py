from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UTCDateTime, utcnow
from app.modules.courses.models import Course
from app.modules.users.models import User


class Enrollment(Base):
    """One row per enrollment period. Unenrolling flips status; the row (and all academic data) stays."""

    __tablename__ = "enrollments"
    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE','UNENROLLED')", name="status_valid"),
        # DB-level guarantee: at most one ACTIVE enrollment per student+course
        Index(
            "uq_enrollments_one_active",
            "student_id",
            "course_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
            sqlite_where=text("status = 'ACTIVE'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="RESTRICT"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    enrolled_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    unenrolled_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    course: Mapped[Course] = relationship(lazy="joined")
    student: Mapped[User] = relationship(lazy="joined")

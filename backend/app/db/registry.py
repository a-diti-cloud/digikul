"""Import every model module so Base.metadata knows all tables (used by Alembic, seed and tests)."""
from app.db.base import Base  # noqa: F401
from app.modules.users import models as _users  # noqa: F401
from app.modules.courses import models as _courses  # noqa: F401
from app.modules.content import models as _content  # noqa: F401
from app.modules.enrollments import models as _enrollments  # noqa: F401
from app.modules.progress import models as _progress  # noqa: F401
from app.modules.assessments import models as _assessments  # noqa: F401
from app.modules.assignments import models as _assignments  # noqa: F401
from app.modules.notifications import models as _notifications  # noqa: F401
from app.modules.ai_assistant import models as _ai  # noqa: F401

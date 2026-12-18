"""Static, role-aware knowledge about how to use DigiKul. Contains no user data."""
import re

# (keywords, roles or None for everyone, answer)
GUIDE = [
    (("assignment", "assignments", "homework", "submit", "submission", "upload"), ("STUDENT",),
     "Open **My Learning**, pick your course, and go to the **Assignments** tab. Open an assignment to read the instructions and submit text, a file, or both (depending on what your instructor allows)."),
    (("quiz", "quizzes", "test", "attempt", "attempts", "retake"), ("STUDENT",),
     "In your course page, open the **Quizzes** tab and press **Start attempt**. Quizzes can have a time limit and a maximum number of attempts, and every attempt is saved."),
    (("progress", "resume", "continue", "complete", "completed", "pending"), ("STUDENT",),
     "Go to **My Learning** and press **Continue** on a course to resume where you stopped. Inside a lesson, use **Mark as complete** to update your progress."),
    (("grade", "grades", "marks", "score", "scores", "feedback", "result", "results"), ("STUDENT",),
     "Your quiz scores, assignment grades and instructor feedback are on the **Grades** page in the top menu."),
    (("enroll", "enrol", "join", "register for", "find course", "browse", "search", "courses"), ("STUDENT", "INSTRUCTOR"),
     "Use **Courses** in the top menu to search or filter by category, open a course, and press **Enroll**. Lessons marked *preview* can be opened without enrolling."),
    (("unenroll", "leave", "drop", "withdraw"), ("STUDENT", "INSTRUCTOR"),
     "Open **My Learning** and press **Unenroll** on the course. Your progress, quiz attempts and grades are kept if you enroll again later."),
    (("notification", "notifications", "bell", "deadline", "deadlines", "reminder"), None,
     "Click the **bell** icon (or **Notifications**) to see enrollment, announcement, deadline and grading updates, and mark them as read."),
    (("profile", "password", "account", "name", "bio"), None,
     "Open **Profile** from the menu to edit your name and bio or change your password."),
    (("create course", "new course", "publish", "draft", "archive"), ("INSTRUCTOR",),
     "Go to **Teach → New course**, fill in the details, then open the course and press **Publish**. You don't need admin approval. Archive it later from the same page."),
    (("module", "lesson", "lessons", "material", "video", "document", "preview", "content", "reorder"), ("INSTRUCTOR",),
     "In **Teach**, open your course and use the **Content** tab: add modules, add lessons, then add text, video links or document files. Tick *Preview* to let anyone see a lesson, and *Published* to make it visible."),
    (("create quiz", "quiz", "quizzes", "question", "questions"), ("INSTRUCTOR",),
     "In your course's **Quizzes** tab, build a quiz with multiple-choice, true/false or descriptive questions, set the time limit and attempt limit, then publish it."),
    (("grade", "grading", "review", "submissions", "feedback"), ("INSTRUCTOR",),
     "Open your course in **Teach**. The **Grading** tab lists quiz attempts waiting for manual review and assignment submissions you can score with feedback."),
    (("assignment", "assignments", "deadline"), ("INSTRUCTOR",),
     "In your course's **Assignments** tab, create an assignment, choose text, file or both, set the deadline and the resubmission policy."),
    (("session", "sessions", "live", "schedule", "meeting", "instructor-led", "zoom"), ("STUDENT", "INSTRUCTOR"),
     "Instructor-led courses have a **Sessions** tab with dates, times and the meeting link or location. Instructors add sessions from **Teach**."),
    (("announcement", "announce", "announcements"), None,
     "Course announcements live in the **Announcements** tab of a course. Instructors can post them from **Teach**, and enrolled students get a notification."),
    (("users", "user", "suspend", "reactivate", "category", "categories", "moderate", "statistics", "stats", "audit"), ("ADMIN",),
     "Open **Admin**: the tabs let you manage users (suspend or reactivate), course categories, moderate courses, view platform statistics and read the audit log."),
    (("assistant", "digi", "help", "what can you do"), None,
     "I can show you where things are in DigiKul and help you study from the course materials you have access to. Just ask!"),
]


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z\-]+", text.lower()))


def matches(roles: list[str], message: str, limit: int = 2) -> list[str]:
    low, toks = message.lower(), _tokens(message)
    scored = []
    for keys, allowed, answer in GUIDE:
        if allowed and not set(allowed) & set(roles):
            continue
        hits = sum(1 for k in keys if (k in low if " " in k else k in toks))
        if hits:
            scored.append((hits, answer))
    scored.sort(key=lambda x: -x[0])
    return [a for _, a in scored[:limit]]


def guide_for(roles: list[str]) -> str:
    return "\n".join(f"- {a}" for _, allowed, a in GUIDE if not allowed or set(allowed) & set(roles))

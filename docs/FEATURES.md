# DigiKul — feature-completion checklist

Legend: ✅ implemented (code written) · 🟡 partial · 🔑 needs external API key · ❌ not implemented.
**Nothing below has been executed by the author** (sandbox had no network/dependencies). “Implemented” means the code and a test exist; run `pytest` to confirm.

## Test execution report
| Check | Result |
|---|---|
| `pytest` suite (65 tests) | **Not executed** — dependencies could not be installed in the build sandbox |
| Python syntax compile of all files | Passed |
| Project-internal imports resolve / no circular imports | Passed (static check) |
| JavaScript `node --check` on all frontend files | Passed |

## Features
| Area | Status | Notes |
|---|---|---|
| A. Registration, login, logout, JWT, Argon2id | ✅ | logout revokes the token server-side |
| A. Profiles, change password | ✅ | |
| A. Roles, role + resource-level authorization, suspension | ✅ | multi-role users supported; suspension takes effect immediately |
| A. Password recovery (FR-01.4) | ❌ | needs email delivery; only “change password” exists |
| B. Course CRUD, DRAFT→PUBLISHED→ARCHIVED, search, category filter, instructor info | ✅ | no admin approval needed |
| C. Modules/lessons/materials (text, video link, document upload), reorder, preview flag, access rules | ✅ | module deletion blocked once learners have progress |
| C. Lesson deletion | 🟡 | lessons are unpublished, not deleted (protects history) |
| D. Enroll/unenroll/history, no duplicate active enrollment (DB partial unique index) | ✅ | history preserved, re-enroll keeps progress |
| E. Lesson completion, progress %, completed/pending, resume, history | ✅ | previews never count |
| F. Quizzes: MCQ, true/false, descriptive; time limit; max attempts; attempt history | ✅ | limit enforced in backend with row lock + unique constraint |
| F. Auto + manual grading, combined final score, feedback | ✅ | |
| F. Editing questions after creation / deleting quizzes | ❌ | by design (protects attempt history) |
| G. Assignments: text/file/both, deadlines, resubmission policy, history, grading, feedback | ✅ | late-submission policy included |
| G. File validation (extension whitelist, size, magic bytes) | ✅ | local storage |
| H. Quiz and assignment grades kept separate; student history; course summaries | ✅ | |
| I. Notifications: enrollment, announcements, new assignment, deadline, grading, quiz availability, feedback | ✅ | deadline reminders are generated on demand when notifications are fetched, not by a background job |
| J. Instructor-led: delivery modes, sessions, meeting links | ✅ | |
| K. Admin: users, suspend/reactivate, roles, categories, moderation, stats, audit log | ✅ | |
| L. AI navigation assistant (role-aware, history) | ✅ | works in demo mode (static guide) |
| L. AI educational assistant with permission-aware retrieval + references | 🟡 | keyword retrieval (no embeddings); only text materials and `.txt/.md` documents are searchable |
| L. Generated (LLM) answers, summaries, examples | 🔑 | need `AI_PROVIDER=openai_compatible` + key; demo mode is clearly labelled and never pretends |
| Mascot/branding, responsive UI, loading/empty/error states | ✅ | mascot used on landing, auth, empty/error states, assistant |
| API docs (OpenAPI), pagination on list endpoints | ✅ | `/api/docs` |
| Alembic migrations | 🟡 | baseline migration builds schema from model metadata; use `--autogenerate` for later changes |
| Rate limiting, email, built-in video, co-instructors, payments | ❌ | out of scope / deferred |

-- Students
CREATE TABLE IF NOT EXISTS students (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL,
    email     TEXT NOT NULL UNIQUE,
    created_at TEXT DEFAULT (datetime('now'))
);

-- Curricula
CREATE TABLE IF NOT EXISTS curricula (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    job_title           TEXT NOT NULL,
    job_description     TEXT NOT NULL,
    modules_json        TEXT NOT NULL DEFAULT '[]',
    required_skills_json TEXT NOT NULL DEFAULT '[]',
    created_at          TEXT DEFAULT (datetime('now'))
);

-- Enrollments
CREATE TABLE IF NOT EXISTS enrollments (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id           INTEGER NOT NULL REFERENCES students(id),
    curriculum_id        INTEGER NOT NULL REFERENCES curricula(id),
    current_module_index INTEGER NOT NULL DEFAULT 0,
    mastery_scores_json  TEXT NOT NULL DEFAULT '{}',
    job_readiness_score  REAL NOT NULL DEFAULT 0.0,
    enrolled_at          TEXT DEFAULT (datetime('now')),
    last_active_at       TEXT DEFAULT (datetime('now'))
);

-- Learning sessions
CREATE TABLE IF NOT EXISTS learning_sessions (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id             INTEGER NOT NULL REFERENCES students(id),
    enrollment_id          INTEGER NOT NULL REFERENCES enrollments(id),
    topic                  TEXT NOT NULL,
    module_index           INTEGER NOT NULL,
    started_at             TEXT DEFAULT (datetime('now')),
    ended_at               TEXT,
    exercises_attempted    INTEGER DEFAULT 0,
    exercises_correct      INTEGER DEFAULT 0,
    lesson_text            TEXT,
    exercises_json         TEXT DEFAULT '[]',
    current_exercise_index INTEGER DEFAULT 0,
    completed              INTEGER DEFAULT 0,
    remediation_round      INTEGER DEFAULT 0,
    focus_concepts_json    TEXT DEFAULT '[]'
);

-- Exercise attempts
CREATE TABLE IF NOT EXISTS exercise_attempts (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id     INTEGER NOT NULL REFERENCES learning_sessions(id),
    question       TEXT NOT NULL,
    student_answer TEXT,
    result         TEXT,
    feedback       TEXT,
    skill_tested   TEXT,
    attempted_at   TEXT DEFAULT (datetime('now'))
);

-- Chat messages
CREATE TABLE IF NOT EXISTS chat_messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  INTEGER NOT NULL REFERENCES learning_sessions(id),
    role        TEXT NOT NULL,
    content     TEXT NOT NULL,
    mode        TEXT NOT NULL DEFAULT 'lesson',
    exercise_id TEXT,
    created_at  TEXT DEFAULT (datetime('now'))
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_enrollments_student ON enrollments(student_id);
CREATE INDEX IF NOT EXISTS idx_sessions_enrollment ON learning_sessions(enrollment_id);
CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_messages(session_id);
CREATE INDEX IF NOT EXISTS idx_students_email ON students(email);
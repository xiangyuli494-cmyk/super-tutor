-- Super Tutor v4.0 — 6 张核心表 DDL (SQLite 兼容)
-- 运行方式: sqlite3 super_tutor.db < schema.sql

PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

-- 1. 学习材料
CREATE TABLE IF NOT EXISTS materials (
    material_id  TEXT PRIMARY KEY,
    title        TEXT    NOT NULL,
    content      TEXT    NOT NULL DEFAULT '',
    course_type  TEXT    NOT NULL DEFAULT '',
    source       TEXT    NOT NULL DEFAULT 'text',
    status       TEXT    NOT NULL DEFAULT 'draft',
    created_at   TEXT    NOT NULL,
    updated_at   TEXT    NOT NULL
);

-- 2. 知识点
CREATE TABLE IF NOT EXISTS knowledge_points (
    kp_id            TEXT PRIMARY KEY,
    material_id      TEXT    NOT NULL REFERENCES materials(material_id),
    title            TEXT    NOT NULL,
    summary          TEXT    NOT NULL DEFAULT '',
    content          TEXT    NOT NULL,
    keywords         TEXT    NOT NULL DEFAULT '[]',
    difficulty       TEXT    NOT NULL DEFAULT 'medium',
    course_type      TEXT    NOT NULL DEFAULT '',
    chapter_index    INTEGER NOT NULL DEFAULT 0,
    prerequisite_ids TEXT    NOT NULL DEFAULT '[]',
    successor_ids    TEXT    NOT NULL DEFAULT '[]',
    mastery_level    REAL    NOT NULL DEFAULT 0.0,
    assessment_count INTEGER NOT NULL DEFAULT 0,
    created_at       TEXT    NOT NULL,
    updated_at       TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_kp_material_id ON knowledge_points(material_id);
CREATE INDEX IF NOT EXISTS idx_kp_title ON knowledge_points(title);

-- 3. 题目
CREATE TABLE IF NOT EXISTS questions (
    question_id        TEXT PRIMARY KEY,
    type               TEXT    NOT NULL,
    difficulty         TEXT    NOT NULL DEFAULT 'medium',
    stem               TEXT    NOT NULL,
    options            TEXT    NOT NULL DEFAULT '[]',
    correct_answer     TEXT    NOT NULL DEFAULT '',
    explanation        TEXT    NOT NULL DEFAULT '',
    kp_id              TEXT    NOT NULL DEFAULT '',
    estimated_seconds  INTEGER NOT NULL DEFAULT 120,
    points             REAL    NOT NULL DEFAULT 1.0,
    tags               TEXT    NOT NULL DEFAULT '[]',
    metadata           TEXT    NOT NULL DEFAULT '{}',
    created_at         TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_questions_kp_id ON questions(kp_id);

-- 4. 练习记录
CREATE TABLE IF NOT EXISTS practice_records (
    record_id      TEXT PRIMARY KEY,
    question_id    TEXT    NOT NULL REFERENCES questions(question_id),
    kp_id          TEXT    NOT NULL DEFAULT '',
    user_answer    TEXT,
    is_correct     INTEGER,
    score          REAL,
    session_id     TEXT    NOT NULL DEFAULT '',
    created_at     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_practice_kp_id ON practice_records(kp_id);
CREATE INDEX IF NOT EXISTS idx_practice_session_id ON practice_records(session_id);
CREATE INDEX IF NOT EXISTS idx_practice_created_at ON practice_records(created_at);

-- 5. 错题本（v3 功能恢复：去重 + 解决状态追踪）
CREATE TABLE IF NOT EXISTS wrong_questions (
    wrong_id          TEXT PRIMARY KEY,
    question_id       TEXT    NOT NULL UNIQUE,
    kp_id             TEXT    NOT NULL DEFAULT '',
    wrong_answer      TEXT    NOT NULL DEFAULT '',
    correct_answer    TEXT    NOT NULL DEFAULT '',
    attempt_count     INTEGER NOT NULL DEFAULT 1,
    resolution_status TEXT    NOT NULL DEFAULT 'unresolved',
    note              TEXT    NOT NULL DEFAULT '',
    created_at        TEXT    NOT NULL,
    updated_at        TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_wrong_kp_id ON wrong_questions(kp_id);
CREATE INDEX IF NOT EXISTS idx_wrong_status ON wrong_questions(resolution_status);

-- 6. 聊天会话
CREATE TABLE IF NOT EXISTS chat_sessions (
    session_id TEXT PRIMARY KEY,
    title      TEXT    NOT NULL DEFAULT '',
    created_at TEXT    NOT NULL
);

-- 7. 聊天消息
CREATE TABLE IF NOT EXISTS chat_messages (
    message_id TEXT PRIMARY KEY,
    session_id TEXT    NOT NULL REFERENCES chat_sessions(session_id),
    role       TEXT    NOT NULL,
    content    TEXT    NOT NULL,
    intent     TEXT,
    metadata   TEXT    NOT NULL DEFAULT '{}',
    created_at TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session_id ON chat_messages(session_id);

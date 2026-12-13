-- Схема БД приложения «Списки дел».
-- Можно накатить вручную:
--   psql -h 127.0.0.1 -U postgres -d oop_todo_lab4 -f scripts/schema.sql
-- либо доверить создание приложению (AUTO_CREATE_SCHEMA=true).

CREATE TABLE IF NOT EXISTS todo_lists (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(200) NOT NULL,
    -- Лабораторная работа №3: в БД храним два счётчика, а не процент.
    done_count  INTEGER      NOT NULL DEFAULT 0,
    total_count INTEGER      NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT ck_todo_lists_total_count_non_negative CHECK (total_count >= 0),
    CONSTRAINT ck_todo_lists_done_count_non_negative  CHECK (done_count  >= 0),
    CONSTRAINT ck_todo_lists_done_le_total           CHECK (done_count  <= total_count)
);

CREATE TABLE IF NOT EXISTS todo_items (
    id           SERIAL PRIMARY KEY,
    todo_list_id INTEGER      NOT NULL REFERENCES todo_lists (id) ON DELETE CASCADE,
    name         VARCHAR(200) NOT NULL,
    text         TEXT         NOT NULL DEFAULT '',
    is_done      BOOLEAN      NOT NULL DEFAULT false,
    position     INTEGER      NOT NULL DEFAULT 0,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_todo_lists_name ON todo_lists (name);
CREATE INDEX IF NOT EXISTS ix_todo_items_todo_list_id ON todo_items (todo_list_id);
CREATE INDEX IF NOT EXISTS ix_todo_items_todo_list_id_is_done ON todo_items (todo_list_id, is_done);

-- Демонстрационные данные (необязательно).
-- INSERT INTO todo_lists (name) VALUES ('Домашние дела');

CREATE TABLE IF NOT EXISTS characters (
    id INT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS players (
    id SERIAL PRIMARY KEY,
    character_id INT NOT NULL REFERENCES characters(id),
    hp INT NOT NULL,
    mp INT NOT NULL,
    luck INT NOT NULL,
    step INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS items (
    id INT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS inventory (
    player_id INT REFERENCES players(id) ON DELETE CASCADE,
    item_id INT REFERENCES items(id),
    quantity INT NOT NULL CHECK (quantity >= 0),
    PRIMARY KEY (player_id, item_id)
);

CREATE TABLE IF NOT EXISTS achievements (
    id INT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS player_achievements (
    player_id INT REFERENCES players(id) ON DELETE CASCADE,
    achievement_id INT REFERENCES achievements(id),
    PRIMARY KEY (player_id, achievement_id)
);

INSERT INTO characters VALUES
    (1, 'Вредная девочка'), (2, 'Мальчик из леса'), (3, 'Биоволк'),
    (4, '3 супер качка'), (5, 'Бабушка'), (6, 'Петух')
ON CONFLICT DO NOTHING;

INSERT INTO items VALUES (1, 'Аптечка'), (2, 'Энергетик')
ON CONFLICT DO NOTHING;

INSERT INTO achievements VALUES
    (1, 'Запасливый'), (2, 'Везунчик'), (3, 'Легенда'), (4, 'Победитель дракона')
ON CONFLICT DO NOTHING;


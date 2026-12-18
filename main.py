"""DND: Замок дракона. Консольная игра, весь код в одном файле.

Разделы: 1) настройки, 2) сюжет, 3) игровая логика, 4) база данных, 5) меню и игра.
"""
import random

try:
    import psycopg2
except ImportError:
    psycopg2 = None

# ===== 1. Настройки =====
# впишите свой пароль
DB = {"host": "localhost", "dbname": "postgres", "user": "postgres",
      "password": "1234", "connect_timeout": 3}

# Таблицы по ER-диаграмме (то же самое лежит в schema.sql)
SCHEMA = """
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
"""

# ===== 2. Сюжет =====
# Шаг = (сцена, сцена после неудачи, действие 1, действие 2).
# Действие = (кнопка, тип проверки, текст при удаче, текст при неудаче).
# Шаги с боем состоят только из двух сцен.
# Если прошлый бросок был неудачным, показывается вторая сцена
# и проверки становятся труднее (-1 к броску).
STORY = [
    ("Ворота замка закрыты.",
     "Ворота закрыты, а за стеной уже шумит стража.",
     ("Выбить ворота", "сила", "Ворота вылетели.", "Вы ушибли плечо."),
     ("Найти лаз", "хитрость", "Вы тихо пролезли внутрь.", "Вы застряли в лазе.")),
    ("Во дворе спит пёс.",
     "Во дворе пёс не спит и рычит на вас.",
     ("Прогнать пса", "сила", "Пёс убежал.", "Пёс вас укусил."),
     ("Дать котлету", "хитрость", "Теперь пёс ваш друг.", "Пёс залаял.")),
    ("Путь преграждает стражник!",
     "Путь преграждает злой стражник: он вас уже ждёт!"),
    ("В коридоре ловушки.",
     "В коридоре ловушки, а вы ещё и хромаете.",
     ("Пробежать", "сила", "Вы проскочили.", "Стрела задела вас."),
     ("Искать рычаг", "хитрость", "Ловушки отключены.", "Это был не тот рычаг.")),
    ("В библиотеке летают книги.",
     "В библиотеке книги злые и летят прямо в вас.",
     ("Сбить книгу", "сила", "Из книги выпала карта.", "Книги вас побили."),
     ("Прочитать заклинание", "хитрость", "Книги показали путь.", "Вы всё перепутали.")),
    ("Повар требует пароль.",
     "Повар в ярости и требует пароль с порога.",
     ("Напугать повара", "сила", "Повар отдал пирог.", "Повар кинул сковородку."),
     ("Угадать пароль", "хитрость", "Пароль «борщ» подошёл.", "Пароль не подошёл.")),
    ("Мост над ямой шатается.",
     "Мост над ямой шатается и скрипит ещё сильнее.",
     ("Прыгнуть", "сила", "Вы перепрыгнули яму.", "Вы еле выбрались из ямы."),
     ("Идти по верёвке", "хитрость", "Вы прошли, как циркач.", "Вы сорвались.")),
    ("Ключ стережёт скелет!",
     "Ключ стережёт скелет, он уже вооружён!"),
    ("Дверь в башню заколдована.",
     "Дверь в башню заколдована, и чары стали злее.",
     ("Ломать дверь", "сила", "Дверь треснула и открылась.", "Чары отбросили вас."),
     ("Разгадать руны", "хитрость", "Чары сняты.", "Руны обожгли вас.")),
    ("Дракон охраняет артефакт!",
     "Дракон охраняет артефакт и разъярён!"),
]

# шаг: (враг, его здоровье, его урон за раунд)
ENEMIES = {3: ("Стражник", 12, 2), 8: ("Скелет", 14, 3), 10: ("Дракон", 24, 5)}


# ===== 3. Игровая логика =====
# герой: (оружие, урон, умение)
HEROES = {
    "Вредная девочка": ("Рогатка", 5, "+2 к хитрости"),
    "Мальчик из леса": ("Палка", 6, "+1 к любому броску"),
    "Биоволк": ("Когти", 8, "сильный удар"),
    "3 супер качка": ("Штанга", 6, "+2 к силе"),
    "Бабушка": ("Скалка", 6, "перебрасывает единицу"),
    "Петух": ("Клюв", 6, "+1 МП за шаг"),
}


def new_player(hero, hp_points, mp_points, luck):
    return {"hero": hero, "hp": 20 + hp_points * 2, "mp": 6 + mp_points * 2,
            "luck": luck, "step": 1, "achievements": [],
            "items": {"Аптечка": 2, "Энергетик": 1}}


def give(player, achievement):
    if achievement not in player["achievements"]:
        player["achievements"].append(achievement)


def use_item(player, name):
    if player["items"].get(name, 0) == 0:
        return "Предмет закончился."
    player["items"][name] -= 1
    if name == "Аптечка":
        player["hp"] += 8
    else:
        player["mp"] += 6
    give(player, "Запасливый")
    return f"Вы использовали: {name}"


def modifier(player, kind):
    """Автоматический модификатор: удача + умение героя + магия."""
    bonus = player["luck"] // 3
    if player["hero"] == "Мальчик из леса":
        bonus += 1
    if player["hero"] == "Вредная девочка" and kind == "хитрость":
        bonus += 2
    if player["hero"] == "3 супер качка" and kind == "сила":
        bonus += 2
    if kind == "магия":
        bonus += 3
    if player.get("trouble"):    # прошлая неудача мешает
        bonus -= 1
    return bonus


def roll(player, kind):
    """Бросок d21. Меняет ХП и МП, возвращает (описание, успех, крит)."""
    if kind == "магия":
        player["mp"] -= 3
    dice = random.randint(1, 21)
    if dice == 1 and player["hero"] == "Бабушка":
        dice = random.randint(1, 21)
    bonus = modifier(player, kind)
    total = min(dice + bonus, 21)

    if total <= 2:
        name = "Эпик фейл!"
        player["hp"] -= 8
        player["mp"] = max(player["mp"] - 2, 0)
    elif total <= 5:
        name = "Фейл!"
        player["hp"] -= 4
    elif total <= 16:
        name = "Попал!"
    elif total <= 19:
        name = "Крит!"
        player["mp"] += 2
        give(player, "Везунчик")
    else:
        name = "Эпик крит!"
        player["hp"] += 4
        player["mp"] += 3
        give(player, "Легенда")
    player["trouble"] = total <= 5    # исход влияет на следующий шаг
    return f"{dice} + {bonus} = {total}. {name}", total > 5, total >= 17


def make_enemy(step, trouble=False):
    name, hp, damage = ENEMIES[step]
    if trouble:
        damage += 1
    return {"name": name, "hp": hp, "damage": damage}


def fight_round(player, enemy, kind):
    """Один раунд боя: удар игрока, потом ответ врага."""
    message, success, crit = roll(player, kind)
    if success:
        damage = HEROES[player["hero"]][1]
        if kind == "магия":
            damage += 3
        if crit:
            damage *= 2
        enemy["hp"] -= damage
        message += f"\nВы нанесли {damage} урона."
    if enemy["hp"] > 0:
        player["hp"] -= enemy["damage"]
        message += f"\n{enemy['name']} бьёт: -{enemy['damage']} ХП."
    elif enemy["name"] == "Дракон" and player["hp"] > 0:
        give(player, "Победитель дракона")
    return message


def next_step(player):
    player["step"] += 1
    if player["hero"] == "Петух":
        player["mp"] += 1


# ===== 4. База данных =====
def run(work):
    """Открывает базу, выполняет work(cursor). При ошибке возвращает None."""
    if psycopg2 is None:
        return None
    try:
        connection = psycopg2.connect(**DB)
        try:
            with connection, connection.cursor() as cursor:
                return work(cursor)
        finally:
            connection.close()
    except Exception:    # нет связи, неверный пароль, ошибка кодировки
        return None


def save(player):
    def work(cursor):
        stats = (player["hp"], player["mp"], player["luck"], player["step"])
        player_id = player.get("id")
        if player_id is None:
            cursor.execute("""INSERT INTO players (character_id, hp, mp, luck, step)
                VALUES (%s, %s, %s, %s, %s) RETURNING id""",
                (list(HEROES).index(player["hero"]) + 1,) + stats)
            player_id = cursor.fetchone()[0]
        else:
            cursor.execute("UPDATE players SET hp=%s, mp=%s, luck=%s, step=%s WHERE id=%s",
                           stats + (player_id,))
        for name, quantity in player["items"].items():
            cursor.execute("""INSERT INTO inventory (player_id, item_id, quantity)
                SELECT %s, id, %s FROM items WHERE name = %s
                ON CONFLICT (player_id, item_id) DO UPDATE SET quantity = EXCLUDED.quantity""",
                (player_id, quantity, name))
        for name in player["achievements"]:
            cursor.execute("""INSERT INTO player_achievements
                SELECT %s, id FROM achievements WHERE name = %s
                ON CONFLICT DO NOTHING""", (player_id, name))
        return player_id

    player_id = run(work)
    if player_id is None:
        return False
    player["id"] = player_id
    return True


def load():
    """Последняя незаконченная игра или None."""
    def work(cursor):
        cursor.execute("""SELECT id, character_id, hp, mp, luck, step FROM players
            ORDER BY id DESC LIMIT 1""")
        row = cursor.fetchone()
        if row is None or row[2] <= 0 or row[5] > 10:
            return None
        player = dict(zip(("id", "hero", "hp", "mp", "luck", "step"), row))
        player["hero"] = list(HEROES)[player["hero"] - 1]
        cursor.execute("""SELECT name, quantity FROM inventory
            JOIN items ON items.id = item_id WHERE player_id = %s""", (player["id"],))
        player["items"] = dict(cursor.fetchall())
        cursor.execute("""SELECT name FROM player_achievements
            JOIN achievements ON achievements.id = achievement_id
            WHERE player_id = %s""", (player["id"],))
        player["achievements"] = [name for name, in cursor.fetchall()]
        return player

    return run(work)


def init_db():
    """Создаёт таблицы, если их ещё нет."""
    run(lambda cursor: cursor.execute(SCHEMA))


# ===== 5. Меню и игра =====
def ask(question, low, high):
    """Спрашивает число, пока не введут правильное."""
    while True:
        answer = input(question).strip()
        if answer.isdecimal() and low <= int(answer) <= high:
            return int(answer)
        print(f"Ошибка! Введите число от {low} до {high}.")


def show_stats(player):
    print(f"[{player['hero']}] ХП: {player['hp']}  МП: {player['mp']}  "
          f"Удача: {player['luck']}  Шаг {player['step']} из 10")


def choose_hero():
    names = list(HEROES)
    print("\nВыберите героя:")
    for number, name in enumerate(names, 1):
        weapon, damage, skill = HEROES[name]
        print(f"{number}. {name} ({weapon}, {skill})")
    return names[ask("> ", 1, len(names)) - 1]


def distribute_points():
    print("\nРаспределите 10 очков между ХП, МП и удачей.")
    hp = ask("Очки в ХП: ", 0, 10)
    mp = ask("Очки в МП: ", 0, 10 - hp)
    luck = 10 - hp - mp
    print(f"Остаток ушёл в удачу: {luck}")
    return hp, mp, luck


def inventory(player):
    names = list(player["items"])
    for number, name in enumerate(names, 1):
        print(f"{number}. {name} (осталось {player['items'][name]})")
    print("0. Назад")
    choice = ask("> ", 0, len(names))
    if choice > 0:
        print(use_item(player, names[choice - 1]))


def scene_text(player, scene):
    """Какая сцена показывается, зависит от прошлого броска."""
    if player.get("trouble"):
        print("(После неудачи труднее: -1 к броску.)")
        return scene[1]
    return scene[0]


def choice_step(player):
    scene, _, *choices = STORY[player["step"] - 1]
    print("\n" + scene_text(player, STORY[player["step"] - 1]))
    while True:
        show_stats(player)
        for number, choice in enumerate(choices, 1):
            print(f"{number}. {choice[0]}")
        print("3. Магия (3 МП)\n4. Инвентарь")
        answer = ask("> ", 1, 4)
        if answer == 4:
            inventory(player)
        elif answer == 3 and player["mp"] < 3:
            print("Не хватает МП!")
        else:
            break

    if answer == 3:
        kind, good, bad = "магия", "Магия сработала!", "Магия подвела."
    else:
        _, kind, good, bad = choices[answer - 1]
    message, success, _ = roll(player, kind)
    print(message)
    print(good if success else bad)
    if not success and player["step"] < 10:
        print("Ещё -1 ХП.")
        player["hp"] -= 1


def fight_step(player):
    enemy = make_enemy(player["step"], player.get("trouble"))
    print("\n" + scene_text(player, STORY[player["step"] - 1]))
    while enemy["hp"] > 0 and player["hp"] > 0:
        show_stats(player)
        print(f"{enemy['name']}: {enemy['hp']} ХП")
        print("1. Ударить\n2. Магия (3 МП)\n3. Инвентарь")
        answer = ask("> ", 1, 3)
        if answer == 3:
            inventory(player)
        elif answer == 2 and player["mp"] < 3:
            print("Не хватает МП!")
        else:
            print(fight_round(player, enemy, "сила" if answer == 1 else "магия"))


def play(player):
    warned = False
    while player["hp"] > 0 and player["step"] <= 10:
        if len(STORY[player["step"] - 1]) == 2:
            fight_step(player)
        else:
            choice_step(player)
        next_step(player)
        if not save(player) and not warned:
            print("(Прогресс не сохранён: проверьте PostgreSQL и schema.sql.)")
            warned = True

    if player["hp"] > 0:
        print("\nПОБЕДА! Артефакт ваш!")
    else:
        print("\nВы проиграли: ХП закончились.")
    print("Ачивки:", ", ".join(player["achievements"]) or "нет")


def main():
    print("=== DND: Замок дракона ===")
    init_db()
    while True:
        print("\n1. Новая игра\n2. Продолжить\n3. Выход")
        choice = ask("> ", 1, 3)
        if choice == 1:
            hero = choose_hero()
            play(new_player(hero, *distribute_points()))
        elif choice == 2:
            player = load()
            if player is None:
                print("Сохранения нет или база недоступна.")
            else:
                play(player)
        else:
            break


if __name__ == "__main__":
    main()

import random

try:
    import psycopg2
except ImportError:
    psycopg2 = None

DB = {"host": "localhost", "dbname": "postgres", "user": "postgres", "password": "1234"}

HEROES = ["Вредная девочка", "Мальчик из леса", "Биоволк",
          "3 супер качка", "Бабушка", "Петух"]

STORY = [
    ("Ворота замка закрыты.", "Ворота открылись.", "Вы ушиблись и пролезли через дыру."),
    ("Во дворе спит пёс.", "Пёс вас не заметил.", "Пёс залаял и разбудил стражу."),
    ("У двери стоит стражник.", "Стражник побеждён.", "Стражник поднял тревогу."),
    ("В коридоре ловушки.", "Ловушки позади.", "Ловушка задела вас."),
    ("В библиотеке летают книги.", "Вы нашли карту замка.", "Вы заблудились."),
    ("Повар требует пароль.", "Повар вас накормил.", "Повар кинул в вас сковородку."),
    ("Мост над ямой шатается.", "Вы перешли мост.", "Вы упали и еле выбрались."),
    ("Скелет охраняет ключ.", "Ключ у вас.", "Ключ у вас, но скелет идёт следом."),
    ("Дверь в башню заколдована.", "Чары сняты.", "Чары ударили по вам."),
    ("Перед вами дракон и артефакт.", "Дракон повержен!", "Дракон опалил вас."),
]


def ask(text, low, high):
    """Спрашивает число, пока не введут правильное."""
    while True:
        answer = input(text).strip()
        if answer.isdecimal() and low <= int(answer) <= high:
            return int(answer)
        print(f"Ошибка! Введите число от {low} до {high}.")


def create_player():
    print("Выберите персонажа:")
    for number, name in enumerate(HEROES, 1):
        print(f"{number}. {name}")
    hero = HEROES[ask("> ", 1, len(HEROES)) - 1]

    print("\nРаспределите 10 очков между ХП, МП и удачей.")
    hp = ask("Очки в ХП: ", 0, 10)
    mp = ask("Очки в МП: ", 0, 10 - hp)
    luck = 10 - hp - mp
    print(f"Остаток ушёл в удачу: {luck}")

    return {"hero": hero, "hp": 20 + hp * 2, "mp": 6 + mp * 2, "luck": luck,
            "items": {"Аптечка": 2, "Энергетик": 1}, "achievements": []}


def give(player, achievement):
    if achievement not in player["achievements"]:
        player["achievements"].append(achievement)
        print(f"*** Ачивка: {achievement} ***")


def use_item(player):
    names = list(player["items"])
    for number, name in enumerate(names, 1):
        print(f"{number}. {name} (осталось {player['items'][name]})")
    print("0. Назад")
    choice = ask("> ", 0, len(names))
    if choice == 0:
        return
    name = names[choice - 1]
    if player["items"][name] == 0:
        print("Предмет закончился.")
        return
    player["items"][name] -= 1
    if name == "Аптечка":
        player["hp"] += 8
    else:
        player["mp"] += 6
    give(player, "Запасливый")


def make_turn(player):
    """Игрок выбирает действие, бросается кубик. Возвращает True при успехе."""
    while True:
        print(f"ХП: {player['hp']}  МП: {player['mp']}")
        print("1. Действовать силой\n2. Использовать магию (3 МП)\n3. Инвентарь")
        choice = ask("> ", 1, 3)
        if choice == 3:
            use_item(player)
        elif choice == 2 and player["mp"] < 3:
            print("Не хватает МП!")
        else:
            break

    bonus = player["luck"] // 3        
    if choice == 2:
        player["mp"] -= 3
        bonus += 3

    dice = random.randint(1, 21)
    total = min(dice + bonus, 21)
    print(f"Кубик: {dice} + {bonus} = {total}")

    if total <= 2:
        print("Эпик фейл!")
        player["hp"] -= 8
        player["mp"] = max(player["mp"] - 2, 0)
    elif total <= 5:
        print("Фейл!")
        player["hp"] -= 4
    elif total <= 16:
        print("Попал!")
    elif total <= 19:
        print("Крит!")
        player["mp"] += 2
        give(player, "Везунчик")
    else:
        print("Эпик крит!")
        player["hp"] += 4
        player["mp"] += 3
        give(player, "Легенда")
    return total > 5


def save(player, step):
    """Сохраняет прогресс в PostgreSQL."""
    if psycopg2 is None:
        return False
    try:
        connection = psycopg2.connect(**DB)
        with connection, connection.cursor() as cursor:
            cursor.execute("""CREATE TABLE IF NOT EXISTS players (
                id SERIAL PRIMARY KEY, hero TEXT, hp INT, mp INT,
                luck INT, step INT, achievements TEXT)""")
            values = (player["hero"], player["hp"], player["mp"], player["luck"],
                      step, ", ".join(player["achievements"]))
            if "id" in player:
                cursor.execute("""UPDATE players SET hero=%s, hp=%s, mp=%s, luck=%s,
                    step=%s, achievements=%s WHERE id=%s""", values + (player["id"],))
            else:
                cursor.execute("""INSERT INTO players (hero, hp, mp, luck, step, achievements)
                    VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""", values)
                player["id"] = cursor.fetchone()[0]
        connection.close()
        return True
    except Exception:
        return False


def main():
    print("=== DND: Замок дракона ===\n")
    player = create_player()
    warned = False

    for step, (scene, good, bad) in enumerate(STORY, 1):
        print(f"\n--- Шаг {step} из 10 ---\n{scene}")
        success = make_turn(player)
        print(good if success else bad)

        if not success and step < 10:
            print("Из-за этого дальше будет труднее: -1 ХП.")
            player["hp"] -= 1

        if step == 10 and success and player["hp"] > 0:
            give(player, "Победитель дракона")

        if not save(player, step) and not warned:
            print("(Прогресс не сохранён: проверьте PostgreSQL.)")
            warned = True

        if player["hp"] <= 0:
            print("\nВы проиграли: ХП закончились.")
            break
    else:
        if success:
            print("\nФИНАЛ: артефакт ваш, вы победили!")
        else:
            print("\nФИНАЛ: вы выжили, но артефакт остался у дракона.")

    print(f"Персонаж: {player['hero']}, ХП: {player['hp']}, МП: {player['mp']}")
    print("Ачивки:", ", ".join(player["achievements"]) or "нет")


if __name__ == "__main__":
    main()


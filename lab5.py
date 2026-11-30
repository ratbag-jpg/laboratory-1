import random

# ---------- Налаштування ----------
POTION_SLOTS, POTION_STACK = 10, 10
ING_SLOTS, ING_STACK = 25, 25
DAILY, DEBT, MAX_DAYS = 5, 2000, 30

# ---------- Дані: 200 інгредієнтів (10 стихій x 20 основ) і 50 зілль (10 x 5) ----------
FAM = ["Вогняний", "Крижаний", "Земляний", "Вітряний", "Сяючий",
       "Темний", "Живий", "Отруйний", "Містичний", "Кришталевий"]
FAM_GEN = ["вогню", "льоду", "землі", "вітру", "світла",
           "темряви", "життя", "отрути", "містики", "кристала"]
BASES = ["Звіробій", "Полин", "Лишайник", "Мох", "Гриб", "Кристал", "Пилок", "Нектар",
         "Попіл", "Деревій", "Васильок", "Хміль", "Щавель", "Дзвоник", "Реп'ях",
         "Очерет", "Мухомор", "Кремінь", "Пісок", "Ячмінь"]
GRADES = [("Мале", 15, {0: 2}), ("Звичайне", 40, {0: 3}), ("Велике", 100, {0: 3, 1: 1}),
          ("Могутнє", 250, {0: 4, 1: 2}), ("Легендарне", 600, {0: 5, 1: 2, 5: 1})]

# назва -> (стихія, ціна продажу в лавці)
ING = {f"{a} {b}": (i, 2 + j // 5) for j, b in enumerate(BASES) for i, a in enumerate(FAM)}
# назва -> (базова ціна, {стихія: скільки потрібно})
RECIPES = {f"{g} зілля {gen}": (price, {(i + o) % 10: n for o, n in req.items()})
           for i, gen in enumerate(FAM_GEN) for g, price, req in GRADES}


class GameError(Exception):
    pass


class Inventory:
    def __init__(self, title, slots, stack):
        self.title, self.slots, self.stack, self.items = title, slots, stack, []

    def count(self, name):
        return sum(c for n, c in self.items if n == name)

    def room(self, name):
        return (sum(self.stack - c for n, c in self.items if n == name)
                + (self.slots - len(self.items)) * self.stack)

    def add(self, name, qty=1):
        if self.room(name) < qty:
            raise GameError(f"Немає місця ({self.title}): {name}")
        for s in self.items:
            if s[0] == name and qty:
                t = min(self.stack - s[1], qty)
                s[1] += t
                qty -= t
        while qty:
            t = min(self.stack, qty)
            self.items.append([name, t])
            qty -= t

    def remove(self, name, qty=1):
        if self.count(name) < qty:
            raise GameError(f"Не вистачає: {name}")
        for s in sorted((s for s in self.items if s[0] == name), key=lambda s: s[1]):
            t = min(s[1], qty)
            s[1] -= t
            qty -= t
        self.items = [s for s in self.items if s[1]]

    def show(self):
        print(f"\n{self.title}: {len(self.items)}/{self.slots} слотів")
        for i, (n, c) in enumerate(self.items, 1):
            print(f"  {i:>2}. {n} x{c}")
        if not self.items:
            print("  (порожньо)")


def ask(prompt, lo, hi, default=None):
    """Безпечне читання числа з діапазону."""
    while True:
        try:
            raw = input(prompt).strip()
            if raw == "" and default is not None:
                return default
            v = int(raw)
            if not lo <= v <= hi:
                raise ValueError
            return v
        except ValueError:
            print(f"  Введіть число від {lo} до {hi}.")


def can_make(ings, req):
    """Скільки разів вистачає інгредієнтів на рецепт."""
    have = {}
    for n, c in ings.items:
        have[ING[n][0]] = have.get(ING[n][0], 0) + c
    return min(have.get(f, 0) // n for f, n in req.items())


def brew(ings, potions, name, times):
    price, req = RECIPES[name]
    if can_make(ings, req) < times:
        raise GameError("Не вистачає інгредієнтів.")
    if potions.room(name) < times:
        raise GameError("Немає місця для зілля.")
    for fam, n in req.items():
        need = n * times
        for ing, c in sorted(((i, k) for i, k in ings.items if ING[i][0] == fam),
                             key=lambda x: x[1]):
            t = min(c, need)
            ings.remove(ing, t)
            need -= t
            if not need:
                break
    potions.add(name, times)


def give(ings, count, log):
    for _ in range(count):
        name = random.choice(list(ING))
        try:
            ings.add(name)
            log.append(f"  + {name}")
        except GameError:
            log.append(f"  x {name} (не влізло, пропало)")


def day_menu(day, gold, ings, potions):
    while True:
        print("\n1.Інвентар 2.Рецепти 3.Варити 4.Продати інгредієнти 5.Кінець дня 0.Вихід")
        try:
            c = ask("> ", 0, 5)
            if c == 1:
                ings.show()
                potions.show()
            elif c == 2:
                for n, (p, req) in RECIPES.items():
                    mark = "✓" if can_make(ings, req) else " "
                    need = " + ".join(f"{k}x {FAM[f].lower()}" for f, k in req.items())
                    print(f" {mark} {n:<27}{p:>4} | {need}")
            elif c == 3:
                ok = sorted(((n, can_make(ings, r)) for n, (p, r) in RECIPES.items()
                             if can_make(ings, r)), key=lambda x: -RECIPES[x[0]][0])
                for i, (n, t) in enumerate(ok, 1):
                    print(f"  {i}. {n} (до {t})")
                if not ok:
                    print("  Нічого не можна зварити.")
                    continue
                i = ask("Номер (0-назад): ", 0, len(ok))
                if i:
                    n, t = ok[i - 1]
                    q = ask(f"Скільки (1-{t}, Enter=1): ", 1, t, 1)
                    brew(ings, potions, n, q)
                    print(f"  Звариво: {n} x{q}")
            elif c == 4:
                ings.show()
                i = ask("Слот (0-назад): ", 0, len(ings.items))
                if i:
                    n, k = ings.items[i - 1]
                    q = ask(f"Скільки (Enter=все {k}): ", 1, k, k)
                    ings.remove(n, q)
                    return ING[n][1] * q  # виручка додається до золота
            elif c == 5:
                return None
            else:
                return -1
        except GameError as e:
            print(f"  ! {e}")


def market(potions):
    """Вечірній ринок. Повертає виручку."""
    event = random.randrange(10) if random.random() < 0.4 else None
    if event is not None:
        print(f"\n📈 Попит на зілля {FAM_GEN[event]} зріс (x1.8)!")
    price = {n: RECIPES[n][0] * random.uniform(0.8, 1.25) * (1.8 if i // 5 == event else 1)
             for i, n in enumerate(RECIPES)}
    total = 0
    while potions.items:
        print("\n🏪 РИНОК (кожен проданий екземпляр здешевлює зілля на 4%)")
        for i, (n, c) in enumerate(potions.items, 1):
            print(f"  {i}. {n} x{c} — {round(price[n])} зол.")
        print(f"  {len(potions.items) + 1}. Продати все   0. Завершити")
        try:
            i = ask("> ", 0, len(potions.items) + 1)
            if i == 0:
                break
            batch = (potions.items[i - 1][0],) if i <= len(potions.items) else \
                tuple({n for n, _ in potions.items})
            for n in batch:
                q = potions.count(n) if len(batch) > 1 else ask(
                    f"Скільки (Enter=все {potions.count(n)}): ", 1, potions.count(n),
                    potions.count(n))
                potions.remove(n, q)
                for _ in range(q):
                    total += round(price[n])
                    price[n] = max(price[n] * 0.96, RECIPES[n][0] * 0.4)
            print(f"  Виручка: {total}")
        except GameError as e:
            print(f"  ! {e}")
    return total


def ending(gold):
    if gold >= DEBT * 1.5:
        return f"🏆 ЛЕГЕНДА! {gold} золота — борг сплачено, ти придворний алхімік!"
    if gold >= DEBT:
        return f"🎉 ПЕРЕМОГА! {gold} золота — лабораторія знову твоя!"
    return f"💀 ПОРАЗКА. {gold}/{DEBT} золота — гільдія забрала лабораторію."


def main():
    ings = Inventory("Інгредієнти", ING_SLOTS, ING_STACK)
    potions = Inventory("Зілля", POTION_SLOTS, POTION_STACK)
    gold = 50
    print(f"⚗️  Ти алхімік. Збери {DEBT} золота за {MAX_DAYS} днів, щоб викупити лабораторію.")
    log = []
    give(ings, 10, log)
    print("Стартовий набір:", *log, sep="\n")
    for day in range(1, MAX_DAYS + 1):
        log = []
        give(ings, DAILY, log)
        print(f"\n===== ДЕНЬ {day}/{MAX_DAYS} | 💰 {gold}/{DEBT} =====", *log, sep="\n")
        while True:
            r = day_menu(day, gold, ings, potions)
            if r is None:
                break
            if r == -1:
                print("Вихід з гри.")
                return
            gold += r
            print(f"  +{r} зол.")
        gold += market(potions)
        if gold >= DEBT:
            break
    print("\n" + ending(gold))


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nГру перервано.")
    except Exception as e:
        print(f"Помилка: {type(e).__name__}: {e}")

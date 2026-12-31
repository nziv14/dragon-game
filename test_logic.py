import datetime
import os
import random
import tempfile
import unittest

import dragon_game as logic


def play(rnd, correct=True):
    answer = rnd.next_question().answer
    return rnd.answer(answer if correct else answer + 1, elapsed=1)


class RoundTests(unittest.TestCase):
    def setUp(self):
        self.profile = logic.new_profile("test")
        self.rng = random.Random(1)

    def test_level_questions_come_from_level_or_earlier_tables(self):
        rnd = logic.Round(self.profile, logic.MODE_LEVEL, 1, rng=self.rng)
        allowed = {5, 1, 2, 10}
        for _ in range(30):
            self.assertTrue(allowed & set(rnd.next_question().numbers))

    def test_wrong_answer_is_asked_again_soon(self):
        rnd = logic.Round(self.profile, logic.MODE_LEVEL, 0, rng=self.rng)
        play(rnd, correct=False)
        missed = rnd.current.key
        upcoming = [rnd.next_question().key for _ in range(logic.RETRY_AFTER + 1)]
        self.assertEqual(upcoming[-1], missed)

    def test_streak_increases_points_and_resets_on_mistake(self):
        rnd = logic.Round(self.profile, logic.MODE_LEVEL, 0, rng=self.rng)
        first = play(rnd)
        second = play(rnd)
        self.assertGreater(second["points"], first["points"])
        wrong = play(rnd, correct=False)
        self.assertEqual((wrong["streak"], wrong["points"]), (0, 0))

    def test_perfect_level_gives_three_stars_and_unlocks_next(self):
        rnd = logic.Round(self.profile, logic.MODE_LEVEL, 0, rng=self.rng)
        while not rnd.is_over():
            play(rnd)
        summary = rnd.finish()
        self.assertEqual(summary["stars"], 3)
        self.assertTrue(logic.is_level_unlocked(self.profile, 1))
        ids = [a[0] for a in summary["new_achievements"]]
        self.assertIn("perfect_round", ids)

    def test_failed_level_keeps_next_locked(self):
        rnd = logic.Round(self.profile, logic.MODE_LEVEL, 0, rng=self.rng)
        while not rnd.is_over():
            play(rnd, correct=rnd.asked % 2 == 0)
        self.assertEqual(rnd.finish()["stars"], 0)
        self.assertFalse(logic.is_level_unlocked(self.profile, 1))

    def test_review_mixes_few_mistakes_with_other_exercises(self):
        self.assertFalse(logic.Round(self.profile, logic.MODE_REVIEW).has_questions())
        logic.get_fact(self.profile, "7x8")["wrong"] = 1
        rnd = logic.Round(self.profile, logic.MODE_REVIEW, rng=self.rng, topic=logic.TOPIC_MUL)
        keys = []
        while not rnd.is_over():
            keys.append(rnd.next_question().key)
            rnd.answer(rnd.current.answer, 1)
        self.assertEqual(keys[0], "7x8")
        self.assertEqual(sum(k in ("7x8", "8x7") for k in keys), logic.REVIEW_REPEATS)
        self.assertEqual(len(keys), logic.ROUND_SIZE)

    def test_review_with_many_mistakes_asks_only_them(self):
        weak = ["%dx%d" % (a, b) for a in (3, 4, 6) for b in (6, 7, 8)]
        for key in weak:
            logic.get_fact(self.profile, key)["wrong"] = 1
        rnd = logic.Round(self.profile, logic.MODE_REVIEW, rng=self.rng, topic=logic.TOPIC_MUL)
        for _ in range(logic.ROUND_SIZE):
            self.assertIn(rnd.next_question().key, weak + [k[::-1] for k in weak])
            rnd.answer(rnd.current.answer, 1)

    def test_weak_facts_are_weighted_higher_than_mastered(self):
        logic.get_fact(self.profile, "6x7").update(box=0, wrong=3)
        logic.get_fact(self.profile, "2x2").update(box=4, right=5)
        self.assertGreater(logic.fact_weight(self.profile, "6x7"), logic.fact_weight(self.profile, "2x2"))

    def test_day_streak(self):
        today = datetime.date(2026, 1, 10)
        for offset in (2, 1, 0, 0):
            rnd = logic.Round(self.profile, logic.MODE_TIME, rng=self.rng)
            rnd.finish(today=today - datetime.timedelta(days=offset))
        self.assertEqual(self.profile["day_streak"], 3)
        rnd = logic.Round(self.profile, logic.MODE_TIME, rng=self.rng)
        rnd.finish(today=today + datetime.timedelta(days=2))
        self.assertEqual(self.profile["day_streak"], 1)

    def test_rank_progression(self):
        self.assertEqual(logic.rank_for(self.profile)[0], logic.RANKS[0][1])
        self.profile["total_score"] = 10 ** 6
        self.assertEqual(logic.rank_for(self.profile)[2], None)

    def test_old_dragons_never_shrink_when_steps_grow(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "save.json")
            old = logic.new_profile("old")
            old["total_score"] = 2000  # "flying dragon" with the old steps, "young dragon" with the new ones
            del old["stage_floor"]
            logic.Storage(path).save({"players": {"old": old}})
            loaded = logic.Storage(path).load()["players"]["old"]
        self.assertEqual(logic.rank_stage(loaded), 3)
        title, low, high = logic.rank_for(loaded)
        self.assertEqual((title, low, high), (logic.RANKS[3][1], 2000, logic.RANKS[4][0]))
        self.assertEqual(logic.rank_stage(logic.new_profile("new")), 0)

    def test_round_awards_coins(self):
        rnd = logic.Round(self.profile, logic.MODE_LEVEL, 0, rng=self.rng)
        while not rnd.is_over():
            play(rnd)
        summary = rnd.finish()
        self.assertEqual(summary["coins"], summary["score"] // logic.COIN_DIVISOR)
        rewards = sum(coins for _text, coins in summary["rewards"])
        self.assertEqual(self.profile["coins"], summary["coins"] + rewards)

    def test_neglected_dragon_earns_half_coins(self):
        self.profile["vitals"]["food"] = 5
        rnd = logic.Round(self.profile, logic.MODE_LEVEL, 0, rng=self.rng)
        while not rnd.is_over():
            play(rnd)
        summary = rnd.finish()
        self.assertEqual(summary["neglected"], ["רעב"])
        self.assertEqual(summary["coins"], summary["score"] // logic.COIN_DIVISOR // 2)


class ShopTests(unittest.TestCase):
    def setUp(self):
        self.profile = logic.new_profile("test")

    def test_buy_requires_coins_then_equips(self):
        self.assertEqual(logic.buy_status(self.profile, "hat_party"), "poor")
        self.assertFalse(logic.equip(self.profile, "hat_party"))
        self.profile["coins"] = 50
        self.assertTrue(logic.buy(self.profile, "hat_party"))
        self.assertEqual(self.profile["coins"], 10)
        self.assertEqual(self.profile["dragon"]["hat"], "hat_party")
        self.assertEqual(logic.buy_status(self.profile, "hat_party"), "owned")

    def test_rank_locked_items(self):
        self.profile["coins"] = 1000
        self.assertEqual(logic.buy_status(self.profile, "hat_crown"), "locked")
        self.assertFalse(logic.buy(self.profile, "hat_crown"))
        self.profile["total_score"] = logic.RANKS[4][0]
        self.assertTrue(logic.buy(self.profile, "hat_crown"))

    def test_starter_colors_are_free(self):
        for item_id in logic.STARTER_COLORS:
            self.assertTrue(logic.equip(self.profile, item_id))

    def test_leaderboard_sorting(self):
        a, b = logic.new_profile("a"), logic.new_profile("b")
        a["total_score"], b["best_time_attack"] = 500, 20
        players = {"a": a, "b": b}
        self.assertEqual([p["name"] for p in logic.leaderboard(players)], ["a", "b"])
        self.assertEqual([p["name"] for p in logic.leaderboard(players, "time")], ["b", "a"])


class StorageTests(unittest.TestCase):
    def test_round_trip_and_corrupt_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "save.json")
            storage = logic.Storage(path)
            data = storage.load()
            data["players"]["נועה"] = logic.new_profile("נועה")
            storage.save(data)
            self.assertIn("נועה", storage.load()["players"])
            with open(path, "w") as f:
                f.write("{broken")
            self.assertEqual(storage.load()["players"], {})

    def test_old_saves_get_coins_and_valid_look(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "save.json")
            old = logic.new_profile("old")
            old["total_score"] = 345
            del old["coins"], old["owned_items"]
            old["dragon"] = {"color": "color_gold", "hat": "no_such_item"}
            logic.Storage(path).save({"players": {"old": old}})
            loaded = logic.Storage(path).load()["players"]["old"]
            self.assertEqual(loaded["coins"], 34)
            self.assertEqual(loaded["dragon"], logic.default_look())



class MissionTests(unittest.TestCase):
    def test_answer_choices(self):
        rng = random.Random(3)
        questions = [q for topic in (logic.TOPIC_MUL, logic.TOPIC_DIV) for q in
                     logic.topic_candidates(topic, logic.ALL_TABLES, rng)]
        questions += [logic.Question("part", 1, 2, 2), logic.Question("part", 9, 10, 100),
                      logic.Question("equiv", 1, 2, 4), logic.Question("equiv", 3, 4, 20)]
        for question in questions:
            for count in (4, 5):
                choices = logic.answer_choices(question, count, rng)
                self.assertEqual(len(choices), count)
                self.assertEqual(len(set(choices)), count)
                self.assertIn(question.answer, choices)
                self.assertTrue(all(c > 0 for c in choices))

    def test_round_keeps_chosen_mission(self):
        rnd = logic.Round(logic.new_profile("x"), logic.MODE_TIME, mission=logic.MISSION_PIZZA)
        self.assertEqual(rnd.mission, logic.MISSION_PIZZA)


class TopicTests(unittest.TestCase):
    def test_questions_and_keys(self):
        cases = [(logic.mul(7, 8), 56), (logic.Question("div", 56, 7), 8),
                 (logic.Question("part", 3, 4, 20), 15), (logic.Question("equiv", 1, 2, 8), 4)]
        for question, answer in cases:
            self.assertEqual(question.answer, answer)
            self.assertEqual(logic.Question.from_key(question.key).answer, answer)
        self.assertEqual(logic.mul(8, 7).key, logic.mul(7, 8).key)
        self.assertEqual(logic.Question("div", 56, 7).retry(), logic.Question("div", 56, 8))

    def test_each_topic_asks_its_own_kind_of_whole_number_questions(self):
        rng = random.Random(2)
        kinds = {logic.TOPIC_MUL: {"mul"}, logic.TOPIC_DIV: {"div"}, logic.TOPIC_FRAC: {"part", "equiv"}}
        for topic, allowed in kinds.items():
            rnd = logic.Round(logic.new_profile("x"), logic.MODE_LEVEL, 2, rng=rng, topic=topic)
            seen = set()
            for _ in range(60):
                q = rnd.next_question()
                seen.add(q.kind)
                n = q.numbers
                if q.kind == "div":
                    self.assertEqual(n[0] % n[1], 0)
                if q.kind == "part":
                    self.assertTrue(n[0] < n[1] and n[2] % n[1] == 0)
                if q.kind == "equiv":
                    self.assertTrue(n[0] < n[1] and n[2] % n[1] == 0 and n[2] > n[1])
            self.assertEqual(seen, allowed)
        rnd = logic.Round(logic.new_profile("x"), logic.MODE_TIME, rng=rng, topic=logic.TOPIC_MIX)
        self.assertEqual({rnd.next_question().topic for _ in range(60)},
                         {logic.TOPIC_MUL, logic.TOPIC_DIV, logic.TOPIC_FRAC})

    def test_fraction_mistakes_come_back_in_review(self):
        profile = logic.new_profile("x")
        rnd = logic.Round(profile, logic.MODE_LEVEL, 2, rng=random.Random(4), topic=logic.TOPIC_FRAC)
        play(rnd, correct=False)
        missed = rnd.current.key
        self.assertEqual(logic.weak_facts(profile), [missed])
        self.assertEqual(logic.mastered_count(profile), 0)
        review = logic.Round(profile, logic.MODE_REVIEW, rng=random.Random(4), topic=logic.TOPIC_MIX)
        self.assertEqual(review.next_question().key, missed)


class PizzaTests(unittest.TestCase):
    def setUp(self):
        self.profile = logic.new_profile("x")
        self.kitchen = logic.PizzaKitchen(self.profile, random.Random(5))
        self.draw = iter([logic.mul(3, 4), logic.Question("div", 30, 6), logic.Question("part", 3, 4, 20),
                          logic.Question("equiv", 1, 2, 8)] * 100).__next__

    def test_orders_fit_and_follow_sauce_cheese_toppings(self):
        k = self.kitchen
        for max_steps in (1, 2, 4, None):
            for _ in range(30):
                k.new_order(self.draw, max_steps)
                expected = ([k.sauce] if k.sauce else []) + (["cheese"] if k.cheese else []) + k.toppings
                self.assertEqual(k.steps, expected)
                self.assertTrue(1 <= len(k.toppings) <= 2)
                self.assertTrue(max_steps is None or len(k.steps) <= max_steps)

    def test_upfront_price_covers_ingredients_and_leftover_is_profit(self):
        k = self.kitchen
        k.new_order(self.draw)
        cost = sum(logic.pizza_cost(q) for q in k.questions)
        self.assertEqual(k.price, cost + logic.PIZZA_TIP_BASE + cost // 4)
        k.missed()
        while not k.is_ready():
            k.buy()
        self.assertEqual(k.cash, k.price - cost)
        self.assertEqual(k.deliver(), k.price - cost)
        self.assertEqual(self.profile["coins"], k.price - cost)
        self.assertFalse(k.has_order())


class HomeTests(unittest.TestCase):
    def setUp(self):
        self.profile = logic.new_profile("x")
        self.day = datetime.date(2026, 12, 7)

    def test_vitals_drop_with_time_and_sleep_restores_energy(self):
        p = self.profile
        p["vitals"]["energy"] = 10
        self.assertFalse(logic.update_vitals(p, now=1000.0, today=self.day))
        self.assertTrue(logic.update_vitals(p, now=1000.0 + 10 * 3600, today=self.day + datetime.timedelta(1)))
        self.assertEqual(p["vitals"]["food"], 100 - 10 * logic.VITAL_DECAY_PER_HOUR["food"])
        self.assertEqual(p["vitals"]["energy"], logic.SLEEP_ENERGY_NO_BED)
        p["home"]["bed"] = "bed_blue"
        p["vitals"]["energy"] = 10
        logic.update_vitals(p, now=1000.0 + 40 * 3600, today=self.day + datetime.timedelta(2))
        self.assertEqual(p["vitals"]["energy"], 100)
        self.assertEqual(p["vitals"]["drink"], 0)

    def test_market_food_needs_coins_and_hunger(self):
        p = self.profile
        self.assertEqual(logic.buy_market_item(p, "pizza"), "full")
        p["vitals"]["food"] = 30
        self.assertEqual(logic.buy_market_item(p, "pizza"), "poor")
        p["coins"] = 25
        self.assertEqual(logic.buy_market_item(p, "pizza"), "ok")
        self.assertEqual((p["coins"], p["vitals"]["food"]), (5, 80))

    def test_buy_furniture_fills_free_slot_then_can_move(self):
        p = self.profile
        p["coins"] = 100
        self.assertEqual(logic.buy_furniture(p, "plant_cactus"), "plant_a")
        self.assertFalse(logic.buy_furniture(p, "plant_cactus"))
        self.assertTrue(logic.place_furniture(p, "plant_b", "plant_cactus"))
        self.assertIsNone(p["home"]["plant_a"])
        self.assertFalse(logic.place_furniture(p, "bed", "plant_cactus"))
        self.assertFalse(logic.place_furniture(p, "sofa", "sofa_green"))
        self.assertEqual(p["coins"], 85)

    def test_challenges_complete_once_and_renew(self):
        p = self.profile
        ch = logic.ensure_challenges(p, self.day)
        ch["daily"].update(kind="correct", target=15)
        stats = {"correct": 10, "by_table": {}, "by_topic": {}, "best_streak": 3, "pizzas": 0, "perfect": False,
                 "review": 0}
        self.assertEqual(logic.update_challenges(p, stats, self.day), [])
        done = logic.update_challenges(p, stats, self.day)
        self.assertEqual(done[0][1], logic.CHALLENGE_REWARD["daily"])
        self.assertEqual(logic.update_challenges(p, stats, self.day), [])
        logic.ensure_challenges(p, self.day + datetime.timedelta(1))
        self.assertFalse(p["challenges"]["daily"]["done"])

    def test_topics_challenge_needs_every_topic(self):
        p = self.profile
        rng = random.Random(6)
        for topic in (logic.TOPIC_MUL, logic.TOPIC_DIV, logic.TOPIC_FRAC, logic.TOPIC_MIX):
            ch = p["challenges"].get("topics")
            self.assertFalse(ch and ch["done"])
            for _ in range(2):
                rnd = logic.Round(p, logic.MODE_TIME, rng=rng, topic=topic)
                for _ in range(logic.TOPICS_PER_TOPIC // 2 + 3):
                    play(rnd)
                rewards = rnd.finish(today=self.day)["rewards"]
            self.assertEqual(p["challenges"]["topics"]["by_topic"][topic], logic.TOPICS_PER_TOPIC)
        self.assertTrue(p["challenges"]["topics"]["done"])
        self.assertIn(("אתגר הנושאים הושלם!", logic.CHALLENGE_REWARD["topics"]), rewards)

    def test_day_streak_reward_grows(self):
        self.assertLess(logic.day_streak_reward(1), logic.day_streak_reward(3))
        self.assertGreater(logic.day_streak_reward(7), logic.day_streak_reward(8))


class WheelAndPetTests(unittest.TestCase):
    def setUp(self):
        self.profile = logic.new_profile("x")
        self.day = datetime.date(2026, 12, 7)

    def test_wheel_spins_once_a_day_and_pays(self):
        p = self.profile
        p["vitals"] = {key: 10 for key in p["vitals"]}
        index = logic.spin_wheel(p, self.day, random.Random(3))
        prize = logic.WHEEL_PRIZES[index]
        self.assertEqual(p["coins"], prize.get("coins", 0))
        if "effects" in prize:
            key, amount = next(iter(prize["effects"].items()))
            self.assertEqual(p["vitals"][key], 10 + amount)
        self.assertIsNone(logic.spin_wheel(p, self.day))
        self.assertIsNotNone(logic.spin_wheel(p, self.day + datetime.timedelta(1)))

    def test_pet_needs_day_streak_then_coins(self):
        p = self.profile
        p["coins"] = 1000
        self.assertEqual(logic.pet_status(p, "cat"), "locked")
        self.assertFalse(logic.buy_pet(p, "cat"))
        p["best_day_streak"] = 3
        p["coins"] = 100
        self.assertEqual(logic.pet_status(p, "cat"), "poor")
        p["coins"] = 1000
        self.assertTrue(logic.buy_pet(p, "cat"))
        self.assertEqual((p["pet"], p["coins"]), ("cat", 700))
        self.assertEqual(logic.pet_status(p, "dog"), "locked")

    def test_best_day_streak_survives_a_broken_streak(self):
        p = self.profile
        for day in (1, 2, 3, 5):
            rnd = logic.Round(p, logic.MODE_LEVEL, 0, rng=random.Random(day))
            rnd.finish(today=datetime.date(2026, 12, day))
        self.assertEqual((p["day_streak"], p["best_day_streak"]), (1, 3))

    def test_pet_keeps_the_dragon_from_getting_bored(self):
        lonely, happy = logic.new_profile("a"), logic.new_profile("b")
        happy["pets"] = ["cat"]
        for p in (lonely, happy):
            logic.update_vitals(p, now=0.0, today=self.day)
            logic.update_vitals(p, now=10 * 3600.0, today=self.day)
        self.assertGreater(happy["vitals"]["fun"], lonely["vitals"]["fun"])

    def test_summary_splits_open_and_fixed_mistakes(self):
        p = logic.new_profile("a")
        p["facts"] = {"3x7": {"box": 0, "right": 1, "wrong": 2}, "6x8": {"box": 3, "right": 4, "wrong": 1},
                      "2x2": {"box": 4, "right": 5, "wrong": 0}}
        p["total_correct"], p["total_answered"] = 3, 4
        s = logic.profile_summary(p)
        self.assertEqual(s["open_mistakes"], [logic.Question("mul", 3, 7).text()])
        self.assertEqual(s["fixed_mistakes"], [logic.Question("mul", 6, 8).text()])
        self.assertEqual((s["accuracy"], s["mastered"]), (75, 2))

if __name__ == "__main__":
    unittest.main()

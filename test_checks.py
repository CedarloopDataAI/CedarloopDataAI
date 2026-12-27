import itertools
import math
import random
import unittest

from check import Yard, inspect, read


class Checks(unittest.TestCase):
    def test_deliveries(self):
        for n, k in ((20, 4), (80, 9)):
            yard, plans, lower, upper, _ = inspect(n)
            self.assertEqual(k, yard.trips)
            self.assertTrue(all(len(p["routes"]) == k for p in plans))
            self.assertLess(upper * 100, lower * 101)
            self.assertLess(plans[-1]["ceil"], plans[1]["floor"])
            self.assertLess(plans[1]["ceil"], plans[0]["floor"])

    def test_reject_record_edits(self):
        y = Yard(read("input20.csv"), 24)
        for column, value in [
            ("trip", "0"),
            ("id", "North Yard"),
            ("x_km", "1"),
            ("y_km", "1"),
            ("sequence", "3"),
            ("drop_units", "1"),
            ("units_after_stop", "0"),
            ("leg_km", "0"),
            ("trip_km_to_here", "0"),
        ]:
            rows = read("best20.csv")
            rows[1][column] = value
            with self.subTest(column=column), self.assertRaises(ValueError):
                y.check_plan(rows)

    def test_reject_broken_trip(self):
        y = Yard(read("input20.csv"), 24)
        for wrong in (read("plan20.csv")[:-1], read("plan20.csv")[1:]):
            with self.assertRaises(ValueError):
                y.check_plan(wrong)
        with self.assertRaises(ValueError):
            Yard(read("input20.csv"), 23).check_plan(read("best20.csv"))
        with self.assertRaises(ValueError):
            y.check_plan(read("best20.csv"), nearest=True)

    def test_reject_overstatement(self):
        y = Yard(read("input20.csv"), 24)
        for index, value in [(0, "-1"), (0, "1000000000"), (3, "500000000")]:
            credits = read("bounds20.csv")
            credits[index]["millimetres"] = value
            with self.assertRaises(ValueError):
                y.lower_bound(credits)

    def test_reject_bad_groups(self):
        y = Yard(read("input80.csv"), 42)
        for field in ["ids", "debit_mm"]:
            charges = read("triples80.csv")
            charges[0][field] = "N01 N01 N02" if field == "ids" else "-1"
            with self.assertRaises(ValueError):
                y.lower_bound(read("bounds80.csv"), read("regions80.csv"), charges)
        zones = read("regions80.csv")
        zones[0]["crossing_mm"] = "-1"
        with self.assertRaises(ValueError):
            y.lower_bound(read("bounds80.csv"), zones)

    def test_suffix_pruning_against_exhaustive_search(self):
        # Compare to unpruned enumeration on small grids, including
        # certificates one millimetre beyond their best valid trip price.
        rng = random.Random(3391)
        for case in range(72):
            rows = [{"id": "O", "x_km": "0", "y_km": "0", "demand": "0"}]
            for i in range(6):
                rows.append(
                    {
                        "id": str(i + 1),
                        "x_km": rng.randrange(1, 9),
                        "y_km": rng.randrange(-5, 6),
                        "demand": rng.randrange(1, 5),
                    }
                )
            y = Yard(rows, 8)
            c = list(y.customers)
            A = [set(rng.sample(c, 4)) for _ in range(2)]
            B = [set(rng.sample(c, 3)) for _ in range(3)]
            regions = [{"ids": " ".join(map(str, s)), "crossing_mm": 877001} for s in A]
            triples = [{"ids": " ".join(map(str, s)), "debit_mm": 519343} for s in B]
            price = [{"id": str(i), "millimetres": rng.randrange(-1300000, 2100000)} for i in c]
            least = math.inf
            for k in range(1, 7):
                for p in itertools.permutations(c, k):
                    if sum(y.d[i] for i in p) > 8:
                        continue
                    value = sum(y.floor[i][j] for i, j in zip((0,) + p, p + (0,)))
                    for s in A:
                        value -= 877001 * sum(
                            (i in s) != (j in s) for i, j in zip((0,) + p, p + (0,))
                        )
                    value -= sum(price[i - 1]["millimetres"] for i in p)
                    value += 519343 * sum(len(s.intersection(p)) >= 2 for s in B)
                    least = min(least, value)
            # Some instances already have a violating trip before adding a trip price.
            if least < 0:
                with self.assertRaises(ValueError):
                    y.lower_bound([{"id": "#trip", "millimetres": 0}] + price, regions, triples)
                continue
            y.lower_bound([{"id": "#trip", "millimetres": least}] + price, regions, triples)
            with self.assertRaises(ValueError):
                y.lower_bound([{"id": "#trip", "millimetres": least + 1}] + price, regions, triples)

    def test_trip_enumeration_and_cover_against_direct_partition(self):
        from eighty import covers

        # Six small customers. Allow zero and repeated edge costs, exact
        # capacity, overlapping regions, positive and unused triple debits.
        rows = [
            {"id": str(i), "x_km": x, "y_km": y, "demand": d}
            for i, (x, y, d) in enumerate(
                [(0, 0, 0), (1, 1, 2), (1, 1, 2), (2, 1, 2), (3, 1, 1), (1, 3, 3), (2, 4, 1)]
            )
        ]
        yard = Yard(rows, 5)
        regions = [
            {"ids": "1 2 4 5", "crossing_mm": 112357},
            {"ids": "2 3 6", "crossing_mm": 80003},
        ]
        penalties = [{"ids": "1 2 3", "debit_mm": 151201}, {"ids": "1 2 6", "debit_mm": 901}]
        price = [{"id": "#trip", "millimetres": 0}] + [
            {"id": str(i), "millimetres": 740777} for i in yard.customers
        ]
        zones = [({1, 2, 4, 5}, 112357), ({2, 3, 6}, 80003)]
        triples = [(sum(1 << i for i in g), v) for g, v in [((1, 2, 3), 151201), ((1, 2, 6), 901)]]
        # The slow enumeration uses only floor distances and no credits.
        offers = []
        for n in range(1, 6):
            for p in itertools.permutations(yard.customers, n):
                if p[0] <= p[-1] and sum(yard.d[i] for i in p) <= yard.cap:
                    offers.append((sum(yard.floor[i][j] for i, j in zip((0,) + p, p + (0,))), p))
        direct = []

        def brute(left, value, plan):
            if not left:
                direct.append((value, tuple(sorted(plan))))
                return
            for cost, path in offers:
                if min(left) in path and left.issuperset(path):
                    brute(left.difference(path), value + cost, plan + [path])

        brute(set(yard.customers), 0, [])
        first = min(v for v, p in direct)
        for upper in (first - 1, first, first + 1000000, max(v for v, p in direct)):
            eligible = []
            lo, _ = yard.lower_bound(
                price,
                regions,
                penalties,
                upper=upper,
                collect=lambda s, p, record=eligible: record.append((s, p)),
            )
            found, _ = covers(yard, eligible, upper - lo, zones, triples)
            self.assertEqual(sorted(found), sorted(p for v, p in direct if v <= upper))


if __name__ == "__main__":
    unittest.main()

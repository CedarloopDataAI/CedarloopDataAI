"""Check a route and a lower bound. Standard library, no optimizer, no network."""

import csv
import itertools
import math
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
MM = 1_000_000  # per kilometre


def require(test, detail):
    if not test:
        raise ValueError(detail)


def read(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def mm(value):
    x = Decimal(value) * MM
    require(x == int(x), "coordinates must be on a millimetre grid")
    return int(x)


class Yard:
    def __init__(self, rows, capacity):
        self.labels = [r["id"] for r in rows]
        self.number = {name: i for i, name in enumerate(self.labels)}
        require(len(rows) == len(self.number) > 1, "duplicate or missing stop")
        require("#trip" not in self.number, "reserved name")
        self.cap = capacity
        self.xy = [(mm(r["x_km"]), mm(r["y_km"])) for r in rows]
        self.d = [int(r["demand"]) for r in rows]
        require(self.d[0] == 0 and all(0 < q <= capacity for q in self.d[1:]), "bad demand")
        self.customers = range(1, len(rows))
        self.trips = (sum(self.d) + capacity - 1) // capacity
        self.square = [[(x - u) ** 2 + (y - v) ** 2 for u, v in self.xy] for x, y in self.xy]
        self.floor = [[math.isqrt(v) for v in row] for row in self.square]
        self.ceil = [
            [k + int(k * k != v) for k, v in zip(lo, row)]
            for lo, row in zip(self.floor, self.square)
        ]

    def check_plan(self, rows, nearest=False):
        """Check exact coverage, capacity and each printed number."""
        todo = list(self.customers)
        lower = upper = count = 0
        total = Decimal(0)
        paths = []
        for count, (t, block) in enumerate(itertools.groupby(rows, lambda r: r["trip"]), 1):
            trip = list(block)
            ids = [self.number[r["id"]] for r in trip]
            require(int(t) == count and len(ids) >= 3, "missing trip or empty route")
            require(ids[:1] == ids[-1:] == [0] and 0 not in ids[1:-1], "depot")
            remaining = sum(self.d[i] for i in ids)
            require(remaining <= self.cap, "overloaded")
            room = self.cap
            subtotal = Decimal(0)
            prev = 0
            for j, (i, row) in enumerate(zip(ids, trip)):
                require(int(row["sequence"]) == j, "sequence")
                require(self.xy[i] == (mm(row["x_km"]), mm(row["y_km"])), "coordinate")
                require(self.d[i] == int(row["drop_units"]), "drop")
                if j and nearest:
                    feasible = (z for z in todo if self.d[z] <= room)
                    pick = min(feasible, key=lambda z: self.square[prev][z], default=0)
                    require(i == pick, "nearest available stop")
                if i:
                    require(i in todo, "duplicate delivery")
                    todo.remove(i)
                remaining -= self.d[i]
                room -= self.d[i]
                require(remaining == int(row["units_after_stop"]), "vehicle contents")
                leg = Decimal(self.square[prev][i]).sqrt() / MM
                subtotal += leg
                # Seven printed decimals. These numbers are never used for bounds.
                for key, value in (("leg_km", leg), ("trip_km_to_here", subtotal)):
                    require(abs(value - Decimal(row[key])) <= Decimal("5.001e-8"), key)
                lower += self.floor[prev][i]
                upper += self.ceil[prev][i]
                prev = i
            require(remaining == 0, "returned with freight")
            total += subtotal
            paths.append(ids)
        require(count >= self.trips and not todo, "missing delivery")
        return {"km": float(total), "floor": lower, "ceil": upper, "routes": paths}

    def lower_bound(self, rows, regions=(), triples=(), *, upper=None, collect=None):
        """Verify every feasible single trip, even trips absent from the plans."""
        price = {r["id"]: int(r["millimetres"]) for r in rows}
        require(len(rows) == len(price) == len(self.labels), "duplicate or missing price")
        require(set(price) == set(self.labels[1:]) | {"#trip"}, "wrong names in certificate")
        t = price["#trip"]
        require(t >= 0, "negative trip credit")
        y = [0] + [price[name] for name in self.labels[1:]]
        clients = self.customers
        D = [line[:] for line in self.floor]
        bound = sum(y) + self.trips * t

        # A collection of customers needing more than k full trucks must
        # receive at least k+1 visits from outside it. The depot is outside.
        for row in regions:
            inside = {self.number[name] for name in row["ids"].split()}
            x = int(row["crossing_mm"])
            require(inside and 0 not in inside and x >= 0, "bad region")
            units = sum(self.d[j] for j in inside)
            bound += 2 * x * ((units + self.cap - 1) // self.cap)
            for i in range(len(D)):
                for j in range(i):
                    if (i in inside) != (j in inside):
                        D[i][j] -= x
                        D[j][i] -= x

        # At most one trip can visit two or more customers from any
        # given triple. Subtract the debit once globally and charge it
        # to a trip exactly once when the second customer is visited.
        debits = [[] for _ in D]
        for row in triples:
            group = {self.number[name] for name in row["ids"].split()}
            v = int(row["debit_mm"])
            require(len(group) == 3 and v >= 0 and 0 not in group, "bad triple")
            bound -= v
            for i in group:
                debits[i].append((sum(1 << j for j in group if j != i), v))

        # Cheapest possible completion to the depot. The relaxation may
        # repeat a customer, except for an immediate return to its predecessor.
        # Each extension uses positive capacity. Two options per state suffice.
        table, options = [], []
        for room in range(self.cap + 1):
            row, choices = [None], [None]
            for i in clients:
                candidates = [(D[i][0], 0)]
                for j in clients:
                    if i == j or self.d[j] > room:
                        continue
                    a, successor, b = table[room - self.d[j]][j]
                    tail = b if successor == i else a
                    candidates.append((D[i][j] - y[j] + tail, j))
                candidates.sort()
                choices.append([(v, j) for v, j in candidates if j])
                cost, first = candidates[0]
                second = candidates[1][0] if first else cost
                row.append((cost, first, second))
            table.append(row)
            options.append(choices)

        # A proof of a lower bound only looks for negative slack.
        # For an optimum proof, keep any trip that could occur in a
        # matching or shorter solution, including exact ties.
        budget = -1 if upper is None else upper - bound
        require(budget >= -1 and (upper is None or collect is not None), "trip budget")
        visits = 0
        path = []

        def prove(i, prev, room, slack, seen):
            nonlocal visits
            visits += 1
            a, nxt, b = table[room][i]
            if slack + (b if prev and nxt == prev else a) > budget:
                return
            require(slack + D[i][0] >= 0, "trip with excessive credits")
            if collect is not None and slack + D[i][0] <= budget and path[0] <= i:
                collect(slack + D[i][0], tuple(path))
            for tail, j in options[room][i]:
                if slack + tail > budget:
                    break
                if (seen >> j) & 1:
                    continue
                extra = sum(v for pair, v in debits[j] if (seen & pair).bit_count() == 1)
                path.append(j)
                prove(j, i, room - self.d[j], slack + D[i][j] - y[j] + extra, seen | (1 << j))
                path.pop()

        for first in clients:
            path[:] = [first]
            prove(first, 0, self.cap - self.d[first], D[0][first] - y[first] - t, 1 << first)
        return bound, visits


def inspect(n):
    yard = Yard(read(f"input{n}.csv"), {20: 24, 80: 42}[n])
    require(len(yard.customers) == n, "stop count")
    plans = [
        yard.check_plan(read(f"{name}{n}.csv"), name == "nearest")
        for name in ("nearest", "plan", "best")
    ]
    lower, calls = yard.lower_bound(
        read(f"bounds{n}.csv"),
        read("regions80.csv") if n == 80 else (),
        read("triples80.csv") if n == 80 else (),
    )
    upper = plans[-1]["ceil"]
    require(0 < lower <= upper, "inconsistent bounds")
    require(upper <= min(x["floor"] for x in plans[:2]), "no verified improvement")
    return yard, plans, lower, upper, calls


if __name__ == "__main__":
    for size in (20, 80):
        yard, plans, lo, hi, calls = inspect(size)
        print(f"{size} stops / {sum(yard.d)} units / capacity {yard.cap}")
        for label, x in zip(("nearest", "demo", "revised"), plans):
            print(f"  {label:8} {len(x['routes'])} trips  {x['km']:.9f} km")
        print(
            f"  [{lo / MM:.6f}, {hi / MM:.6f}] km  gap <= {((hi - lo) * 10000000 + lo - 1) // lo / 100000:.5f}%  prefixes {calls}"
        )

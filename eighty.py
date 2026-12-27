"""Find every cover that can still tie or beat the revised 80-stop plan."""

from bisect import bisect_right

from check import Yard, read, require


def ceildiv(x, cap):
    return (x + cap - 1) // cap


def covers(yard, trips, budget, zones, triples):
    """Enumerate partitions under the slack budget using integer bitsets."""
    trips.sort()
    cost = [v for v, p in trips]
    by_stop = [0] * len(yard.labels)
    masks = []
    for k, (_, path) in enumerate(trips):
        masks.append(sum(1 << j for j in path))
        for i in path:
            by_stop[i] |= 1 << k
    all_customers = sum(1 << i for i in yard.customers)
    # Precompute entry counts, volumes and intersections with triples.
    demand = [sum(yard.d[i] for i in region) for region, _ in zones]
    weights = [2 * x for region, x in zones]
    regions = [region for region, x in zones]
    singles, seen, loads, charges = [], [], [], []
    for k, (_, path) in enumerate(trips):
        loads.append([sum(yard.d[j] for j in path if j in r) for r in regions])
        entrances = [sum(j in r and i not in r for i, j in zip((0,) + path, path)) for r in regions]
        charges.append(sum(x * n for x, n in zip(weights, entrances)))
        once, hit = 0, 0
        for idx, (group, amount) in enumerate(triples):
            common = (group & masks[k]).bit_count()
            if common:
                hit |= 1 << idx
                if common == 1:
                    once |= 1 << idx
        singles.append(once)
        seen.append(hit)

    def needed(r):
        return sum(w * ceildiv(q, yard.cap) for w, q in zip(weights, r))

    def bits(m):
        while m:
            unit = m & -m
            yield unit.bit_length() - 1
            m -= unit

    nodes = 0
    results = []

    def visit(left, available, room, minimum, one, hit, credit, paths):
        nonlocal nodes
        nodes += 1
        if not left:
            results.append(tuple(sorted(paths)))
            return
        # A trip can only use the remaining budget, and trips are sorted.
        active = available & ((1 << bisect_right(cost, credit)) - 1)
        options = None
        length = len(trips) + 1
        for i in bits(left):
            cand = active & by_stop[i]
            if not cand:
                return
            if cand.bit_count() < length:
                length = cand.bit_count()
                options = cand
        # Each complete cover must take exactly one trip through this stop.
        for k in bits(options):
            remaining = [v - u for v, u in zip(room, loads[k])]
            new_min = needed(remaining)
            # The entry requirement falls by at most the current trip's entries.
            extra = charges[k] + new_min - minimum
            require(extra >= 0, "negative zone increment")
            balance = credit - cost[k] - extra
            if balance < 0:
                continue
            # Once two different trips each took one member of this triple,
            # no future trip can contain two. Its unused debit becomes fixed.
            for idx in bits(one & singles[k]):
                balance -= triples[idx][1]
            if balance < 0:
                continue
            pending = (one & ~seen[k]) | (singles[k] & ~hit)
            route = trips[k][1]
            allowed = active
            for j in route:
                allowed &= ~by_stop[j]
            visit(
                left ^ masks[k],
                allowed,
                remaining,
                new_min,
                pending,
                hit | seen[k],
                balance,
                paths + [route],
            )

    visit(all_customers, (1 << len(trips)) - 1, demand, needed(demand), 0, 0, budget, [])
    return results, nodes


def unique():
    yard = Yard(read("input80.csv"), 42)
    plan = yard.check_plan(read("best80.csv"))
    groups = read("regions80.csv")
    penalties = read("triples80.csv")
    trips = []
    upper = plan["ceil"]
    bound, count = yard.lower_bound(
        read("bounds80.csv"),
        groups,
        penalties,
        upper=upper,
        collect=lambda v, p: trips.append((v, p)),
    )
    require(0 < bound <= upper, "invalid budget")
    print(f"{count:,} prefixes. {len(trips):,} eligible undirected trips.", flush=True)

    def group(r):
        return {yard.number[s] for s in r["ids"].split()}

    zones = [(group(r), int(r["crossing_mm"])) for r in groups]
    triples = [(sum(1 << i for i in group(r)), int(r["debit_mm"])) for r in penalties]
    results, states = covers(yard, trips, upper - bound, zones, triples)
    reference = tuple(sorted(min(tuple(p[1:-1]), tuple(p[-2:0:-1])) for p in plan["routes"]))
    require(results == [reference], "different cover or no matching reference")
    print(f"{states:,} partial covers. Only the revised 80-stop plan can match this ceiling.")


if __name__ == "__main__":
    unique()

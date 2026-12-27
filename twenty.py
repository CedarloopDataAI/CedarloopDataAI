"""Prove the optimum of the 20-stop example, up to route order and reversal."""

from check import inspect, read, require


def unique():
    yard, plans, bound, upper, _ = inspect(20)
    price = {r["id"]: int(r["millimetres"]) for r in read("bounds20.csv")}
    allowance = [0] + [price[name] for name in yard.labels[1:]]
    trip = price["#trip"]
    # In any solution no longer than ours, the sum of nonnegative trip
    # slacks (floored cost less allowances) cannot exceed the global gap.
    gap = upper - bound
    edges = yard.floor
    close = set()
    count = 0

    def visit(path, used, slack):
        nonlocal count
        if path:
            count += 1
            slack_home = slack + edges[path[-1]][0]
            require(slack_home >= 0, "negative slack")
            if slack_home <= gap:
                close.add(min(path, path[::-1]))
        prev = path[-1] if path else 0
        for j in yard.customers:
            load = used + yard.d[j]
            if j not in path and load <= yard.cap:
                visit(path + (j,), load, slack + edges[prev][j] - allowance[j])

    visit((), 0, -trip)
    target = {min(tuple(p[1:-1]), tuple(p[-2:0:-1])) for p in plans[-1]["routes"]}
    possible = []

    def cover(left, chosen):
        if not left:
            possible.append(chosen)
            return
        pivot = min(left)
        for p in close:
            if pivot in p and left.issuperset(p):
                cover(left.difference(p), chosen | {p})

    cover(set(yard.customers), set())
    require(possible == [target], "alternative cover or missing reference")
    print(f"Checked {count:,} directed trips. {len(close)} undirected trips within {gap} mm.")
    print("Only one cover can match or improve the revised 20-stop plan.")


if __name__ == "__main__":
    unique()

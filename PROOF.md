# A receipt for a shortest route

In the [nearest-stop export](nearest80.csv), the driver reaches N10 on trip nine with room for 12 units. N03 fits, but it is **16.052 km** away. The [new plan](best80.csv) serves those stops on trips four and six. Its longest customer-to-customer leg is 4.799 km.

The question is whether a different set of routes could save another metre. We can answer it for these two inputs without trusting the program that generated the plans.

## The problem being checked

The first CSV row after the header is the depot. Every other row is a distinct stop with a positive, indivisible load. Visit each exactly once, serve the entire load, return to the depot at the end of each trip and reload there. Minimize total straight-line distance. A vehicle can make as many trips as needed. Trips can be reversed or reordered. No transfer costs, time windows, road restrictions or fixed truck fees apply.

[check.py](check.py) reads the decimal coordinates as whole millimetres. Given the squared length of a leg, the integer square root gives a lower bound. Add one millimetre unless the square is exact to get an upper bound. For a plan, sum these bounds over all legs. Printed kilometre totals are checked against independently computed decimal lengths. They play no role in eliminating routes.

| Instance | Verified lower bound for every plan, mm | Upper bound for published plan, mm | Budget, mm |
|---|---:|---:|---:|
| 20 stops | 101,675,010 | 101,675,075 | 65 |
| 80 stops | 217,750,524 | 218,818,614 | 1,068,090 |

The gaps in this table are the budgets **before** enumeration. In both cases we can close the gap by showing that only one set of trips can fit the budget.

## A lower bound that can be checked trip by trip

Here is how the numbers in the certificate fit together. All the values below are integers in millimetres.

1. Give each customer a credit from [bounds20.csv](bounds20.csv) or [bounds80.csv](bounds80.csv). Every complete plan earns each credit once. The files also support a nonnegative credit per trip, set to zero in these examples.
2. For each [region](regions80.csv), count a credit every time a leg crosses its boundary in either direction. A region is just a set of stops. It excludes the depot. A region requiring 85 units, for example, needs at least three visits with capacity 42. Each visit entails an entry and an exit. Its guaranteed credit is at least six times the crossing value. Count a region's required visits as its total demand divided by capacity, rounded up. Regions can overlap.
3. Apply a [debit](triples80.csv) when a trip contains at least two stops of a given triple. At most one trip in a plan can do so. Subtract the debit once globally even if the three stops ultimately travel in three separate trips. Only the larger grid uses regions and triples.

For a single trip define **slack** as its sum of leg floors, minus customer, trip and crossing credits, plus any triggered debits. The verifier checks that every feasible trip has nonnegative slack. The sum of all customer credits plus guaranteed trip and crossing credits minus all possible debits then gives a valid global lower bound.

### Why the search can skip whole families of trips

The lower-bound test tries to find even one trip with negative slack. For the final enumeration it keeps every trip with slack up to the budget. It explores paths in integer units of remaining vehicle capacity.

For each partial trip, the verifier uses an optimistic cost to finish. It allows revisiting a customer later in the trip, forbids an immediate reversal from a customer to the preceding customer, and ignores *future* debits. Returning directly to the depot remains possible. The true route must be elementary, so allowing extra walks and omitting nonnegative future debits can only lower this estimate.

The suffix table is filled in order of increasing capacity. Each extension consumes at least one unit. For each destination and capacity the table retains the two least-cost choices with different next stops. A specified predecessor rules out at most one of those choices. Crossing credits are included even in the relaxed calculation. This remains valid if an adjusted edge costs less than zero.

When testing real paths, the search excludes every previously served stop and adds a triple's debit upon visiting its second member. If the current slack plus the optimistic cost exceeds the budget, no continuation can help. A trip and its reverse have the same slack. We keep the orientation with the lower input index first.

## Ruling out all competing plans

For any feasible plan, the following accounting identity holds.

```text
sum of leg floors − global lower bound
  = sum of trip slacks
  + credits from crossings beyond the guaranteed minimum
  + credits from trips beyond the guaranteed minimum
  + unused triple debits
```

Every term on the right is nonnegative. A plan at least as short as the published one must have a sum of leg floors no larger than the published upper bound. Hence **each** of its trips must have slack within the budget, and their total slack plus the other charges must fit.

- [twenty.py](twenty.py) also checks the small case by direct enumeration of **3,291,040** directed trips. Only 15 undirected trips remain within 65 mm. There is exactly one way to cover all stops with those trips.
- [eighty.py](eighty.py) examines **6,605,746** prefixes, keeping **19,153** undirected trips. It chooses an uncovered stop with the fewest compatible trips and tries every one of them. The search deletes trips that overlap a chosen trip and charges slack as it goes.

For each region, the larger search tracks crossings already earned plus the minimum required by the undelivered load. A new trip cannot reduce this total, since the amount it takes from the region is at most the capacity times its number of visits. For a triple, if two separate trips have each taken one member, no later trip can take two. The unused debit becomes unavoidable. These two checks only prune branches that already exceed the budget.

The 80-stop search visits **16,063** cover states, including the empty and complete states. There is exactly one complete set left, and the program compares its ordered paths with the published CSV. The upper bound exceeds that set's sum of leg floors by 87 mm. The uniqueness proof applies to true Euclidean lengths, since every shorter plan or exact tie would have survived the same rounding tests. It treats reversing a trip or permuting trips as the same plan.

## Origin and reproducibility

Cedarloop Data AI used OpenAI Codex to generate synthetic grids and build these checks. The `input`, `plan` and `nearest` files come from [North Yard](https://cedarloop-dispatch.beacon.host/). The nearest heuristic chooses the closest remaining customer that fits, breaking a tie by input order. The two `best` files come from an additional offline search. PyVRP 0.14.1 proposed trips. HiGHS 1.16.1 selected a better 80-stop cover from a limited pool and helped fit the numerical credits using linear programs. A limited pool alone cannot establish global optimality. This repository contains the witnesses and their verifier. The original search and its solvers are unnecessary for the proof.

The checks build on familiar ideas from [route relaxation](https://backend.orbit.dtu.dk/ws/files/102382508/New_Route_Relaxation_and_Pricing_Strategies_for_the_Vehicle_Routing_Problem.pdf#page=10), [rounded capacity inequalities](https://optimization-online.org/wp-content/uploads/2018/09/6813.pdf#page=15) and [subset-row inequalities](https://researchprofiles.ku.dk/en/publications/subset-row-inequalities-applied-to-the-vehicle-routing-problem-wi/). The CSVs define the exact instances and weights. The numerical certificates are specific to those inputs.

The tests include a comparison against direct enumeration on small random grids, plus deliberate edits to loads, coordinates, distances and proof weights. Run `python3 draw.py` to regenerate the [map](trips.svg). Reordering the source rows can change the nearest heuristic when distances tie.

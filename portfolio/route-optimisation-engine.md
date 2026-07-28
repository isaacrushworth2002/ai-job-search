# Routing field engineers across the country: a vehicle-routing engine

*A short engineering case study. Written up from my own design notes; the production code is proprietary, so this describes the approach and the decisions, not the source. All examples are generalised, no customer data.*

## The problem

A field-service platform needs to plan how a small team of engineers visits many locations spread across the country. A planner takes a set of locations (each with a service duration), a home base, and a set of constraints, working-hours windows, a maximum number of days per trip, allowable weekdays, and returns a plan: which trips to run, which locations each trip covers and in what order, and where to stop overnight on multi-day trips. The goal is to minimise total driving while respecting every constraint.

This is a vehicle-routing problem, and the realistic version of it is genuinely hard: it's a multi-period VRP with time windows (NP-hard), with the added twist that a single trip can span several days with overnight stops in between.

## Modelling it

I modelled it as a **Multi-Period Vehicle Routing Problem with Time Windows** and solved it with Google OR-Tools' routing library. Each trip is one "vehicle" with the base as both start and end depot; the solver decides which locations each vehicle serves and in what order, and leaves unused vehicles empty (so it naturally minimises trip count when locations cluster).

The non-obvious part is **multi-day trips**. The instinct is to model each day as a separate solve, or each day as a separate vehicle. Both are wrong here. Instead, one vehicle *is* one trip, and days are partitions of that vehicle's single timeline, realised with two OR-Tools dimensions:

- a **time dimension** accumulating elapsed time across the whole route from the base, and
- a **day-internal-time dimension** that resets at each day boundary and is capped at the length of a working day.

Day boundaries are solver "break" intervals that consume no service time but force a rest between consecutive days. The number of breaks per vehicle is `max_days_per_trip − 1`, and the solver decides how many it actually uses, i.e. how many days each trip spans. That single idea, days as break-separated segments of one vehicle's timeline, is what makes the whole thing tractable inside one solve.

## Deciding what *not* to put in the solver

Where to stop overnight is **computed after the solve**, not chosen by it: the geographic midpoint between the last stop of one day and the first stop of the next, reverse-geocoded to a nearby town. The obvious alternative, letting the solver pick from a candidate set of accommodation locations, was rejected for v1 for three reasons:

1. **Candidate enumeration bloats the model.** Nearest-N-towns per stop, crossed with neighbouring stops, explodes the solver's variable count.
2. **The coupling is awkward.** An overnight chosen for the end of one day is also the start of the next, so the solver must satisfy drive-time constraints in both directions, less idiomatic than the multi-day-vehicle setup.
3. **Failure modes should be legible.** The midpoint heuristic is occasionally wrong (it can land in a lake), but the user reads "near {odd place}" and immediately knows to override it. A subtly-wrong solver-chosen overnight is *harder* to catch. Validate the concept first, and let the output degrade in a way a human can see.

The response contract was designed so a future version can graduate to solver-chosen overnights without any change for callers, only the value of one label improves.

## The part most people forget: the cost of the distance matrix

The solver needs an all-pairs travel-time matrix, and that matrix is bought from a mapping API billed **per element** (`sources × destinations`). At the planner's cap that's thousands of elements per plan, and the naive in-memory cache dies with the worker process, so every cold plan re-buys its entire matrix even though the drive time between two fixed points never changes. Left alone, cost spirals the moment the planner sees real use.

So I added a **persistent, coordinate-keyed travel-time cache** that asks the mapping API only for the pairs it has never seen. Three decisions in it are worth calling out because they're the difference between a cache that works and one that quietly doesn't:

- **Fetch only the missing pairs, not the whole matrix.** A naive persistent cache that re-buys the full matrix on any miss keeps paying forever, because real workloads constantly vary the *combination* of a fixed universe of locations. Fetching just the new row/column (plus a follow-up for interior gaps) means the table converges on the finite universe of pairs and then every plan is a free cache hit.
- **Integer-scaled coordinate keys.** The key is latitude/longitude × 100,000 stored as integers, not floats. A float key is a silent-miss hazard: store a coordinate rounded differently and it never matches on read, so the cache quietly re-buys and accumulates near-duplicate rows with no error to catch it. Integer scaling makes equality exact and *forces* the rounding by construction. It's the same discipline as storing money in integer pennies.
- **No expiry, no tenant scope.** A drive time between two coordinates is a universal physical fact, not per-customer data and not something that goes stale against a solver reasoning in whole minutes, so a TTL would only throw away paid-for data to re-buy near-identical values.

## Keeping the hard part reusable

The whole planner lives as a **self-contained package with its own vocabulary** (Plan, Trip, Day, Stop, Base, Overnight), deliberately decoupled from the surrounding application. Nothing inside it imports from the rest of the system; the only seam is a thin HTTP adapter that translates requests in and returns the planner's output verbatim. The travel-time cache, which needs a database, lives *outside* that boundary as just another map-provider implementation, so the core stays a pure function you can test with a stub provider and no database at all.

That boundary earns its keep two ways: the planner is tested with plain address fixtures and deterministic stub matrices (no DB, no auth, no domain fixtures), and the same engine can serve other routing problems (dispatch, audit-cadence routing, coverage routing) without knowing anything about the domain it happens to be invoked from today.

## What I'd do next

- Graduate overnights from the midpoint heuristic to solver-chosen locations over a candidate set, no contract change required.
- Per-stop time windows (individual appointment slots), which the model already has a clean insertion point for.
- Swap the objective (minimise trips, or minimise calendar days, or a weighted multi-objective) by writing a new cost callback, not by rewriting the solver.

## Why I'm proud of this one

It's a hard problem solved deliberately rather than a bug patched in hindsight. The interesting decisions weren't "which library", they were *what to model and what to keep out of the model*: multi-day trips as one vehicle, overnights as a post-solve heuristic with a legible failure mode, and a distance-matrix cache whose correctness hinges on an integer key. And it was built to be reused and tested from the first commit, not refactored into shape later.

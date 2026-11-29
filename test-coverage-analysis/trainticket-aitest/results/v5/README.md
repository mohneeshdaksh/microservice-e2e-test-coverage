# Test coverage of the v5 Qwen API tests on train-ticket-aitest

**Corrected version.** It replaces the report sent earlier.

## What was corrected

One of our tracing lists for the auth service named the same class twice. The tracing agent kept only the second entry, so three methods of `AuthUserController` (`getToken`, `getAllUser`, `deleteUserById`) were never recorded, although they ran. We found this by comparing the traces with JaCoCo. The list is fixed and A and B were run again on fresh databases. Compared with the earlier runs, request by request, **only auth-service results differ**: 3 methods added, and call links now go through the controller. A is identical. Statuses, entities, database operations and branch results are unchanged.

| Figure (A+B unless stated) | Sent earlier | Corrected |
|---|---|---|
| Method coverage, 3 layers (of 1,705) | 16.3% (278) | **16.5% (281)** |
| Method coverage, all traceable (of 2,360) | 12.8% (301) | **12.9% (304)** |
| Method coverage, reachable from any endpoint (of 914) | 30.3% (277) | **30.6% (280)** |
| Method coverage, behind reached controllers | 272/401 = 67.8% | **280/410 = 68.3%** |
| Controller methods (of 363) | 103 (28.4%) | **106 (29.2%)** |
| Call edges (of 2,311) | 12.4% (286) | **12.5% (289)** |
| Delete repository operations behind reached controllers | 3/17 | **4/18** |
| Auth service method coverage | 58.8% | **76.5%** |
| Should-be-allowed requests that reach a controller | 153/192 (80%) | **158/192 (82%)** |
| Scenarios where no request reaches a controller | 13 | **10** |
| Reachable but not executed methods | 145 | **146** |

## What was run

- **System:** `cloudhubs/train-ticket-aitest` at `a84716f160`, runner `cloudhubs/aitest-scripts` at `c85885e898`, full telemetry stack on the Azure VM.
- **Tests:** set **A** = the 13 regenerated scenarios (52 requests); set **B** = the 84 breadth scenarios (341 requests, in `run-order.txt` order); **A+B** = the whole suite (97 scenarios, 393 requests).
- **Each set started from a fresh database**, and each was run twice.
- **Reproduction:** all **393 of 393** HTTP statuses match the team's result files, including the same 4 (A) and 48 (B) cases not passed. The first two rounds were identical item by item (executed methods for every request, call edges, entities, database operations, branches). The figures below come from a third run with the corrected tracing list, which differs from them only in the auth service. In the runs with the corrected list, no controller or service method that JaCoCo saw run is missing from the traces, apart from methods that logins and idle time run by themselves.
- **Measurement:** each test request carries its own trace id, so runner logins and background traffic are excluded exactly. Branch coverage comes from JaCoCo (login and idle baseline: 1 of 3,786 branch outcomes).

## Coverage

| Measure | A | B | **A+B** |
|---|---|---|---|
| Method, controller + service + repository (of 1,705) | 4.4% | 14.5% | **16.5%** (281) |
| Method, all methods the tracing can record (of 2,360) | 3.3% | 11.4% | **12.9%** (304) |
| Method, of those reachable from any endpoint (914) | 8.2% | 27.0% | **30.6%** (280) |
| Method, of those behind the controllers the tests reached | 75/158 = 47.5% | 247/329 = 75.1% | **280/410 = 68.3%** |
| Controller methods (about the endpoint level, of 363) | 24 (6.6%) | 92 (25.3%) | **106 (29.2%)** |
| Path, static call edges (of 2,311) | 3.1% | 10.7% | **12.5%** (289) |
| Path, call edges between services (of 217) | 5 (2.3%) | 9 (4.1%) | **14 (6.5%)** |
| Path, static call chains (of 2,036) | 1.1% | 4.0% | **5.2%** (105) |
| Entity, entities that have a repository (of 92) | 8.7% | 21.7% | **22.8%** (21) |

By layer for A+B: controller 106/363 (29.2%), service 135/989 (13.7%), repository 40/353 (11.3%).

## Both sides of if/else (JaCoCo, controller and service code, A+B)

| Layer | Decisions reached | Both sides tested | One side only | Branch outcomes covered |
|---|---|---|---|---|
| controller | 2 | 0 | 2 | 2/56 |
| service | 132 | 14 | 118 | 165/3730 |
| **total** | **134** (of 1,660) | **14 (10%)** | **120 (90%)** | **167/3786 (4.4%)** |

Most decisions the tests reach are exercised on one side only. Example: `ContactsServiceImpl.delete`, `if (contacts == null)`: one of its two outcomes ran.

## Data entities and CRUD

Per entity and per service: `per_service.csv`. The entity coverage inside the 15 services that had a touched entity is 21/68 = 30.9%.

Real database writes (SQL statements, not Hibernate calls):

| | A | A+B |
|---|---|---|
| Read (`SELECT`), tables | 8 | 22 |
| Create (`INSERT`), tables | 2 | 13 |
| Update (`UPDATE`), tables | 0 | 3 |
| Delete (`DELETE`), tables | 0 | 3 (4 statements) |

**Deletion.** Only 3 requests removed any row, all in set B:

- `DELETE /api/v1/users/{id}` as ADMIN (removes the user and its role rows);
- `PUT /api/v1/userservice/users` as ADMIN and as ANONYMOUS, where the update deletes the user row and inserts it again.

Repository operations behind the controllers the tests reached (A+B): retrieve 37/56 (66.1%), create/update (`save`) 12/24 (50%), delete 4/18 (22.2%). All repository operations called anywhere in the static graph: 38/230, 13/80, 4/50.

## Per service (methods, A+B)

Highest: auth 76.5%, contacts 52.1%, price 36.8%, config 33.3%, food 28.6%, rebook 27.3%, delivery 26.7%, admin 25.9%. The station service is at 0% (the gateway has no business methods). Details in `per_service.csv`.

## Test findings

- **Requests that should be allowed but never reach a controller:** 158 of 192 (82%) reach one (A 21/22, B 137/170). **10 of the 84 breadth scenarios reach no controller with any role**, so they add no coverage.
- **The 52 not-passed cases:** 35 never reach a controller and 17 do (`failing_cases.csv`, with the cause or reading from the team's result file for each).
  - "Bad test data: wrong value type" (26): 25 never reach a controller. The exception is `GET /assuranceservice/assurance/orderid/123`: the controller method does run and then fails to parse `123` as a UUID.
  - "Id is not a UUID" (5): all reach the controller.
- **Authorization hole confirmed:** anonymous `DELETE /stationservice/stations/{id}` returns 200 and the delete code runs (controller, service, repository lookup). No row was removed only because the id does not exist.
- **Over-permissive downstream confirmed:** `ROLE_USER` on `GET /executeservice/execute/execute/1` gets 200 and the whole cross-service chain runs.
- **Worth checking:** the user service rule `/api/v1/userservice/users/**` is `permitAll` (except DELETE on a single user), so an anonymous `PUT` rewrites an existing user record (SQL shows delete and insert). The tests expect this because they follow the rules, so they pass.
- **Not reached behind the tested controllers:** 146 methods (30 controller, 71 service, 45 repository; `uncovered_reachable.txt` in the repository). Some are duplicate controller copies that never run.
- **13 regenerated vs the earlier 13:** passes 46 to 48 of 52; methods by layer 2.9% to 4.4% (the earlier coverage run used a non-fresh database, so treat that difference as approximate).

## Tool fixes needed for these numbers

1. Static Analyzer: a misread `if` instruction aborted method analysis (1,293 errors).
2. Static Analyzer: compiler bridge methods in repositories created self-loops and dropped paths.
3. **Static Analyzer (new):** when RAD returned several targets, only the last one was kept. Because controllers are duplicated, the real target was dropped. The one-line fix recovered exactly the 11 predicted runtime links (paths 17,681 to 17,808).
4. RAD: two patches for Java 17 string concatenation and the runtime service resolver.
5. **Traces:** a service's incoming-request span is never exported, which broke call links between services. Links are rebuilt from the gateway's forwarding span (correct on 298 of 298 known links). 7 of 282 rebuilt links in set B had two candidates; leaving them out would change at most 5 of its 278 call edges.
6. Tracing include lists completed for three services (corrected as described at the top); JaCoCo added for branches. Constructors cannot be traced through the agent's include list.

## Corrections to the first report (first 13 tests, no auth tests)

1. **Path coverage was undercounted** (fix 5): call edges were 43/2112 (not 41) and edges between services 3/105 (not 1/105); chains 18/1838 (not 19).
2. **Entity create/update was wrong:** the earlier text said one entity was updated and none created. The database received an `INSERT` into `price_config` and no `UPDATE`: **1 created, 0 updated**. Hibernate's `merge` also inserts rows.
3. **Earlier static-side figures are superseded:** the earlier path totals and the "72.5% behind the tested controllers" were computed before analyzer fix 3. Use the figures in this report.

The earlier method and entity percentages are unaffected.

## Limits

- The static graph still misses 32 of 321 runtime call links: 14 cannot be seen from code (framework calls, lambdas, a RabbitMQ message) and 18 are HTTP calls RAD does not detect. The static side keeps **every** duplicate target, including copies that never run, which enlarges path totals.
- The paper's path termination rule is not specified; this report uses static call edges and call chains, ignores repeated calls, and reports branches separately.
- Branch coverage counts everything a service ran in the window, including runner logins (baseline: 1 outcome).
- CRUD type of repository methods is classified by name; database writes come from SQL statements.
- JaCoCo reports a method as not run if it throws before JaCoCo's first checkpoint (seen for `deleteOrder`-type methods given an invalid id); the traces do record these calls.
- One system version, one VM.

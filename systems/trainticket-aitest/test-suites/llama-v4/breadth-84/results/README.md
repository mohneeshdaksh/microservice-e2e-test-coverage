# Test coverage of the Llama v4 breadth tests on train-ticket-aitest, compared with Qwen

## Summary

- All **336 of 336** HTTP statuses match the team's result file: 303 passed, 33 not passed.
- On the same 84 scenarios, the Llama tests covered slightly more than the Qwen tests on most measures: **15.5% vs 14.5%** of methods, 11.6% vs 10.7% of call edges. Qwen covered more calls **between** services (9 vs 6).
- Coverage stays low on every dimension, and **about 90% of the if/else decisions reached were tested on one side only** (both models).
- Of the 33 failures, **14 are rejected before the endpoint code runs** because of the request body.
- Both suites run the same two authorization problems (below).
- This compares **one generated suite per model**. It does not show that one model is better in general.

## What was run

- Same system, runner, VM and method as the v5 Qwen report: `train-ticket-aitest` at `a84716f160`, `aitest-scripts` at `c85885e898`, each set from a fresh database.
- 84 scenarios (the same scenario ids as the Qwen breadth set), 336 requests. Two scenarios use a concrete id where Qwen's endpoint has `{orderId}`. We received no Llama version of the 13 regenerated scenarios.
- Llama was run three times. Two rounds were identical item by item. The figures come from a third run after fixing one tracing list (auth service; see the corrected v5 report), which differs from them only in the auth service.
- No controller or service method that JaCoCo saw run is missing from the traces, apart from methods that logins and idle time run by themselves.

## Coverage

**Qwen 84** and **Llama 84** are the like-for-like comparison. **Qwen suite** is the 13 + 84 from the v5 report. **All** is the Qwen suite plus Llama.

| Measure | Qwen 84 | **Llama 84** | Qwen suite | All |
|---|---|---|---|---|
| Method, 3 layers (of 1,705) | 14.5% (248) | **15.5% (265)** | 16.5% (281) | 17.8% (304) |
| controller (of 363) | 25.3% (92) | **27.0% (98)** | 29.2% (106) | 31.4% (114) |
| service (of 989) | 12.0% (119) | **12.9% (128)** | 13.7% (135) | 14.9% (147) |
| repository (of 353) | 10.5% (37) | **11.0% (39)** | 11.3% (40) | 12.2% (43) |
| Method, all traceable (of 2,360) | 11.4% | **12.2%** | 12.9% | 13.9% |
| Method, reachable from any endpoint (of 914) | 27.0% | **28.9%** | 30.6% | 33.2% |
| Method, behind reached controllers | 247/329 = 75.1% | **264/344 = 76.7%** | 280/410 = 68.3% | 303/430 = 70.5% |
| Path, call edges (of 2,313) | 10.7% (248) | **11.6% (268)** | 12.5% (289) | 13.7% (317) |
| Path, edges between services (of 217) | 4.1% (9) | **2.8% (6)** | 6.5% (14) | 6.5% (14) |
| Path, call chains (of 2,040) | 4.0% (82) | **4.5% (92)** | 5.1% (105) | 5.7% (117) |
| Entity, with a repository (of 92) | 21.7% (20) | **22.8% (21)** | 22.8% (21) | 23.9% (22) |
| Branch outcomes (of 3,786) | 4.1% (154) | **4.3% (164)** | at least 4.4% (167) | at least 5.0% (191) |
| Reached decisions with both sides tested | 14/123 = 11% | **12/133 = 9%** | at least 14/134 | at least 15/152 |

- "Behind reached controllers" has a different denominator in each column.
- The path totals here are 2,313 edges and 2,040 chains, slightly above the v5 report (2,311 and 2,036), because every column uses one static total that includes what any of the three sets ran. For the same reason the Qwen suite's chain figure reads 5.1% here and 5.2% there.
- For combined sets, branch results are lower bounds, because the runs are merged line by line.

## What each model covered that the other did not (84 vs 84)

| | Both | Only Qwen | Only Llama |
|---|---|---|---|
| Methods (all traced project methods) | 278 | 6 | **25** |
| Runtime call edges | 269 | 9 | **33** |
| Entities | 20 | 0 | **1** (`food.StationFoodStore`) |
| Database operation + table pairs | 35 | **4** | 1 |
| if/else lines reached | 115 | 8 | **18** |
| Scenarios reaching a controller (of 84; 5 reach none with either) | 73 | 1 | **5** |

- In 71 of the 84 scenarios both ran the same number of methods; Llama ran more in 11, Qwen in 2.
- **Controllers only Llama reached (8):**
    - assurance: `TrainController.create`
    - food: `FoodDeliveryController.createFoodDeliveryOrder`, `FoodDeliveryController.updateSeatNo`
    - food: `StationFoodController.getFoodListByStationFoodStoreId`
    - preserve: `OrderOtherController.saveOrderInfo`, `OrderOtherController.queryOrdersForRefresh`
    - preserve: `OrderOtherController.getTicketListByDateAndTripId`
    - security: `ConfigController.retrieve`
- **Controllers only Qwen reached (2):**
    - preserve: `OrderController.getTicketListByDateAndTripId`
    - route: `AdminRouteController.addRoute`
- **By service:** Llama is higher in food (42.9% vs 28.6%), preserve, security, order-related, assurance and travel; Qwen is higher in route (16.7% vs 13.9%). The station service is at 0% for both. See `per_service_llama_vs_qwen.csv`.

## Database operations (real SQL statements)

| Distinct tables | Qwen 84 | Llama 84 |
|---|---|---|
| Read (`SELECT`) | 21 | 21 |
| Create (`INSERT`) | 12 | 13 |
| Update (`UPDATE`) | 3 | 1 |
| Delete (`DELETE`) | 3 | 1 |

- In the Llama run, the only delete statements come from `PUT /api/v1/userservice/users`, where the update deletes the user row and inserts it again.
- Llama's admin `DELETE /api/v1/users/{id}` returns 200 `DELETE USER SUCCESS`, but only a `SELECT` reaches the database: **nothing is deleted**. The test passes although no user was removed.
- Repository operations behind the reached controllers (Llama / Qwen 84): retrieve 37/53 / 35/51, create/update 12/20 / 11/20, delete 3/13 / 3/13.

## Test findings

| | Qwen 84 | Llama 84 |
|---|---|---|
| Requests passed | 293/341 (85.9%) | 303/336 (90.2%) |
| Should-be-allowed requests reaching a controller | 137/170 (81%) | 148/170 (87%) |
| Scenarios where no request reaches a controller | 10 | 6 |
| Not-passed requests reaching a controller | 14 of 48 | 11 of 33 |

**Llama scenarios that reach no controller (6):** `adminrouteservice/adminroute`, `basicservice/basic/travels`, `basicservice/basic/travel`, `foodservice/createOrderBatch`, `priceservice/prices/byRouteIdsAndTrainTypes`, `trainservice/trains`. Scenario ids are in `per_scenario.csv` (empty `controllers` column).

**The 33 not-passed Llama requests**, with the cause from the team's result file and whether our traces show a controller running:

| Cause (team's wording, shortened) | Reached | Not reached |
|---|---|---|
| Empty 403 for an allowed caller, cause unclear | 9 | 1 |
| One object sent where the endpoint takes a JSON list | 0 | 9 |
| Body is the prompt's list of field names, not JSON | 0 | 5 |
| `assuranceservice` allows `ROLE_USER` only | 0 | 3 |
| Admin only | 0 | 3 |
| `executeservice` allows `ROLE_USER` | 1 | 0 |
| Public rule is `/api/v1/user/hello`, not `/users/hello` | 0 | 1 |
| Authorization hole on `DELETE /stations/{id}` | 1 | 0 |

- Our traces **support** the team's reading for the two body problems: none of those 14 requests reaches a controller.
- In 9 of the 10 unclear 403s the controller **does** run, so the request passed authorization and routing and the failure happens inside the application.

**Authorization behaviour (both suites):**

- Anonymous `DELETE /stationservice/stations/{id}` returns 200 and the delete code runs. No row was removed, since the id does not exist.
- `ROLE_USER` on `GET /executeservice/execute/execute/{id}` returns 200 and the whole cross-service chain runs.
- An anonymous `PUT /api/v1/userservice/users` rewrites a user record (the rule is `permitAll`). The tests expect this, so they pass.

## Suggestions for the next generation round

These are suggestions based on the results above; we have not tested their effect.

1. **Request bodies:** send a JSON list where the endpoint takes a list, and never copy the field-name list from the prompt as the body. This covers 14 of the 33 failures.
2. **Both sides of if/else:** most reached decisions run one way only. Pairs of cases such as an existing id and a missing id would exercise the other side.
3. **Real ids:** use ids that exist in the seeded data, or create the record first, especially for update and delete.
4. **Check the effect, not only the status:** a 200 can come with no change in the database, as in the admin delete above.
5. **Uncovered code:** `uncovered_reachable.txt` lists 91 methods (19 controller, 38 service, 34 repository) that are behind controllers Llama already reaches but never ran.

## Limits

- One generated suite per model, one system version, one VM. If the two suites were generated with different prompt versions, the differences cannot be attributed to the model alone.
- The same measurement limits as in the v5 report apply: the static graph is incomplete (here 89% of runtime call edges are in it) and keeps duplicate targets; call links between services are rebuilt (10 had more than one candidate in this run); CRUD type of repository methods is classified by name.
- JaCoCo reports a method as not run if it throws before JaCoCo's first checkpoint; the traces do record these calls.

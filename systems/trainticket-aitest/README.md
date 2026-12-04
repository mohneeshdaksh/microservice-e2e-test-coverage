# TrainTicket (`train-ticket-aitest`)

## Repositories used

They are cloned into `repositories/` at the repository root and are not stored here. Our changes are in [patches/](../../patches/).

| Repository | Commit | Role | Our patch |
|---|---|---|---|
| [cloudhubs/train-ticket-aitest](https://github.com/cloudhubs/train-ticket-aitest) | `a84716f` | System under test | none |
| `cloudhubs/aitest-scripts` (not public) | `c85885e` | Test runner | `runner-traceparent.patch` |
| [cloudhubs/complete-test-coverage-cloud-native](https://github.com/cloudhubs/complete-test-coverage-cloud-native) | `76202bb` | Static analyzer | `static-analyzer-aitest-vm.patch` |
| [cloudhubs/rad](https://github.com/cloudhubs/rad) | `fa51c49` | Finds calls between services | `rad-all-vm.patch` |

The other two `rad-*` patches are earlier steps, kept for reference.

## Test suites

| Suite | Scenarios / requests | Requests passed | Report |
|---|---|---|---|
| Qwen v1, 13 | 13 / 52 | 45 | [report](test-suites/qwen-v1/set-13/results/README.md) |
| Qwen v5, 13 | 13 / 52 | 48 | [report](test-suites/qwen-v5/results/README.md) |
| Qwen v5, breadth 84 | 84 / 341 | 293 | same report |
| Llama v4, breadth 84 | 84 / 336 | 303 | [report](test-suites/llama-v4/breadth-84/results/README.md) |

## Coverage

| Measure | Qwen v5 13 | Qwen v5 84 | Qwen v5 all 97 | Llama v4 84 |
|---|---|---|---|---|
| Methods (of 1,705) | 4.4% | 14.5% | 16.5% | 15.5% |
| Call edges (of about 2,310) | 3.1% | 10.7% | 12.5% | 11.6% |
| Data entities (of 92) | 8.7% | 21.7% | 22.8% | 22.8% |
| Branch outcomes (of 3,786) | not reported | 4.1% | 4.4% | 4.3% |

Definitions, exact denominators and limits are in the reports. The v1 runs used an earlier setup, so their figures are not directly comparable.

## Folders

| Folder | Contents |
|---|---|
| `stack/` | Docker Compose overrides and tracing settings |
| `static-analysis/` | Service jars, method lists and static call paths |
| `test-suites/<model>/<set>/` | `tests/`, `runs/` (older ones in `runs/superseded/`), `results/` |
| `test-suites/baselines/` | Coverage produced by logins alone |
| `logs/` | Build, reset and run logs |

## Setup (once)

Used on a Linux VM (4 CPUs, 31 GB RAM) with Docker 29 and Compose v5, Java 17, Maven 3.6, Node 22, Python 3 and JaCoCo 0.8.12.

From the repository root:

```bash
mkdir -p repositories && cd repositories
git clone https://github.com/cloudhubs/train-ticket-aitest.git
git clone https://github.com/cloudhubs/aitest-scripts.git
git clone https://github.com/cloudhubs/complete-test-coverage-cloud-native.git
git clone https://github.com/cloudhubs/rad.git
git -C train-ticket-aitest checkout a84716f
git -C aitest-scripts checkout c85885e
git -C complete-test-coverage-cloud-native checkout 76202bb
git -C rad checkout fa51c49
git -C aitest-scripts apply ../../patches/runner-traceparent.patch
git -C complete-test-coverage-cloud-native apply ../../patches/static-analyzer-aitest-vm.patch
git -C rad apply ../../patches/rad-all-vm.patch
(cd aitest-scripts/auth-test-generator && npm install)
cd ..
```

Then:

1. Put `jacocoagent.jar` and `jacococli.jar` in a `jacoco/` folder at the repository root.
2. Build the TrainTicket service images as described in that repository. The scripts here do not build them.
3. Configure the test runner as described in its repository.

## Run

From the repository root:

```bash
tools/reset_stack.sh      # deletes the stack's data and starts it fresh (asks first)
tools/run_set.sh <label> systems/trainticket-aitest/test-suites/<model>/<set>/tests [run-order.txt]
tools/rerun_all.sh <suffix>      # all three current sets, each from a fresh database, with checks
```

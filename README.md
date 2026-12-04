# Microservice End-to-End Test Coverage

How much of a microservice system does a test suite really exercise? This repository holds our measurement tools, the runs and the results.

## What is measured

| Dimension | Question |
|---|---|
| Method | Which controller, service and repository methods ran? |
| Path | Which calls and call chains ran, inside and between services? |
| Data | Which entities were touched, and which rows were created, read, updated or deleted (from real SQL)? |
| Branch | Were both sides of each `if/else` tested? |

Static analysis finds what exists in the code. OpenTelemetry/Jaeger traces and JaCoCo record what ran. Our scripts match the two.

## Systems studied

| System | Test suites | Details |
|---|---|---|
| TrainTicket (`train-ticket-aitest`, Java 17 / Spring Boot microservices) | LLM-generated API access-control tests (Qwen, Llama) | [systems/trainticket-aitest](systems/trainticket-aitest/README.md) |

On the same 84 scenarios, the suites covered 14.5% (Qwen) and 15.5% (Llama) of methods, and about 90% of the `if/else` decisions they reached were tested on one side only.

## Our work

- A repeatable pipeline: fresh stack, test run, trace and branch collection, coverage analysis.
- Fixes to the static analysis tools, kept as patches.
- Reconstruction of missing call links between services in the traces (correct on 298 of 298 known links).

## Layout

```
tools/                 scripts for running and analysing
patches/               changes applied to supporting repositories
repositories/          where those repositories are cloned (not stored in git)
systems/<system>/      one folder per microservice system studied
```

Some scripts still assume TrainTicket; they will be generalised when a second system is added.

## Credits

- The LLM-generated test suites were created by Krisha.
- Supporting repositories are the work of their original authors; each system folder lists them and the patches applied for this work.

Maintained by [@mohneeshdaksh](https://github.com/mohneeshdaksh).

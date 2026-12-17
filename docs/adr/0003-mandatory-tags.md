# 0003: Mandatory tags

Status: accepted, 17 December 2026

## Decision

`TiagosrStack._apply_tags()` adds these tags to every resource in every stack:

| Tag            | Value                                               | Set by                               |
| -------------- | --------------------------------------------------- | ------------------------------------ |
| `env`          | `prod` (allowed: dev, qa, prod)                     | context `env`                        |
| `project`      | `tiagosr`                                           | constant                             |
| `app`          | `tiagosr`                                           | context `app` (optional)             |
| `version`      | `v1.0.0`, then the release tag                      | CI, from the latest `vX.Y.Z` git tag |
| `component`    | database, frontend, backend, auth or api            | each stack                           |
| `managedBy`    | `cdk`                                               | constant                             |
| `Monitoring`   | `basic` (allowed: basic, enhanced, none)            | context `monitoring`                 |
| `AutoShutdown` | `false` (allowed: false, true, weekends)            | context `autoShutdown`               |
| `Patch`        | `scheduled` (allowed: scheduled, immediate, manual) | context `patch`                      |

Invalid values stop the synth. The `component` tag of the ops stack (budgets, kill switch,
CI roles) is `backend` and of the certificate stack `frontend`, since the tag allows only
the five values above.

## Consequences

`infra/tests/test_tags.py` checks every resource fail-closed: any resource type not on the
short list of untaggable types must carry all nine tags.

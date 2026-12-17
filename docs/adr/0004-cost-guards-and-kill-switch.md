# 0004: Cost guards and the 10 EUR kill switch

Status: accepted, 17 December 2026

## Context

Target is 3 EUR a month. Budget alerts alone do not stop spending, and a public API could
be abused.

## Decision

- E-mail alerts when actual spend passes 1 EUR and 50, 80 and 100% of 3 EUR, and when the
  forecast passes 3 EUR. Up to 10 EUR, alerts only.
- At 10 EUR actual spend a second budget publishes to an SNS topic that runs the kill switch
  Lambda. It throttles every stage of the HTTP API to zero (rate 0, burst 0), so API Gateway
  answers 429 and no backend Lambda runs. Sites and data stay intact.
  `scripts/api-switch.sh enable` turns the API back on.
- Cost Anomaly Detection (free) e-mails a daily summary of anomalies over 1 USD.
- CloudWatch alarm if the kill switch itself fails.
- Paid add-ons are excluded by design and by a test: WAF, customer-managed KMS keys,
  Secrets Manager, NAT gateways, a paid CloudTrail.

Details that came out of building it:

- AWS Budgets works in USD only. Limits are kept in EUR in `config.py` and converted with a
  rate of 1.05 USD per EUR (3 EUR = 3.15 USD, 10 EUR = 10.50 USD). Review the rate if the
  euro moves a lot.
- A budget allows five notifications, so alerts and the kill switch are two budgets. Budgets
  without actions are free.
- Billing lives in us-east-1, so the ops stack is deployed there; the kill switch reaches
  the API in eu-south-2 across regions.
- The plan described "a budget action calling a Lambda". Budget actions can only apply IAM
  or SCP policies or stop EC2 and RDS instances, so the budget notifies SNS and SNS invokes
  the Lambda instead.
- The alert e-mail address is kept in an SSM parameter and resolved by CloudFormation at
  deploy time, so the public repository, templates and `cdk diff` comments never show it.

## Consequences

AWS billing data lags by several hours, so the stop is near 10 EUR, not exact. See the
[emergency shutdown runbook](../runbooks/emergency-shutdown.md).

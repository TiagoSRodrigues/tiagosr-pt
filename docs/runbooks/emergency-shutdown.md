# Emergency shutdown: the API kill switch

## What happens automatically

When actual spend this month passes 10 EUR (10.50 USD in AWS Budgets), the kill switch
budget publishes to the `..._ops_killswitch` SNS topic. That runs the Lambda
`<hashes>_c800b_tiagosr_fn_killswitch`, which sets throttling of every stage of the HTTP API
`<hashes>_d0a10_tiagosr_api_http` to zero. API Gateway answers 429 to every call and no
backend code runs. The landing page, the dashboard shell and all data stay as they are.

You get three e-mails: the budget alert, the kill switch result on the alerts topic, and
(if it failed) a CloudWatch alarm.

AWS billing data lags by a few hours, so the switch fires near 10 EUR, not exactly at it.

## Turning it off by hand

```bash
scripts/api-switch.sh status    # current throttling
scripts/api-switch.sh disable   # API off now
scripts/api-switch.sh enable    # API back on, normal limits (20 rps, burst 40)
```

## After it fires

1. Find the cause: `make cost` for spend per service, Cost Anomaly Detection in the console,
   and the API Gateway and Lambda metrics for request spikes.
2. Fix it (block the abuse, lower a quota, fix a loop) and deploy.
3. `scripts/api-switch.sh enable`.
4. The budget does not fire again this month (it alerts once per threshold per period). If
   spend keeps rising, turn the API off by hand. It resets on the 1st.

A deploy of the API stack resets throttling to normal values, so do not deploy the API
while it should stay off.

## If the kill switch failed

The `..._ops_killswitch-errors` alarm e-mails you. Run `scripts/api-switch.sh disable`. If
that fails too, in the API Gateway console (eu-south-2) open the API, Throttling, and set
the default route to rate 0 and burst 0, or delete the `$default` stage.

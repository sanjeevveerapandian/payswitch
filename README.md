# PaySwitch

A UPI-style payment switch simulator. You send a payment from one demo customer to another, the switch
moves the money between three simulated banks, and you can make those banks fail on purpose to see what
happens to the money.

I built it to learn how a payment system stays correct when a bank times out, a reply gets lost, or the
switch crashes halfway through a payment.

[![CI](https://github.com/sanjeevveerapandian/payswitch/actions/workflows/ci.yml/badge.svg)](https://github.com/sanjeevveerapandian/payswitch/actions/workflows/ci.yml)

**Live demo:** coming soon <!-- replace with the deployed URL -->

![PaySwitch demo: a payment moving live, its timeline, a lost credit reply ending DEEMED_APPROVED, and the total money unchanged](docs/images/demo.gif)

## What you can do in the demo

- Pay between six demo customers in three banks: Ravi and Meena (Bank A), Anu's shop and Kiran (Bank B),
  Kumar and Priya (Bank C).
- Watch each payment move through its states live, and open any payment to see its full timeline.
- Run five failure scenarios: a normal payment, insufficient funds, a lost debit reply, a credit the bank
  cannot confirm, and the switch crashing in the middle of a payment.
- Watch the total. It starts at ₹17,500.00 and stays there, whatever fails.
- As admin: make banks unreliable with chaos sliders, send 1,000 payments, run reconciliation and settlement.

## How a payment works

Ravi pays Anu's shop ₹200:

1. Ravi's payment app (the PSP) sends the request to the switch.
2. The switch asks Bank A to debit ₹200 from Ravi.
3. Then it asks Bank B to credit ₹200 to Anu.
4. If a bank does not answer, the switch asks the bank what happened instead of guessing.
5. Later the banks settle with each other, and only the net amount moves between them.

## Screenshots

The overview: total money, the pay form and live transactions.

![PaySwitch overview: total money, the pay form and live transactions](docs/images/overview.png)

One payment's timeline, with how long after the start each step happened:

![Payment details panel with the timeline of a ₹200 payment](docs/images/payment-details.png)

The "credit unknown" scenario. Bank B may have credited Anu but never confirmed it, so the switch does not
refund Ravi on a guess. The payment waits as DEEMED_APPROVED until reconciliation checks Bank B's books.

![The credit unknown scenario showing a DEEMED_APPROVED payment and its explanation](docs/images/scenario-credit-unknown.png)

The admin page: chaos settings per bank, a 1,000-payment load run, recon, settlement and reseeding.

![Admin page with chaos sliders for each bank, load, operations and the last settlement](docs/images/admin.png)

On a phone, in dark mode:

<img src="docs/images/mobile-dark.png" alt="PaySwitch on a phone in dark mode" width="300">

## The rules it follows

- Money is stored as whole paise in a `long`, never as a floating-point number.
- Every ledger entry is double-entry: its lines add up to zero, so money can move but never appear or vanish.
- Every bank operation is idempotent by (txnId, operation). Retrying a debit never debits twice.
- A timeout means "unknown", not "failed". The switch checks with the bank before it decides.
- A credit that cannot be confirmed is never refunded on a guess. Reconciliation settles it from the bank's
  own books.
- A customer's balance can never go negative.

## How I tested it

- 645 Java tests with JUnit 5: unit tests, integration tests against a real PostgreSQL (Testcontainers),
  and end-to-end tests with all services talking over HTTP.
- 30 UI tests with Vitest and React Testing Library.
- A chaos load test. Payments are sent while the banks randomly decline, return errors, drop replies and
  slow down. Then an auditor reads every database directly and checks where every paisa went.

The headline result from that test:

> Three runs of 1,00,000 payments each, sent through the PSP, then checked by the `MoneyAuditor`
> reading every database directly. **All three runs: RESULT: PASS. Not one paisa was created or lost.**

All three runs were on one laptop. The numbers, and what this test does not prove, are in
[RESULTS.md](RESULTS.md).

The chaos test also found a real bug: reconciliation could skip payments and still report COMPLETED,
because two queries in one run each took their own `now()`. It is fixed, with a test that fails on the old
code.

## Tech

Java 21, Spring Boot 3.5, PostgreSQL 16, Docker Compose, React 19 with TypeScript (built by Vite), nginx,
Prometheus and Grafana, GitHub Actions.

## Run it locally

You need Docker.

```bash
docker compose up -d --build --wait
```

Then open http://localhost:8000. The admin log in is `admin` / `admin` (local only). Stop it with
`docker compose down`.

To check the gateway end to end (headers, public and admin routes, rate limits, the live stream):

```bash
scripts/smoke-gateway.sh
```

To work on the UI with instant reload while the stack runs: `cd web/ui && npm ci && npm run dev`, then open
http://localhost:5173.

The AI copilot (`copilot/`, work in progress) reads PaySwitch through a read-only database login,
`copilot_ro`. It is created by a one-shot `copilot-db-setup` service on every `docker compose up`, after the
switch and banks are healthy, so it works the same on a fresh volume and on an existing one. To run it by hand:
`docker compose run --rm copilot-db-setup`. Details and the security decisions: [copilot/README.md](copilot/README.md).

## Project layout

```
common/          DTOs shared by the services
ledger-core/     double-entry rules in plain Java (no Spring, no database)
observability/   txnId logging shared by the services
bank-service/    the bank, run three times as Bank A, B and C
switch-service/  the payment state machine, recovery, reconciliation, settlement
psp-service/     the payer's app backend: rupees to paise, txnId
load-generator/  the 1 lakh payment load test and the money auditor
e2e-tests/       the whole system in one JVM over real HTTP
web/             nginx gateway; web/ui/ is the React app
monitoring/      Prometheus and Grafana config
copilot/         an AI operations assistant (Python, FastAPI, an LLM gateway); work in progress
```

## More detail

- [docs/DESIGN.md](docs/DESIGN.md): architecture and sequence diagrams, the state machine, each design
  decision and why, the testing layers and the full results.
- [RESULTS.md](RESULTS.md): the 1 lakh payment chaos test.
- [DEPLOY.md](DEPLOY.md): running it on one server with HTTPS.

## Disclaimer

PaySwitch is a learning project and a simulator. It is not affiliated with NPCI or any bank, does not
connect to any real bank or payment network, and moves no real money.

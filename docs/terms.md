# Terms of service: Credenzo Team

These terms apply when you buy a [Credenzo Team](team.md) subscription. They
do not apply to the `credenzo` command. The command is free under the
[Apache 2.0 licence](../LICENSE), and that licence alone applies to it.

Last change: 2026-12-07.

## Who sells the service

Credenzo is run by Adam Dudley, Sarasota, Florida, United States. Stripe takes
the payment. Your card statement shows "CREDENZO".

To ask a question, see [contact.md](contact.md).

## What you buy

A subscription turns on the drift alerts of the Credenzo Team action (an issue
and a webhook message) in the private repositories of the GitHub organizations
that you name at checkout. You can name up to three organizations.

- The price is $99 a month for up to 10 seats. [team.md](team.md#price) tells
  what a seat is.
- Stripe adds sales tax or VAT where the law requires it.
- Alerts start within 12 hours of the payment.
- The check itself (`credenzo lock --verify`) is free. It runs with or without
  a subscription.

## Payment

Stripe charges your card each month, on the day of the month when you
subscribed. If a payment fails, Stripe tries the card again. Alerts continue
while Stripe tries. If all tries fail, the subscription stops.

We tell you by email at least 30 days before a change of the price. The new
price applies from the first payment after that date. You can cancel before
then.

## Cancel

You can cancel at any time, with no fee:

1. Open the [billing portal](https://billing.stripe.com/p/login/fZueVdbDA595eJnbDidwc00).
2. Type the email address that you used at checkout.
3. Select "Cancel subscription".

You can also send an email (see [contact.md](contact.md)) and we cancel for
you.

After you cancel, Stripe charges you no more. The alerts continue until the
end of the month that you paid for. Then they stop. The check continues to
run.

## Refunds

- **First payment.** If you ask within 14 days of your first payment, we give
  back all of it.
- **Later payments.** We give no refund for a month that started. When you
  cancel, the alerts continue until the end of that month.
- **Our mistake.** If Stripe charged you twice, or charged you after you
  cancelled, we give back that charge.
- **Service failure.** If the alerts did not work for most of a month because
  of a fault in the action or in the licence list, we give back that month.

To ask for a refund, send an email (see [contact.md](contact.md)). Give the
email address that you used at checkout and the date of the payment. Stripe
sends the money back to the same card. It usually arrives in 5 to 10 business
days.

## What we promise, and what we do not

- We try to keep the alerts working. We do not promise that each alert is
  sent, or sent on time. GitHub can delay or skip scheduled runs
  ([team.md](team.md#how-a-subscription-is-found)).
- When the licence list cannot be read, the action sends alerts as usual.
- The action is open source code under Apache 2.0. You can read all of it
  before you buy.
- The service is given "as is". The check finds the drift that
  [lock.md](lock.md) describes. It does not find all security problems. Read
  [GAPS.md](../GAPS.md) for the known limits.
- To the extent that the law permits, our total liability to you is not more
  than the amount that you paid us in the 12 months before the claim.

## Your data

Stripe keeps your card, your email address and your billing address. We do
not see your card number. The public licence list holds a digest of each
organization name, not the name
([team.md](team.md#how-a-subscription-is-found)). The action sends nothing to
the Credenzo project. See [privacy.md](privacy.md#credenzo-team-purchases).

## Stop the service

We can stop the offer. If we do, we tell you by email at least 30 days before,
and we give back any payment for a time after the last day. We can stop a
subscription that is used to break the law or these terms.

## Changes to these terms

We record each change in the history of this file. We tell subscribers by
email about a change that is important to them, at least 30 days before it
applies.

## Law

The law of the State of Florida, United States, applies to these terms. This
does not remove a right that the law of your country gives you as a consumer.

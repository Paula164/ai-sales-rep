# Common questions about billing

Canonical URL: https://posthog.com/docs/billing/common-questions

> **Cloud region:** This page uses US Cloud hosts. For an EU Cloud project, use `https://eu.posthog.com` instead of `https://app.posthog.com` (app host for links).

## On this page

- [Can I have a trial?](#can-i-have-a-trial)
- [How do I estimate how much PostHog will cost?](#how-do-i-estimate-how-much-posthog-will-cost)
- [What does the price of an event include?](#what-does-the-price-of-an-event-include)
- [Do projects share usage and free allowances?](#do-projects-share-usage-and-free-allowances)
- [How do I update billing information or see previous months' invoices or usage?](#how-do-i-update-billing-information-or-see-previous-months-invoices-or-usage)
- [Can I set a billing limit?](#can-i-set-a-billing-limit)
- [Are events or replays dropped when I reach billing limits?](#are-events-or-replays-dropped-when-i-reach-billing-limits)
- [What does each product bill for?](#what-does-each-product-bill-for)
- [I'm an early-stage startup or non-profit, can I get a discount?](#im-an-early-stage-startup-or-non-profit-can-i-get-a-discount)
- [Can I change the email invoices or billing alerts are sent to?](#can-i-change-the-email-invoices-or-billing-alerts-are-sent-to)
- [Can someone see usage and spend without being an admin?](#can-someone-see-usage-and-spend-without-being-an-admin)

## Can I have a trial?

PostHog is usage-based and you can use it for free for as long as you want, no trial needed. See [our pricing page](https://posthog.com/pricing.md) for free usage allowances.

If you have special circumstances where this doesn't work for you, contact our [sales team](https://posthog.com/talk-to-a-human.md).

## How do I estimate how much PostHog will cost?

You can check our doc on [estimating usage and costs](https://posthog.com/docs/billing/estimating-usage-costs.md), or use the [pricing calculator](https://posthog.com/pricing.md) to estimate costs. However, often the best way to estimate costs is to signup for free and go from there.

## What does the price of an event include?

Collecting it, processing it, storing it, and every query you run on it in PostHog. [What you actually get when you pay for an event](https://posthog.com/docs/billing/what-you-pay-for-per-event.md) explains each step.

It's also confidence that your data is safe, that there's a team of on-call engineers responsible for maintaining it, and that it's been stored correctly. Those things are harder to quantify, but they're still part of the value.

## Do projects share usage and free allowances?

Yes. Billing is organization-wide, so usage from all projects in an organization is combined into one bill with one free allowance. For example, if your development, staging, and production projects each send 400,000 events in a month, that counts as 1.2 million events, not three separate free tiers.

The free plan includes one project. To create more, add a card to upgrade to a paid plan. See [how to organize projects](https://posthog.com/docs/settings/projects.md#how-to-organize-projects) for our recommended setup.

## How do I update billing information or see previous months' invoices or usage?

Go to your organization's [billing settings](https://app.posthog.com/organization/billing) and click **Manage card details and view past invoices** to be brought to Stripe where you can update your credit card, billing information, and see your invoice history.

You can also download invoices or receipts from here by clicking on them under **Invoice history**.

## Can I set a billing limit?

Yes, you can set a billing limit for most of PostHog's products in your organization's [billing settings](https://app.posthog.com/organization/billing). Check out our doc on [billing limits and alerts](https://posthog.com/docs/billing/limits-alerts.md) for more information.

## Are events or replays dropped when I reach billing limits?

Yes, PostHog drops data after you go over your billing limit. To capture more during the current billing period, you need to raise your billing limits. For future billing periods, you can tune your PostHog implementation to limit the number of [events](https://posthog.com/tutorials/fewer-unwanted-events.md) or [session replays](https://posthog.com/tutorials/limit-session-recordings.md) you capture.

## What does each product bill for?

PostHog bills only what it ingests, which means data it **receives** and **stores**.

Events that a [transformation](https://posthog.com/docs/data-pipelines/transformations/drop-events.md) drops, or that arrive after you reach a [billing limit](https://posthog.com/docs/billing/limits-alerts.md), are not stored, so they are free. Events that another product bills, like `$exception`, don't also bill as Product Analytics events.

| [Product Analytics](https://posthog.com/product-analytics/pricing.md), billed per event | Billed |
| --- | --- |
| Custom events | Yes |
| `$pageview`, `$pageleave`, `$autocapture` | Yes |
| `$identify`, `$create_alias`, `$groupidentify` | Yes |

| [Session Replay](https://posthog.com/session-replay/pricing.md), billed per recording | Billed |
| --- | --- |
| Recordings | Yes |
| Heatmap data | No |

| [Feature Flags](https://posthog.com/feature-flags/pricing.md), billed per request | Billed |
| --- | --- |
| `/flags` requests | Yes |
| Local evaluation polls that return new definitions, 10 requests each | Yes |
| Local evaluation polls that return `304` | No |
| `$feature_flag_called` | No |

| [Experiments](https://posthog.com/experiments/pricing.md), billed through Feature Flags | Billed |
| --- | --- |
| `/flags` requests | Yes |
| `$experiment_exposure` | No |

| [Error Tracking](https://posthog.com/error-tracking/pricing.md), billed per exception | Billed |
| --- | --- |
| `$exception` | Yes |

| [LLM Analytics](https://posthog.com/ai-observability/pricing.md), billed per event | Billed |
| --- | --- |
| `$ai_generation`, `$ai_trace`, `$ai_span`, `$ai_embedding` | Yes |
| Every other `$ai_` event | Yes |

| [Surveys](https://posthog.com/surveys/pricing.md), billed per response | Billed |
| --- | --- |
| `survey sent` | Yes |
| `survey shown`, `survey dismissed` | No |

## I'm an early-stage startup or non-profit, can I get a discount?

Yes, early-stage startups can get $50,000 in credits, merch, and exclusive events. Find out more and apply on our [startup program page](https://posthog.com/startups.md).

Non-profits can contact our [sales team](https://posthog.com/talk-to-a-human.md) after signing up to discuss discount options.

## Can I change the email invoices or billing alerts are sent to?

We send billing emails to all owners and administrators in the organization. These are important emails, so we currently don't allow these notification settings to be configured.

If you'd like a specific email address to receive these communications, we recommend inviting that email to your organization and assigning them an administrator role.

## Can someone see usage and spend without being an admin?

By default, billing is only available to organization admins and owners. See our [access control docs](https://posthog.com/docs/settings/access-control.md) for the full list of permissions.

If you want members to see the **Usage** and **Spend** tabs without giving them the rest of billing, [contact support](https://posthog.com/questions.md) and we can enable it for your organization. They get read-only access to usage and spend data for the projects they can already see. They can't change your plan, payment details, or billing limits.

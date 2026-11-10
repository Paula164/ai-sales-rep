# Feature flags

Canonical URL: https://posthog.com/docs/feature-flags

Feature flags let you ship code without shipping the feature. Wrap a change in a flag, roll it out to 1% of users, watch what happens, and turn it off the moment something looks wrong – no redeploy, no hotfix. The same flags power [experiments](https://posthog.com/docs/experiments.md), [early access programs](https://posthog.com/docs/feature-flags/early-access-feature-management.md), kill switches, and [remote config](https://posthog.com/docs/feature-flags/remote-config.md).

Because PostHog already knows who your users are, targeting is more than a percentage. Roll out by person property, [cohort](https://posthog.com/docs/data/cohorts.md), or [group](https://posthog.com/docs/product-analytics/group-analytics.md), then see the [session replays](https://posthog.com/docs/session-replay.md), events, and [exceptions](https://posthog.com/docs/error-tracking.md) from the people who got the flag – so you find out whether the rollout worked, not just that it happened.

[Get started](https://posthog.com/docs/feature-flags/start-here.md)

## Where you can use it

Create and roll out flags in the PostHog web app, or manage them from an MCP client or your own systems.

PostHog Web

Create flags, set release conditions, schedule changes, and watch rollouts land.

[Roll out a flag →](https://posthog.com/docs/feature-flags/surfaces/web-app.md)

PostHog MCP

Create, update, schedule, and clean up flags from any MCP client or AI editor.

[Manage flags →](https://posthog.com/docs/feature-flags/surfaces/mcp.md)

API

Evaluate flags at runtime and manage flag definitions from your own tooling and CI.

[Use the API →](https://posthog.com/docs/feature-flags/surfaces/api.md)

## Where its data comes from

A flag is only as good as what it evaluates against. PostHog decides each user's value from the release conditions you set, the person and group properties it already has, and the payload attached to the flag.

Evaluation

Where and how a flag is resolved: local evaluation, bootstrapping, and evaluation contexts.

[Evaluate flags locally →](https://posthog.com/docs/feature-flags/local-evaluation.md)

Targeting

Person properties, cohorts, and groups decide who matches a release condition.

[Target users and groups →](https://posthog.com/docs/feature-flags/user-and-group-targeting.md)

Payloads and config

Ship JSON alongside a flag with remote config, and share flags across projects.

[Set up remote config →](https://posthog.com/docs/feature-flags/remote-config.md)

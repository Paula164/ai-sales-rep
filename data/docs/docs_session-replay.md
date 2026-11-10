# Session Replay

Canonical URL: https://posthog.com/docs/session-replay

Session replay records what real users do in your product and plays it back like a DVR, with a synced DevTools panel showing console logs, network requests, and errors at the exact moment they happened. Because PostHog already captures your events, every replay is enriched with the person, their properties, and the feature flags they had, so you can jump from a funnel drop-off or an exception straight to the session behind it.

You can watch replays yourself, ask PostHog AI to find and summarize them, or pull them into your editor over MCP.

[Get started](https://posthog.com/docs/session-replay/start-here.md)

## Where you can use it

You watch, filter, and share replays in the PostHog web app. The other surfaces let you investigate sessions and act on them without leaving your existing tools.

PostHog Web

Watch recordings with synced DevTools, build collections, and share them with your team.

[Watch replays →](https://posthog.com/docs/session-replay/surfaces/web-app.md)

PostHog MCP

Search sessions and manage playlists from any MCP client or AI editor.

[Search replays →](https://posthog.com/docs/session-replay/surfaces/mcp.md)

API

List, filter, update, and delete recordings and playlists from your own systems.

[Use the API →](https://posthog.com/docs/session-replay/surfaces/api.md)

## Where its data comes from

Session replay runs on recordings captured by your PostHog SDKs. What ends up in a replay depends on how you configure capture: which sessions you record, what the browser panels collect, and what you mask before it ever leaves the device.

SDKs

Record sessions from web, React Native, iOS, Android, Flutter, and more.

[Install an SDK →](https://posthog.com/docs/session-replay/installation.md)

Recording rules

Sample, gate by URL or feature flag, and record only the sessions worth keeping.

[Set recording rules →](https://posthog.com/docs/session-replay/how-to-control-which-sessions-you-record.md)

Console and network

Capture console logs and the network waterfall so the DevTools panel has something to show.

[Capture performance data →](https://posthog.com/docs/session-replay/network-recording.md)

Privacy and retention

Mask text, inputs, and whole elements before capture, and control how long replays are kept.

[Configure privacy →](https://posthog.com/docs/session-replay/privacy.md)

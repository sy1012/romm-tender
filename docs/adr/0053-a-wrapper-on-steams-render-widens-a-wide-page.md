---
status: accepted
decided: 2026-12-22
amends: [0029]
supersedes: [0045]
---

# A wrapper on the render of Steam's Quick Access host widens a wide page

## Context

[ADR-0045](0045-a-wide-page-sets-steams-expanded-class-itself.md) put Steam's `Expanded` class on the Quick Access
placeholder from outside and used a `MutationObserver` to put it back whenever Steam's render rewrote it, because Steam
computes the class only while its Friends tab is active. Upstream Tender found the same cause and fixed it at another
place: a wrapper on the render of the component that computes the class
([#2827](https://github.com/danielcopper/romm-tender/pull/2827)). Merging upstream brought both into this fork, and two
mechanisms writing one class would undo each other.

## Decision

**Upstream's wrapper is the one mechanism; ADR-0045's held class is removed.** While Steam's `qamFriendsExpanded` flag
is set, the wrapper adds `Expanded` to the element Steam's host renders, unless Steam put it there itself. How it finds
the host and what a miss costs is [qam-panel.md, "Two widths"](../architecture/qam-panel.md#two-widths).

The class is then part of what Steam renders, so nothing has to watch the element, and Steam's own layout effect moves
the view. The start-up check asks after what the wrapper needs, which it did not for ADR-0045. Staying with upstream's
code here also keeps later merges from meeting the same conflict again.

## Consequences

- The wrapper depends on the shape of Steam's component tree as well as on two class-map keys. Where the host cannot be
  wrapped, a wide page is cut off at its right edge, and the console says why.
- ADR-0045's behaviour was measured on the reference Deck; the wrapper has not been measured there by this fork.

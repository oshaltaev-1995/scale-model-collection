# Better Stack heartbeat from Selectel — 2026-10-21 checkpoint

Status: **external delivery unavailable; application health unaffected**.

This checkpoint records a bounded production diagnostic. The official secret
heartbeat URL remains stored only in the protected host secret file. Its opaque
path is intentionally omitted from commands, logs, screenshots, and this
document.

## Sender contract

- The five-minute `omaverstas-host-monitor.timer` runs the existing host checks.
- A heartbeat is sent only after the checks actually complete successfully.
- The sender performs one TLS-verified HTTPS `GET` with a five-second timeout.
- There is no unbounded retry queue and no replay of an old successful signal.
- No proxy variables are configured in the service environment.

The monitor endpoint remains the official Better Stack URL issued to the
operator. It was not replaced with a documentation example, an alternate host,
or a pinned CDN address.

## Production network evidence

The protected endpoint's public hostname resolved from the Selectel host to:

- IPv4: `8.47.69.0`, `8.6.112.0`
- IPv6: `2a06:98c1:3122:8000::`, `2a06:98c1:3123:8000::`

Results from the real sender environment:

| Layer | Result |
|---|---|
| DNS A/AAAA | resolved |
| IPv4 TCP/443 | connected in approximately 24 ms |
| IPv4 TLS/SNI | handshake did not complete before an 8 s bounded diagnostic timeout; HTTP status `000` |
| IPv6 TCP/443 | immediate route/connect failure |
| Proxy environment | none |
| Interactive vs systemd endpoint/config | same protected URL; no service-specific proxy override |
| Application `/health/live` and `/health/ready` | healthy through their existing external monitors |

The current failed service result is therefore evidence of a heartbeat delivery
failure, not evidence that the application itself is down. TCP connectivity
alone is not counted as delivery and the working application health endpoints
are not substituted for the heartbeat.

## Safety decision

No local change can be justified from the captured evidence without weakening
the transport contract. In particular, do not:

- disable certificate verification;
- pin either observed CDN address;
- send a success heartbeat from another independent host;
- change the secret URL to an example from provider documentation;
- pause the monitor merely to obtain a green status.

The product release can proceed while this external route/provider issue is
tracked separately. A fresh successful HTTPS response from the actual Selectel
sender is required before marking heartbeat delivery restored.

## Draft provider request

> From Selectel Cloud Server `161.104.32.136`, DNS resolution for our existing
> Better Stack heartbeat hostname succeeds and IPv4 TCP/443 connects, but the
> TLS handshake with the correct SNI consistently times out before any HTTP
> response. IPv6 has no usable route. There is no outbound proxy configured.
> The public web application and unrelated HTTPS destinations remain healthy.
> Please check whether this source address/range or route is being filtered and
> advise what additional non-secret packet/timestamp evidence you need. We can
> provide exact UTC test timestamps and the protected endpoint hostname through
> a private support channel; the heartbeat token/path must not be published.

This is a draft only. Sending it to Better Stack or Selectel requires an
explicit operator action outside this package.


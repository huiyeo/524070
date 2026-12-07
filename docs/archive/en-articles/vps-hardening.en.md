Before writing a single line of frontend code for my first public site, I spent time turning a modest 2 vCPU, 2.4 GiB RAM Linux VPS into a quiet, dependable foundation.

## 1. Define Boundaries Before Opening the Door

Within minutes of touching the public internet, any server begins receiving automated scans. Instead of reacting later, the cleaner move is to shrink the attack surface from day one:

- **Default-deny firewall**: Block all inbound traffic by default, move SSH to a non-standard port, and enforce public-key-only access.
- **Least privilege**: Tighten default file permissions (`umask 027`), enable intrusion prevention and auditing, and disable unnecessary background daemons.
- **Smooth transport**: Enable BBR + FQ congestion control so even modest bandwidth stays responsive across long-haul links.

## 2. Origin Cloaking: Trust Only the Edge

Exposing ports 80 and 443 to the entire internet invites unnecessary noise. Instead, this host runs behind a strict **Origin Cloaking** pattern:

1. **Port 80 is closed**: No plaintext HTTP ever reaches the origin.
2. **Port 443 accepts Cloudflare IP ranges only**: Any direct scan against the origin IP is silently dropped at the firewall.
3. **End-to-end strict TLS**: Traffic between Cloudflare's edge and the origin Caddy gateway is encrypted with a 15-year Origin CA wildcard certificate under `Full (strict)` mode.

## 3. A Modular Gateway for Future Stones

Caddy serves as the single reverse-proxy gateway, with its admin endpoint locked down to a permissioned Unix socket. Each subdomain lives in its own modular site config file, so every future project can drop in cleanly without disturbing what is already running.

When the foundation is calm, every move on top of it becomes effortless.

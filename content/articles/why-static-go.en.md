When building a first public website, it is tempting to reach for everything at once: heavy frameworks, a database, an admin panel, and a dozen moving parts. On a lean 2.4 GiB VPS, however, unnecessary complexity is not strength—it is overhead.

## 1. Why Pure Static Architecture

This portal runs with zero application servers and zero databases:

- **Near-zero memory footprint**: Every page is compiled ahead of time into clean UTF-8 HTML5 and served directly by Caddy behind Cloudflare CDN.
- **Clear separation of content and rendering**: Stones, bilingual copy, and field notes live in structured data files, completely decoupled from the interactive renderer.
- **Minimal operational drag**: No background processes to babysit, no admin panel to harden, and no database migrations to worry about.

## 2. Progressive Enhancement by Design

At the surface, you explore a real-time WebGL Go board rendered with ordered Bayer dithering in ink, rice paper, and cinnabar red. Underneath, every heading, paragraph, and article exists in plain semantic HTML.

That gives us two guarantees for free:

1. **Search-engine clarity**: Crawlers index both Chinese and English routes natively, complete with `hreflang` alternates and structured metadata.
2. **Graceful fallback**: On devices without WebGL, or for keyboard-first navigation, the site seamlessly presents a crisp ink-on-paper reading layout.

## 3. Why Chinese Go

Unlike chess, where power is baked into each piece's shape, Go has only black and white stones. All meaning emerges from **placement, boundaries, and balance**. Good systems architecture feels the same: simple components placed thoughtfully where they belong.

These six stones are just the opening moves of `524070.xyz`.

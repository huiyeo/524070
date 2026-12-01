import json
import re
import tempfile
import unittest
from pathlib import Path

from build import CONTENT_DIR, SRC_ASSETS, build_site


class TestRealContentIntegritySeam(unittest.TestCase):
    def test_real_site_builds_cleanly_with_valid_stones_json_and_zero_broken_internal_links(
        self,
    ) -> None:
        site_data = json.loads((CONTENT_DIR / "site.json").read_text(encoding="utf-8"))
        stones = site_data["stones"]
        self.assertEqual(len(stones), 6)

        seen_ids: set[str] = set()
        seen_coords: set[tuple[int, int]] = set()
        for s in stones:
            self.assertNotIn(s["id"], seen_ids)
            seen_ids.add(s["id"])
            self.assertIn(s["color"], ("black", "white"))
            gx, gz = s["grid"]
            self.assertTrue(-4 <= gx <= 4 and -4 <= gz <= 4)
            self.assertNotIn((gx, gz), seen_coords)
            seen_coords.add((gx, gz))
            for locale in ("zh", "en"):
                self.assertTrue(s["title"][locale].strip())
                self.assertTrue(s["body"][locale].strip())

        with tempfile.TemporaryDirectory() as tmp:
            dist_dir = Path(tmp) / "dist"
            routes = build_site(CONTENT_DIR, SRC_ASSETS, dist_dir)
            self.assertGreaterEqual(len(routes), 6)

            for html_file in sorted(dist_dir.rglob("*.html")):
                text = html_file.read_text(encoding="utf-8")

                # Every JSON / JSON-LD script block must parse cleanly
                for m in re.finditer(
                    r'<script[^>]*type="application/(?:ld\+)?json"[^>]*>(.*?)</script>',
                    text,
                    re.S,
                ):
                    json.loads(m.group(1))

                # Every root-relative internal href/src must resolve in dist_dir
                for attr_match in re.finditer(r'(?:href|src)="(/[^"]*)"', text):
                    target = attr_match.group(1)
                    if target == "/":
                        resolved = dist_dir / "index.html"
                    elif target.endswith("/"):
                        resolved = dist_dir / target.lstrip("/") / "index.html"
                    else:
                        resolved = dist_dir / target.lstrip("/")
                    self.assertTrue(
                        resolved.is_file(),
                        f"Broken internal link '{target}' in {html_file.relative_to(dist_dir)}",
                    )


if __name__ == "__main__":
    unittest.main()

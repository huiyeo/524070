import json
import os
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SYNC_SCRIPT = REPO_ROOT / "scripts" / "sync-github-projects.mjs"
SHARED_MODULE = REPO_ROOT / "src" / "data" / "projects-shared.mjs"


class _MockGitHubServer:
    """Local HTTP server mocking GitHub public REST endpoints for offline sync tests."""

    def __init__(self, routes):
        self.routes = routes
        self.requests = []
        server_ref = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                server_ref.requests.append((self.path, dict(self.headers)))
                route = server_ref.routes.get(self.path)
                if route is None:
                    route = server_ref.routes.get(self.path.lower())
                if route is None:
                    self._send_json(404, {"message": "Not Found"})
                    return
                status, payload = route
                self._send_json(status, payload)

            def _send_json(self, status, payload):
                body = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("x-ratelimit-remaining", "4999")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):  # noqa: A002
                return

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        host, port = self._httpd.server_address
        self.base_url = f"http://{host}:{port}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)


def _repo_payload(
    full_name,
    *,
    private=False,
    disabled=False,
    archived=False,
    language="Rust",
    spdx_id="MIT",
    pushed_at="2026-12-10T08:30:00Z",
    html_url=None,
):
    return {
        "full_name": full_name,
        "private": private,
        "disabled": disabled,
        "archived": archived,
        "html_url": html_url or f"https://github.com/{full_name}",
        "language": language,
        "license": {"spdx_id": spdx_id} if spdx_id is not None else None,
        "pushed_at": pushed_at,
        "description": "Private-free text that must be stripped by projection",
        "owner": {"login": "huiyeo", "email": "should-never-leak@example.com"},
    }


def _release_payload(
    full_name,
    tag_name="v1.2.0",
    *,
    published_at="2026-12-18T12:00:00Z",
    html_url=None,
    assets=None,
    draft=False,
    prerelease=False,
):
    return {
        "tag_name": tag_name,
        "name": f"Release {tag_name} ignored free text",
        "published_at": published_at,
        "html_url": html_url or f"https://github.com/{full_name}/releases/tag/{tag_name}",
        "draft": draft,
        "prerelease": prerelease,
        "author": {"login": "huiyeo", "email": "author-leak@example.com"},
        "assets": assets or [],
    }


def _asset(full_name, tag_name, name, size=1024, download_url=None):
    return {
        "name": name,
        "size": size,
        "browser_download_url": download_url
        or f"https://github.com/{full_name}/releases/download/{tag_name}/{name}",
        "uploader": {"email": "uploader-leak@example.com"},
    }


def _run_sync(projects_dir, snapshot_path, *, api_base_url=None, check=False, token=None):
    cmd = [
        "node",
        str(SYNC_SCRIPT),
        "--projects-dir",
        str(projects_dir),
        "--snapshot-path",
        str(snapshot_path),
    ]
    if check:
        cmd.append("--check")
    env = os.environ.copy()
    if api_base_url is not None:
        env["GITHUB_API_BASE_URL"] = api_base_url
    else:
        env.pop("GITHUB_API_BASE_URL", None)
    if token is not None:
        env["GITHUB_TOKEN"] = token
    else:
        env.pop("GITHUB_TOKEN", None)
    return subprocess.run(cmd, cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=False)


def _run_node_shared(expr):
    script = (
        f"import * as shared from {json.dumps(SHARED_MODULE.as_uri())};\n"
        f"const result = ({expr});\n"
        "console.log(JSON.stringify(result));\n"
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


class TestGitHubSyncAndPrivacyGuard(unittest.TestCase):
    def test_empty_allowlist_skips_network_and_writes_baseline_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            projects_dir = tmp_path / "projects"
            projects_dir.mkdir()
            (projects_dir / "narrative.md").write_text(
                "---\ntitle: Narrative\nfoldedTitle: 叙述\nsummary: No repo\n---\n",
                encoding="utf-8",
            )
            (projects_dir / "draft-tool.md").write_text(
                "---\ntitle: Draft\nfoldedTitle: 草稿\nsummary: Skipped\ndraft: true\ngithubRepo: huiyeo/Secret-Draft\n---\n",
                encoding="utf-8",
            )
            snapshot_path = tmp_path / "snapshot.json"

            with _MockGitHubServer({}) as server:
                res = _run_sync(projects_dir, snapshot_path, api_base_url=server.base_url)
                self.assertEqual(res.returncode, 0, msg=res.stderr)
                self.assertEqual(len(server.requests), 0)

            snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
            self.assertEqual(snapshot, {"schemaVersion": 1, "syncedAt": None, "repos": {}})

            chk = _run_sync(projects_dir, snapshot_path, check=True)
            self.assertEqual(chk.returncode, 0, msg=chk.stderr)

    def test_sync_asset_filtering_priority_404_archived_lowercase_and_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            projects_dir = tmp_path / "projects"
            projects_dir.mkdir()
            (projects_dir / "mem.md").write_text(
                "---\r\n"
                "title: Memory Optimizer\r\n"
                "foldedTitle: 内存整理\r\n"
                "summary: One-click RAM trim\r\n"
                'githubRepo: "huiyeo/Memory-Optimizer"\r\n'
                "---\r\n",
                encoding="utf-8",
            )
            (projects_dir / "norel.md").write_text(
                "---\n"
                "title: Early Tool\n"
                "foldedTitle: 早期工具\n"
                "summary: No releases yet\n"
                "githubRepo: 'huiyeo/Early-Tool'\n"
                "---\n",
                encoding="utf-8",
            )
            (projects_dir / "legacy.md").write_text(
                "---\n"
                "title: Legacy Tool\n"
                "foldedTitle: 旧工具\n"
                "summary: Archived public repo\n"
                "githubRepo: huiyeo/Legacy-Swap # inline comment\n"
                "---\n",
                encoding="utf-8",
            )
            snapshot_path = tmp_path / "snapshot.json"

            mem_assets = [
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "mem-linux.gz", 100),
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "mem-linux.tar.gz", 2000),
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "mem-win.exe.sha256", 64),
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "mem-symbols.pdb", 4096),
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "mem-mac.dmg", 3000),
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "mem-win-b.MSI", 4000),
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "mem-win-a.EXE", 5000),
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "notes.txt", 30),
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "app.blockmap", 80),
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "app.sig", 90),
                _asset("huiyeo/Memory-Optimizer", "v1.4.0", "mem-portable.zip", 1500),
            ]
            routes = {
                "/repos/huiyeo/Memory-Optimizer": (
                    200,
                    _repo_payload("huiyeo/Memory-Optimizer", language="C#", spdx_id="NOASSERTION"),
                ),
                "/repos/huiyeo/Memory-Optimizer/releases/latest": (
                    200,
                    _release_payload("huiyeo/Memory-Optimizer", "v1.4.0", assets=mem_assets),
                ),
                "/repos/huiyeo/Early-Tool": (
                    200,
                    _repo_payload("huiyeo/Early-Tool", language="Go", spdx_id="NONE"),
                ),
                "/repos/huiyeo/Early-Tool/releases/latest": (404, {"message": "Not Found"}),
                "/repos/huiyeo/Legacy-Swap": (
                    200,
                    _repo_payload(
                        "huiyeo/Legacy-Swap",
                        archived=True,
                        language="Rust",
                        spdx_id="MIT",
                        pushed_at="2025-06-01T00:00:00Z",
                    ),
                ),
                "/repos/huiyeo/Legacy-Swap/releases/latest": (
                    200,
                    _release_payload(
                        "huiyeo/Legacy-Swap",
                        "v0.9.0",
                        published_at="2025-05-20T00:00:00Z",
                        assets=[_asset("huiyeo/Legacy-Swap", "v0.9.0", "legacy.tar.gz", 900)],
                    ),
                ),
            }

            with _MockGitHubServer(routes) as server:
                res = _run_sync(projects_dir, snapshot_path, api_base_url=server.base_url, token="test-tok")
                self.assertEqual(res.returncode, 0, msg=res.stderr)
                auth_headers = [headers.get("Authorization") for _, headers in server.requests]
                self.assertTrue(all(h == "Bearer test-tok" for h in auth_headers))

            snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
            self.assertEqual(snapshot["schemaVersion"], 1)
            self.assertIsInstance(snapshot["syncedAt"], str)
            self.assertEqual(
                sorted(snapshot["repos"].keys()),
                ["huiyeo/early-tool", "huiyeo/legacy-swap", "huiyeo/memory-optimizer"],
            )

            mem = snapshot["repos"]["huiyeo/memory-optimizer"]
            self.assertEqual(mem["repo"], "huiyeo/Memory-Optimizer")
            self.assertIsNone(mem["licenseSpdx"])
            self.assertFalse(mem["isArchived"])
            asset_names = [a["name"] for a in mem["latestRelease"]["assets"]]
            self.assertEqual(
                asset_names,
                [
                    "mem-win-a.EXE",
                    "mem-win-b.MSI",
                    "mem-mac.dmg",
                    "mem-linux.tar.gz",
                    "mem-portable.zip",
                ],
            )
            self.assertEqual(
                [a["kind"] for a in mem["latestRelease"]["assets"]],
                ["installer", "installer", "installer", "archive", "archive"],
            )

            early = snapshot["repos"]["huiyeo/early-tool"]
            self.assertIsNone(early["latestRelease"])
            self.assertIsNone(early["licenseSpdx"])

            legacy = snapshot["repos"]["huiyeo/legacy-swap"]
            self.assertTrue(legacy["isArchived"])
            self.assertEqual(legacy["licenseSpdx"], "MIT")
            self.assertEqual(legacy["latestRelease"]["tagName"], "v0.9.0")

            chk = _run_sync(projects_dir, snapshot_path, check=True)
            self.assertEqual(chk.returncode, 0, msg=chk.stderr)

    def test_zero_diff_preserves_synced_at_and_updates_on_semantic_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            projects_dir = tmp_path / "projects"
            projects_dir.mkdir()
            (projects_dir / "tool.md").write_text(
                "---\ntitle: Tool\nfoldedTitle: 工具\nsummary: Test\ngithubRepo: huiyeo/Clear-Swap\n---\n",
                encoding="utf-8",
            )
            snapshot_path = tmp_path / "snapshot.json"

            routes = {
                "/repos/huiyeo/Clear-Swap": (200, _repo_payload("huiyeo/Clear-Swap")),
                "/repos/huiyeo/Clear-Swap/releases/latest": (
                    200,
                    _release_payload(
                        "huiyeo/Clear-Swap",
                        "v1.0.0",
                        assets=[_asset("huiyeo/Clear-Swap", "v1.0.0", "clear-swap.exe", 2048)],
                    ),
                ),
            }

            with _MockGitHubServer(routes) as server:
                first = _run_sync(projects_dir, snapshot_path, api_base_url=server.base_url)
                self.assertEqual(first.returncode, 0, msg=first.stderr)

                seeded = json.loads(snapshot_path.read_text(encoding="utf-8"))
                seeded["syncedAt"] = "2026-01-01T00:00:00.000Z"
                snapshot_path.write_text(json.dumps(seeded, indent=2) + "\n", encoding="utf-8")
                before_bytes = snapshot_path.read_bytes()

                second = _run_sync(projects_dir, snapshot_path, api_base_url=server.base_url)
                self.assertEqual(second.returncode, 0, msg=second.stderr)
                self.assertEqual(snapshot_path.read_bytes(), before_bytes)
                self.assertIn('"event":"no-diff"', second.stdout)

                routes["/repos/huiyeo/Clear-Swap/releases/latest"] = (
                    200,
                    _release_payload(
                        "huiyeo/Clear-Swap",
                        "v1.1.0",
                        assets=[_asset("huiyeo/Clear-Swap", "v1.1.0", "clear-swap.exe", 4096)],
                    ),
                )
                third = _run_sync(projects_dir, snapshot_path, api_base_url=server.base_url)
                self.assertEqual(third.returncode, 0, msg=third.stderr)
                updated = json.loads(snapshot_path.read_text(encoding="utf-8"))
                self.assertNotEqual(updated["syncedAt"], "2026-01-01T00:00:00.000Z")
                self.assertEqual(updated["repos"]["huiyeo/clear-swap"]["latestRelease"]["tagName"], "v1.1.0")

    def test_private_and_disabled_repos_fail_closed_without_overwriting_snapshot(self):
        for label, bad_payload in [
            ("private-true", _repo_payload("huiyeo/Hidden-Tool", private=True)),
            ("private-missing", {k: v for k, v in _repo_payload("huiyeo/Hidden-Tool").items() if k != "private"}),
            ("disabled-true", _repo_payload("huiyeo/Hidden-Tool", disabled=True)),
        ]:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                projects_dir = tmp_path / "projects"
                projects_dir.mkdir()
                (projects_dir / "hidden.md").write_text(
                    "---\ntitle: Hidden\nfoldedTitle: 隐藏\nsummary: Should fail\ngithubRepo: huiyeo/Hidden-Tool\n---\n",
                    encoding="utf-8",
                )
                snapshot_path = tmp_path / "snapshot.json"
                original = json.dumps({"schemaVersion": 1, "syncedAt": None, "repos": {}}, indent=2) + "\n"
                snapshot_path.write_text(original, encoding="utf-8")

                routes = {
                    "/repos/huiyeo/Hidden-Tool": (200, bad_payload),
                    "/repos/huiyeo/Hidden-Tool/releases/latest": (404, {"message": "Not Found"}),
                }
                with _MockGitHubServer(routes) as server:
                    res = _run_sync(projects_dir, snapshot_path, api_base_url=server.base_url)
                    self.assertNotEqual(res.returncode, 0)
                    self.assertEqual(snapshot_path.read_text(encoding="utf-8"), original)

    def test_sync_rejects_non_huiyeo_urls_and_upstream_http_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            projects_dir = tmp_path / "projects"
            projects_dir.mkdir()
            (projects_dir / "tool.md").write_text(
                "---\ntitle: Tool\nfoldedTitle: 工具\nsummary: Test\ngithubRepo: huiyeo/Bad-Url-Tool\n---\n",
                encoding="utf-8",
            )
            snapshot_path = tmp_path / "snapshot.json"
            original = json.dumps({"schemaVersion": 1, "syncedAt": None, "repos": {}}, indent=2) + "\n"
            snapshot_path.write_text(original, encoding="utf-8")

            bad_download_routes = {
                "/repos/huiyeo/Bad-Url-Tool": (200, _repo_payload("huiyeo/Bad-Url-Tool")),
                "/repos/huiyeo/Bad-Url-Tool/releases/latest": (
                    200,
                    _release_payload(
                        "huiyeo/Bad-Url-Tool",
                        "v1.0.0",
                        assets=[
                            _asset(
                                "huiyeo/Bad-Url-Tool",
                                "v1.0.0",
                                "tool.exe",
                                download_url="https://github.com/otheruser/Bad-Url-Tool/releases/download/v1.0.0/tool.exe",
                            )
                        ],
                    ),
                ),
            }
            with _MockGitHubServer(bad_download_routes) as server:
                res = _run_sync(projects_dir, snapshot_path, api_base_url=server.base_url)
                self.assertNotEqual(res.returncode, 0)
                self.assertEqual(snapshot_path.read_text(encoding="utf-8"), original)

            error_routes = {
                "/repos/huiyeo/Bad-Url-Tool": (500, {"message": "Internal Server Error"}),
            }
            with _MockGitHubServer(error_routes) as server:
                res = _run_sync(projects_dir, snapshot_path, api_base_url=server.base_url)
                self.assertNotEqual(res.returncode, 0)
                self.assertEqual(snapshot_path.read_text(encoding="utf-8"), original)

    def test_check_mode_privacy_and_schema_guards(self):
        base_entry = {
            "repo": "huiyeo/Clear-Swap",
            "htmlUrl": "https://github.com/huiyeo/Clear-Swap",
            "primaryLanguage": "Rust",
            "licenseSpdx": "MIT",
            "isArchived": False,
            "pushedAt": "2026-12-10",
            "latestRelease": {
                "tagName": "v1.0.0",
                "publishedAt": "2026-12-11",
                "htmlUrl": "https://github.com/huiyeo/Clear-Swap/releases/tag/v1.0.0",
                "assets": [
                    {
                        "name": "clear-swap.exe",
                        "downloadUrl": "https://github.com/huiyeo/Clear-Swap/releases/download/v1.0.0/clear-swap.exe",
                        "size": 1024,
                        "kind": "installer",
                    }
                ],
            },
        }

        def make_snapshot(repo_key="huiyeo/clear-swap", entry=None):
            return {
                "schemaVersion": 1,
                "syncedAt": "2026-12-20T00:00:00.000Z",
                "repos": {repo_key: entry if entry is not None else json.loads(json.dumps(base_entry))},
            }

        invalid_cases = [
            ("uppercase-key", make_snapshot(repo_key="huiyeo/Clear-Swap")),
            ("unlisted-repo", make_snapshot(repo_key="huiyeo/other-tool", entry={**base_entry, "repo": "huiyeo/other-tool", "htmlUrl": "https://github.com/huiyeo/other-tool"})),
            ("extra-private-key", make_snapshot(entry={**base_entry, "private": True})),
            ("extra-description-key", make_snapshot(entry={**base_entry, "description": "leaked"})),
            ("unnormalized-license", make_snapshot(entry={**base_entry, "licenseSpdx": "NOASSERTION"})),
            (
                "non-huiyeo-download-url",
                make_snapshot(
                    entry={
                        **base_entry,
                        "latestRelease": {
                            **base_entry["latestRelease"],
                            "assets": [
                                {
                                    "name": "clear-swap.exe",
                                    "downloadUrl": "https://evil.example.com/clear-swap.exe",
                                    "size": 1024,
                                    "kind": "installer",
                                }
                            ],
                        },
                    }
                ),
            ),
            (
                "email-pii-in-tag",
                make_snapshot(
                    entry={
                        **base_entry,
                        "latestRelease": {**base_entry["latestRelease"], "tagName": "v1.0-huiyeo@example.com"},
                    }
                ),
            ),
            (
                "email-pii-in-language",
                make_snapshot(entry={**base_entry, "primaryLanguage": "owner@private.org"}),
            ),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            projects_dir = tmp_path / "projects"
            projects_dir.mkdir()
            (projects_dir / "clear-swap.md").write_text(
                "---\ntitle: Clear Swap\nfoldedTitle: 清缓存\nsummary: Utility\ngithubRepo: huiyeo/Clear-Swap\n---\n",
                encoding="utf-8",
            )
            snapshot_path = tmp_path / "snapshot.json"

            snapshot_path.write_text(json.dumps(make_snapshot(), indent=2) + "\n", encoding="utf-8")
            ok_res = _run_sync(projects_dir, snapshot_path, check=True)
            self.assertEqual(ok_res.returncode, 0, msg=ok_res.stderr)

            (projects_dir / "pending-tool.md").write_text(
                "---\ntitle: Pending\nfoldedTitle: 待同步\nsummary: Added in CMS\ngithubRepo: huiyeo/Pending-Tool\n---\n",
                encoding="utf-8",
            )
            pending_res = _run_sync(projects_dir, snapshot_path, check=True)
            self.assertEqual(pending_res.returncode, 0, msg=pending_res.stderr)
            (projects_dir / "pending-tool.md").unlink()

            (projects_dir / "foreign-tool.md").write_text(
                "---\ntitle: Foreign\nfoldedTitle: 外域\nsummary: Bad owner\ngithubRepo: otheruser/Tool\n---\n",
                encoding="utf-8",
            )
            foreign_res = _run_sync(projects_dir, snapshot_path, check=True)
            self.assertNotEqual(foreign_res.returncode, 0)
            (projects_dir / "foreign-tool.md").unlink()

            for case_name, bad_snapshot in invalid_cases:
                with self.subTest(case=case_name):
                    snapshot_path.write_text(json.dumps(bad_snapshot, indent=2) + "\n", encoding="utf-8")
                    res = _run_sync(projects_dir, snapshot_path, check=True)
                    self.assertNotEqual(res.returncode, 0, msg=f"Expected failure for {case_name}")

    def test_shared_module_normalization_downloads_and_sorting(self):
        result = _run_node_shared(
            """(() => {
              const noRelease = shared.selectPrimaryDownload(null);
              const emptyAssets = shared.selectPrimaryDownload({
                tagName: 'v1.0.0',
                publishedAt: '2026-10-01',
                htmlUrl: 'https://github.com/huiyeo/Tool/releases/tag/v1.0.0',
                assets: [],
              });
              const multiAssets = shared.selectPrimaryDownload({
                tagName: 'v1.0.0',
                publishedAt: '2026-10-01',
                htmlUrl: 'https://github.com/huiyeo/Tool/releases/tag/v1.0.0',
                assets: [
                  { name: 'tool.tar.gz', downloadUrl: 'https://github.com/huiyeo/Tool/releases/download/v1.0.0/tool.tar.gz', size: 100, kind: 'archive' },
                  { name: 'tool.dmg', downloadUrl: 'https://github.com/huiyeo/Tool/releases/download/v1.0.0/tool.dmg', size: 200, kind: 'installer' },
                  { name: 'tool.msi', downloadUrl: 'https://github.com/huiyeo/Tool/releases/download/v1.0.0/tool.msi', size: 300, kind: 'installer' },
                ],
              });
              const fallbackYear = shared.normalizeProject(
                { title: 'Plain', foldedTitle: '简述', summary: 'Minimal', githubRepo: 'huiyeo/Plain' },
                null,
              );
              const archivedTool = shared.normalizeProject(
                { title: 'Old', foldedTitle: '旧版', summary: 'Archived', githubRepo: 'huiyeo/Old' },
                {
                  repo: 'huiyeo/Old',
                  htmlUrl: 'https://github.com/huiyeo/Old',
                  primaryLanguage: 'Rust',
                  licenseSpdx: 'NOASSERTION',
                  isArchived: true,
                  pushedAt: '2024-03-01',
                  latestRelease: null,
                },
              );
              const sorted = [
                { id: 'b', order: undefined, displayYear: '2025', latestRelease: null },
                { id: 'a', order: 1, displayYear: '2023', latestRelease: null },
                { id: 'c', order: undefined, displayYear: '2026', latestRelease: { publishedAt: '2026-01-01' } },
                { id: 'd', order: undefined, displayYear: '2026', latestRelease: { publishedAt: '2026-06-01' } },
              ].sort(shared.compareProjects).map((item) => item.id);
              return { noRelease, emptyAssets, multiAssets, fallbackYear, archivedTool, sorted };
            })()"""
        )

        self.assertIsNone(result["noRelease"])
        self.assertEqual(
            result["emptyAssets"],
            {
                "downloadUrl": "https://github.com/huiyeo/Tool/releases/tag/v1.0.0",
                "name": None,
                "size": None,
                "kind": "release-page",
            },
        )
        self.assertEqual(result["multiAssets"]["name"], "tool.msi")
        self.assertIsInstance(result["fallbackYear"]["displayYear"], str)
        self.assertEqual(result["fallbackYear"]["archetype"], "tool")
        self.assertEqual(result["fallbackYear"]["displayStatus"], "开源中")
        self.assertEqual(result["archivedTool"]["displayYear"], "2024")
        self.assertEqual(result["archivedTool"]["displayStack"], "Rust")
        self.assertEqual(result["archivedTool"]["displayStatus"], "已归档")
        self.assertEqual(result["sorted"], ["a", "d", "c", "b"])

    def test_workflows_encode_sha256_checkout_and_least_privilege_boundaries(self):
        ci_text = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        sync_text = (REPO_ROOT / ".github" / "workflows" / "sync-github-projects.yml").read_text(encoding="utf-8")

        self.assertIn("workflow_call:", ci_text)
        self.assertEqual(ci_text.count("ref: ${{ inputs.ref || github.sha }}"), 2)
        self.assertIn("inputs.deploy == true", ci_text)
        self.assertIn('"${INPUT_DEPLOY}" == "true"', ci_text)

        self.assertIn("group: sync-github-projects", sync_text)
        self.assertIn("contents: write", sync_text)
        self.assertIn("contents: read", sync_text)
        self.assertIn("uses: ./.github/workflows/ci.yml", sync_text)
        self.assertIn("ref: ${{ needs.sync.outputs.sha }}", sync_text)
        self.assertIn("deploy: true", sync_text)
        self.assertNotIn("npm ci", sync_text)
        self.assertNotIn("playwright", sync_text.lower())

    def test_check_sh_workflow_call_guard_rejects_misconfigurations(self):
        check_sh = (REPO_ROOT / "scripts" / "check.sh").read_text(encoding="utf-8")
        marker_start = "# 3. Verify GitHub workflows use actions/checkout@v7+"
        marker_end = "# 4. Verify non-content code"
        start = check_sh.index(marker_start)
        end = check_sh.index(marker_end)
        guard_code = "import re\nfrom pathlib import Path\n" + check_sh[start:end]

        cases = [
            (
                "event-name-single-quote",
                "on:\n  workflow_call:\njobs:\n  d:\n    if: github.event_name == 'workflow_call'\n    steps:\n      - uses: actions/checkout@v7\n        with:\n          ref: ${{ inputs.ref || github.sha }}\n",
                True,
            ),
            (
                "event-name-double-quote",
                'on:\n  workflow_call:\njobs:\n  d:\n    if: github.event_name == "workflow_call"\n    steps:\n      - uses: actions/checkout@v7\n        with:\n          ref: ${{ inputs.ref || github.sha }}\n',
                True,
            ),
            (
                "missing-with-ref",
                "on:\n  workflow_call:\njobs:\n  c:\n    steps:\n      - uses: actions/checkout@v7\n      - run: echo ok\n",
                True,
            ),
            (
                "valid-workflow-call",
                "on:\n  workflow_call:\n    inputs:\n      ref:\n        type: string\njobs:\n  c:\n    steps:\n      - uses: actions/checkout@v7\n        with:\n          ref: ${{ inputs.ref || github.sha }}\n",
                False,
            ),
        ]

        for label, wf_body, should_fail in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as tmp:
                wf_dir = Path(tmp) / ".github" / "workflows"
                wf_dir.mkdir(parents=True)
                (wf_dir / "ci.yml").write_text(wf_body, encoding="utf-8")
                res = subprocess.run(
                    ["python3", "-c", guard_code],
                    cwd=tmp,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if should_fail:
                    self.assertNotEqual(res.returncode, 0, msg=f"Expected failure for {label}")
                else:
                    self.assertEqual(res.returncode, 0, msg=res.stderr)


if __name__ == "__main__":
    unittest.main()

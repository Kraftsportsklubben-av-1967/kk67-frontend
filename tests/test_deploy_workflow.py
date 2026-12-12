from pathlib import Path
import json
import os
import re
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT.joinpath(".github", "workflows", "deploy-frontend.yml").read_text(
    encoding="utf-8"
)


class DeploymentWorkflowTests(unittest.TestCase):
    def test_workflow_runs_only_when_requested_manually(self):
        events = WORKFLOW.split("\non:\n", 1)[1].split("\npermissions:\n", 1)[0]
        self.assertEqual(re.findall(r"^  (\w+):", events, re.MULTILINE), ["workflow_dispatch"])
        self.assertIn("publish_statistics:", events)
        self.assertIn("type: boolean", events)
        self.assertIn("default: false", events)

    def test_uses_ubuntu_with_powershell(self):
        self.assertRegex(WORKFLOW, r"(?m)^\s+runs-on: ubuntu-latest$")
        self.assertIn("shell: pwsh", WORKFLOW)

    def test_checks_out_only_its_own_repository(self):
        self.assertEqual(
            len(re.findall(r"^\s+uses:\s+actions/checkout@", WORKFLOW, re.MULTILINE)),
            1,
        )
        self.assertNotRegex(WORKFLOW, r"(?m)^\s+repository:")
        self.assertNotIn("kk67-docker", WORKFLOW)
        self.assertNotIn("git clone", WORKFLOW)
        self.assertIn(r"& .\scripts\upload-frontend.ps1", WORKFLOW)

    def test_production_upload_requires_a_manual_default_branch_run(self):
        upload = WORKFLOW.split("      - name: Upload frontend using FTPS\n", 1)[1]
        guard = re.search(r"^        if: (.+)$", upload, re.MULTILINE).group(1)
        self.assertEqual(
            guard,
            "github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/master' && !inputs.publish_statistics",
        )
        self.assertIn("cancel-in-progress: false", WORKFLOW)
        self.assertIn("contents: read", WORKFLOW)
        self.assertNotIn("pull_request_target", WORKFLOW)

    def test_maps_key_is_only_available_to_manual_production_builds(self):
        build = WORKFLOW.split("      - name: Build frontend\n", 1)[1].split(
            "\n      - name: ", 1
        )[0]
        self.assertIn(
            "VITE_GOOGLE_API_KEY: ${{ github.event_name == 'workflow_dispatch' && "
            "github.ref == 'refs/heads/master' && !inputs.publish_statistics && secrets.VITE_GOOGLE_API_KEY || '' }}",
            build,
        )
        validation = textwrap.dedent(
            build.split("        run: |\n", 1)[1].rsplit("          yarn build", 1)[0]
        )
        for event, ref, key, stats_only, should_fail in (
            ("pull_request", "refs/pull/1/merge", "", "false", False),
            ("push", "refs/heads/master", "", "false", False),
            ("workflow_dispatch", "refs/heads/master", "", "false", True),
            ("workflow_dispatch", "refs/heads/feature", "", "false", False),
            ("workflow_dispatch", "refs/heads/master", "test-maps-key", "false", False),
            ("workflow_dispatch", "refs/heads/master", "", "true", False),
        ):
            with self.subTest(event=event, ref=ref, key_present=bool(key), stats_only=stats_only):
                result = subprocess.run(
                    [
                        "pwsh",
                        "-NoLogo",
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        validation,
                    ],
                    env={
                        **os.environ,
                        "GITHUB_EVENT_NAME": event,
                        "GITHUB_REF": ref,
                        "VITE_GOOGLE_API_KEY": key,
                        "PUBLISH_STATISTICS": stats_only,
                    },
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(result.returncode != 0, should_fail, result.stderr)
                if should_fail:
                    self.assertIn("Configure the VITE_GOOGLE_API_KEY", result.stderr)

    def test_ci_skips_unchanged_images_using_deployment_state(self):
        self.assertRegex(
            WORKFLOW,
            r"upload-frontend\.ps1[^\r\n]*-SkipUnchangedImages",
        )

    def test_statistics_publication_requires_explicit_manual_opt_in(self):
        for name in (
            "Check existing statistics publication",
            "Upload statistics using FTPS",
            "Verify published statistics",
        ):
            step = WORKFLOW.split(f"      - name: {name}\n", 1)[1].split(
                "\n      - name: ", 1
            )[0]
            guard = re.search(r"^        if: (.+)$", step, re.MULTILINE).group(1)
            self.assertEqual(
                guard, "github.event_name == 'workflow_dispatch' && inputs.publish_statistics"
            )
        self.assertIn(
            "group: frontend-${{ inputs.publish_statistics && 'refs/heads/master' || github.ref }}",
            WORKFLOW,
        )

    def test_statistics_are_checked_before_upload_and_catalog_is_published_last(self):
        steps = [
            WORKFLOW.index(f"      - name: {name}\n")
            for name in (
                "Run tests",
                "Prepare statistics bundle",
                "Build frontend",
                "Check existing statistics publication",
                "Upload statistics using FTPS",
                "Verify published statistics",
            )
        ]
        self.assertEqual(steps, sorted(steps))
        self.assertRegex(WORKFLOW, r"Send-FtpsDirectory[^\r\n]*-PublishLast index\.json")
        self.assertIn("-RemotePath webroots/r1058728/public/stats", WORKFLOW)

    def test_statistics_upload_creates_media_paths_before_publishing_only_the_catalog(self):
        step = WORKFLOW.split("      - name: Upload statistics using FTPS\n", 1)[1].split(
            "\n      - name: ", 1
        )[0]
        script = textwrap.dedent(step.split("        run: |\n", 1)[1])
        harness = r"""
$ErrorActionPreference = 'Stop'
function Import-Module {}
function Send-FtpsDirectory {
    param($SourcePath, $FtpHost, $RemotePath, $Credential, $PublishLast)
    @{
        remote = $RemotePath
        publishLast = $PublishLast
        files = @(Get-ChildItem -File -Recurse -LiteralPath $SourcePath |
            ForEach-Object { [IO.Path]::GetRelativePath($SourcePath, $_.FullName).Replace('\', '/') })
    } | ConvertTo-Json -Compress | Add-Content -LiteralPath $env:UPLOAD_LOG
    if ($env:FAIL_PDFS -eq 'true' -and -not $PublishLast) { throw 'PDF upload failed' }
}
"""
        for fail_pdfs in ("false", "true"):
            with self.subTest(fail_pdfs=fail_pdfs), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                stats = root.joinpath("assets", "public", "stats")
                stats.joinpath("2026-12-01").mkdir(parents=True)
                stats.joinpath("index.json").write_text("catalog", encoding="utf-8")
                stats.joinpath("2026-12-01", "main.pdf").write_bytes(b"%PDF-main")
                stats.joinpath("2026-12-01", "history.pdf").write_bytes(b"%PDF-history")
                root.joinpath("assets", "public", "unrelated.jpg").write_bytes(b"not uploaded")
                runner_temp = root.joinpath("runner")
                runner_temp.mkdir()
                log = root.joinpath("uploads.jsonl")
                result = subprocess.run(
                    ["pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", harness + script],
                    cwd=root,
                    env={
                        **os.environ,
                        "FTP_USERNAME": "test-user",
                        "FTP_PASSWORD": "test-password",
                        "RUNNER_TEMP": str(runner_temp),
                        "UPLOAD_LOG": str(log),
                        "FAIL_PDFS": fail_pdfs,
                    },
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(result.returncode != 0, fail_pdfs == "true", result.stderr)
                uploads = [json.loads(line) for line in log.read_text().splitlines()]
                self.assertEqual(uploads[0]["remote"], "webroots/r1058728")
                self.assertEqual(
                    set(uploads[0]["files"]),
                    {"public/stats/2026-12-01/main.pdf", "public/stats/2026-12-01/history.pdf"},
                )
                if fail_pdfs == "true":
                    self.assertEqual(len(uploads), 1)
                else:
                    self.assertEqual(len(uploads), 2)
                    self.assertEqual(uploads[1]["remote"], "webroots/r1058728/public/stats")
                    self.assertEqual(uploads[1]["files"], ["index.json"])
                    self.assertEqual(uploads[1]["publishLast"], "index.json")
                self.assertEqual(stats.joinpath("index.json").read_text(), "catalog")


if __name__ == "__main__":
    unittest.main()

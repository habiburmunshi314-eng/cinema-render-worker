"""Offline tests for the V13 workflow's embedded shell safety helpers."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github/workflows/render_worker.yml'
if not WORKFLOW.exists():
    WORKFLOW = ROOT / 'scripts/render_worker_template.yml'


def helper_text():
    fixture = os.environ.get('V13_TEST_HELPER')
    if fixture:
        return Path(fixture).read_text(encoding='utf-8')
    text = WORKFLOW.read_text(encoding='utf-8')
    match = re.search(r'^  V13_SAFETY: \|\n((?:    [^\n]*\n)+)', text, re.M)
    if not match:
        raise AssertionError('embedded safety helper missing')
    return ''.join(line[4:] + '\n' for line in match.group(1).splitlines())


class WorkerSafety(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cwd = Path(self.tmp.name)
        self.env = dict(os.environ, FORMAT_TYPE='1', DURATION_MODE='5',
                        RESUME_TAG='', CASE_TOPIC='test',
                        BTAG='v13-matrix-123-1', ENGINE_SHA='a' * 40,
                        GITHUB_RUN_ID='123', GITHUB_RUN_ATTEMPT='1',
                        DELIVERY_OK='1', PVT='local-fixture', RTAG_OUT='render-123')

    def shell(self, body, ok=True, **env):
        proc = subprocess.run(['bash', '-eo', 'pipefail', '-c', helper_text() + '\n' + body],
                              cwd=self.cwd, env=dict(self.env, **env), text=True,
                              capture_output=True, timeout=20)
        self.assertEqual(proc.returncode == 0, ok, proc.stderr)
        return proc.stdout

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.cwd, text=True,
                                       stderr=subprocess.DEVNULL).strip()

    def repo(self):
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        (self.cwd / 'fixture.txt').write_text('fixture\n')
        self.git('add', 'fixture.txt')
        self.git('commit', '-qm', 'fixture')
        self.git('init', '--bare', '-q', 'remote.git')
        self.git('remote', 'add', 'origin', str(self.cwd / 'remote.git'))
        self.env['ENGINE_SHA'] = self.git('rev-parse', 'HEAD')

    def test_literal_multiline_topic(self):
        topic = '"$(touch injected)"\n--help; `touch injected`'
        self.assertEqual(self.shell('v13_validate_inputs; printf "%s" "--topic=$CASE_TOPIC"', CASE_TOPIC=topic), '--topic=' + topic)
        self.assertFalse((self.cwd / 'injected').exists())

    def test_empty_topic(self):
        self.assertEqual(self.shell('v13_validate_inputs; printf "%s" "$CASE_TOPIC"', CASE_TOPIC=''), 'AUTO')

    def test_invalid_format(self):
        self.shell('v13_validate_inputs', ok=False, FORMAT_TYPE='1;false')

    def test_invalid_duration(self):
        self.shell('v13_validate_inputs', ok=False, DURATION_MODE='4')

    def test_resume_tag_validation(self):
        self.shell('v13_validate_inputs', RESUME_TAG='v13-matrix-555-2')
        for tag in ('tmp-matrix-555', 'v13-matrix-1-1/evil', '--help', 'v13-matrix-0-1'):
            with self.subTest(tag=tag):
                self.shell('v13_validate_inputs', ok=False, RESUME_TAG=tag)

    def test_engine_identity(self):
        self.repo()
        self.shell('v13_identity')
        self.shell('v13_identity', ok=False, ENGINE_SHA='b' * 40)
        self.shell('v13_identity', ok=False, BTAG='other')

    def test_marker_roundtrip(self):
        self.shell('mkdir matrix_bundle; v13_write_marker matrix_bundle; tar -czf prep.tar matrix_bundle; v13_check_marker prep.tar matrix_bundle')
        self.shell('v13_check_marker prep.tar matrix_bundle', ok=False, ENGINE_SHA='b' * 40)
        self.shell('v13_check_marker prep.tar matrix_bundle', ok=False, BTAG='v13-matrix-456-1')
        self.shell('v13_check_marker prep.tar wrong_dir', ok=False)

    def test_missing_marker(self):
        self.shell('mkdir matrix_bundle; tar -cf prep.tar matrix_bundle; v13_check_marker prep.tar matrix_bundle', ok=False)

    def test_immutable_tag(self):
        self.repo()
        self.shell('v13_ensure_tag "$BTAG"; v13_ensure_tag "$BTAG"')
        original = self.env['ENGINE_SHA']
        (self.cwd / 'fixture.txt').write_text('new\n')
        self.git('commit', '-qam', 'new')
        self.env['ENGINE_SHA'] = self.git('rev-parse', 'HEAD')
        self.shell('v13_ensure_tag "$BTAG"', ok=False)
        self.assertEqual(self.git('ls-remote', '--refs', 'origin', 'refs/tags/' + self.env['BTAG']).split()[0], original)

    def test_cleanup_ownership(self):
        self.shell('v13_cleanup_allowed')
        for env in ({'DELIVERY_OK':'0'}, {'RESUME_TAG':'v13-matrix-123-1'},
                    {'BTAG':'v13-matrix-999-1'}, {'GITHUB_RUN_ATTEMPT':'2'}):
            with self.subTest(env=env):
                self.shell('v13_cleanup_allowed', ok=False, **env)

    def test_release_download(self):
        self.shell('gh() { printf test > prep.tar; }; v13_fetch_archive prep.tar _bus_fixture prep_part_; test "$(cat prep.tar)" = test')

    def test_git_fallback(self):
        self.repo()
        (self.cwd / 'prep_part_aa').write_text('abc')
        (self.cwd / 'prep_part_ab').write_text('def')
        self.git('add', 'prep_part_aa', 'prep_part_ab')
        self.git('commit', '-qm', 'parts')
        self.git('push', '-q', 'origin', 'HEAD:refs/heads/_bus_fixture')
        self.shell('gh() { return 1; }; v13_fetch_archive prep.tar _bus_fixture prep_part_; test "$(cat prep.tar)" = abcdef')

    def test_missing_archive(self):
        self.repo()
        self.shell('gh() { printf partial > prep.tar; return 1; }; v13_fetch_archive prep.tar _bus_missing prep_part_', ok=False)
        self.assertFalse((self.cwd / 'prep.tar').exists())

    def test_remote_upload_confirmation(self):
        self.shell('printf abc > final.zip; gh() { printf \'%s\' \'{"assets":[{"name":"final.zip","size":3,"state":"uploaded"}]}\'; }; v13_asset_uploaded final.zip')
        for asset in ('{"name":"final.zip","size":2,"state":"uploaded"}', '{"name":"other.zip","size":3,"state":"uploaded"}', '{"name":"final.zip","size":3,"state":"starter"}'):
            self.shell('printf abc > final.zip; gh() { printf \'%s\' \'{"assets":[' + asset + ']}\'; }; v13_asset_uploaded final.zip', ok=False)


if __name__ == '__main__':
    unittest.main()

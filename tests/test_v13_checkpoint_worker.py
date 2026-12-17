"""Offline tests for PR-03 release lookup and context propagation."""
import json
import os
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


def helpers():
    fixture = os.environ.get('V13_PR03_TEST_HELPER')
    if fixture:
        return Path(fixture).read_text(encoding='utf-8')
    path = ROOT / '.github/workflows/render_worker.yml'
    if not path.exists():
        path = ROOT / 'scripts/render_worker_template.yml'
    match = re.search(r'^    v13_cp_bind\(\) \{\n(.*?)\n\njobs:', path.read_text(encoding='utf-8'), re.M | re.S)
    if not match:
        raise AssertionError('PR-03 workflow helpers missing')
    return 'v13_cp_bind() {\n' + '\n'.join(line[4:] for line in match.group(1).splitlines()) + '\n'


class WorkerCheckpointTests(unittest.TestCase):
    def run_shell(self, body, assets=(), remote='', gh_rc=0, git_rc=0):
        env = dict(os.environ, BTAG='v13-matrix-123-1', ENGINE_SHA='a'*40,
                   PVT='fixture', V13_CP_INPUT_HASH='b'*64,
                   V13_PREP_DIGEST='stale', ASSETS=json.dumps({'assets': list(assets)}),
                   REMOTE=remote, GH_RC=str(gh_rc), GIT_RC=str(git_rc))
        mock = '''
gh() { if [[ "$GH_RC" != 0 ]]; then return "$GH_RC"; fi; printf '%s' "$ASSETS"; }
git() { if [[ "$GIT_RC" != 0 ]]; then return "$GIT_RC"; fi; printf '%s' "$REMOTE"; }
'''
        return subprocess.run(['bash', '-eo', 'pipefail', '-c', helpers() + mock + body], env=env, capture_output=True, text=True, timeout=10)

    def lookup(self, **kwargs):
        return self.run_shell('v13_archive_exists prep_bundle.tar _bus_fixture', **kwargs).returncode

    def test_uploaded_asset(self):
        self.assertEqual(self.lookup(assets=[{'name':'prep_bundle.tar','state':'uploaded'}], git_rc=1), 0)

    def test_confirmed_missing(self):
        self.assertEqual(self.lookup(), 1)

    def test_git_fallback_present(self):
        self.assertEqual(self.lookup(remote='fixture-ref'), 0)

    def test_incomplete_asset(self):
        self.assertEqual(self.lookup(assets=[{'name':'prep_bundle.tar','state':'starter'}]), 2)

    def test_release_lookup_failure(self):
        self.assertEqual(self.lookup(gh_rc=1), 2)

    def test_branch_lookup_failure(self):
        self.assertEqual(self.lookup(git_rc=1), 2)

    def test_duplicate_asset_rejected(self):
        self.assertEqual(self.lookup(assets=[{'name':'prep_bundle.tar','state':'uploaded'}]*2), 2)

    def test_bind_exports_context_and_clears_stale_digest(self):
        r = self.run_shell('v13_cp_bind; python3 -c "import os; print(os.environ[\'V13_CP_TAG\'], os.environ[\'V13_CP_ENGINE_SHA\'], os.environ[\'V13_CP_INPUT_HASH\'], os.environ[\'V13_CP_ENABLED\'], os.environ[\'V13_CP_REPO\'], os.environ.get(\'V13_PREP_DIGEST\'))"')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), 'v13-matrix-123-1 ' + 'a'*40 + ' ' + 'b'*64 + ' 1 fixture None')


if __name__ == '__main__':
    unittest.main()

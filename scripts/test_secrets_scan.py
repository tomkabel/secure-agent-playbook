"""Exercise the installed secrets scan recipe with offline synthetic scanners."""

import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import tempfile
import unittest


PLAY = Path(__file__).resolve().parents[1] / 'plugins/code-security-skills/plays/secrets-scan.md'
RECIPE = PLAY.read_text().split('```bash\n', 1)[1].split('\n```', 1)[0]
MARKERS = ('SYNTH_ROOT', 'SYNTH_DIR', 'SYNTH_BASE', 'SYNTH_VALUE', 'SYNTH_DIAGNOSTIC')
FILE = 'SYNTH_DIR/SYNTH_BASE'

SCANNER = '''#!/usr/bin/env python3
import json, os, pathlib, sys

name = pathlib.Path(sys.argv[0]).name
cwd = pathlib.Path.cwd()
mode = sys.argv[1]
history = mode == 'git'
behavior = os.environ['SCANNER_FIXTURE']
updates = sys.argv.count('--no-update') + (behavior == 'wrapper')
with open(os.environ['INVOCATIONS'], 'a') as log:
    print(json.dumps([str(cwd), mode, updates]), file=log)

if name == 'trufflehog':
    assert sys.argv.count('--no-verification') == 1
    if updates == 2:
        print("trufflehog: error: flag 'no-update' cannot be repeated, try --help", file=sys.stderr)
        sys.exit(1)
    assert updates == 1
    if behavior == 'mixed' and not history:
        print('SYNTH_DIAGNOSTIC', file=sys.stderr)
        sys.exit(1)
    if behavior == 'malformed' and history:
        print('[{SYNTH_DIAGNOSTIC')
        sys.exit(0)
    if behavior == 'extra-diagnostic' and history:
        print("trufflehog: error: flag 'no-update' cannot be repeated, try --help", file=sys.stderr)
        print('SYNTH_DIAGNOSTIC', file=sys.stderr)
        sys.exit(1)
    location = {'file': 'SYNTH_DIR/SYNTH_BASE', 'line': 1}
    if history:
        location.update(commit='a'*40, timestamp='2026-12-27 12:00:00 +0000')
    hits = [] if behavior == 'clean' else [
        {'DetectorName': 'Fixture', 'Verified': False, 'Raw': 'SYNTH_VALUE',
         'SourceMetadata': {'Data': {'Git' if history else 'Filesystem': location}}}
    ] * 2
    for finding in hits:
        print(json.dumps(finding))
    print(json.dumps({'level': 'info-0', 'msg': 'finished scanning',
                      'verified_secrets': 0, 'unverified_secrets': len(hits)}), file=sys.stderr)
else:
    report = next(flag.split('=', 1)[1] for flag in sys.argv if flag.startswith('--report-path='))
    hits = [{'RuleID': 'fixture', 'File': 'SYNTH_DIR/SYNTH_BASE',
             'StartLine': 1, 'Secret': 'SYNTH_VALUE'}] * 2
    pathlib.Path(report).write_text(json.dumps(hits))
    print('12:00PM WRN leaks found: 2', file=sys.stderr)
    sys.exit(10)
'''


@unittest.skipUnless(all(shutil.which(tool) for tool in ('bash', 'jq', 'git', 'tar', 'grep', 'realpath')),
                     'scan recipe requires Bash, jq, Git and GNU utilities')
class TestSecretsScan(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        work = Path(temp.name)
        self.repo = work / MARKERS[0]
        source = self.repo / FILE
        source.parent.mkdir(parents=True)
        source.write_text('SYNTH_VALUE SYNTH_VALUE\n')
        for args in (['init', '-q'], ['add', '.'],
                     ['-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                      '-c', 'commit.gpgSign=false', 'commit', '-qm', 'Fixture']):
            subprocess.run(['git', '-C', self.repo, *args], check=True, capture_output=True)
        self.bin = work / 'bin'
        self.bin.mkdir()
        self.invocations = work / 'invocations'
        for name in ('gitleaks', 'trufflehog'):
            stub = self.bin / name
            stub.write_text(SCANNER)
            stub.chmod(0o700)

    def scan(self, scanner, behavior='', path=None):
        self.invocations.unlink(missing_ok=True)
        recipe = (RECIPE.replace('scanner=gitleaks ', f'scanner={scanner} ')
                  .replace('"<absolute_repo_path>"', shlex.quote(str(self.repo)))
                  .replace('"<absolute_path>"', shlex.quote(str(self.repo if path is None else path)))
                  .replace('\n<regex>\n', '\nSYNTH_VALUE\n'))
        env = dict(os.environ, PATH=f'{self.bin}:{os.environ["PATH"]}',
                   SCANNER_FIXTURE=behavior, INVOCATIONS=str(self.invocations))
        result = subprocess.run(['bash', '-c', recipe], env=env, text=True, capture_output=True, timeout=15)
        self.calls = ([json.loads(line) for line in self.invocations.read_text().splitlines()]
                      if self.invocations.exists() else [])
        for marker in MARKERS:
            self.assertNotIn(marker, result.stdout + result.stderr)
        retained = re.findall(r'^Private scan directory retained: (\S+)$', result.stderr, re.M)
        self.scratch = Path(retained[0]) if retained else None
        if self.scratch:
            self.addCleanup(shutil.rmtree, self.scratch)
            self.assertEqual(len(retained), 1)
            self.assertEqual(stat.S_IMODE(self.scratch.stat().st_mode), 0o700)
            self.assertFalse(self.scratch.is_relative_to(self.repo))
        else:
            self.assertTrue(all(not Path(cwd).exists() for cwd, _, _ in self.calls))
        return result

    def test_gitleaks_findings_complete_with_distinct_references(self):
        result = self.scan('gitleaks')
        self.assertEqual(result.returncode, 0)
        self.assertIsNone(self.scratch)
        for scope in ('files', 'history'):
            for ordinal in (1, 2):
                self.assertIn(f'{scope}-{ordinal}\tfixture\t1\t', result.stdout)

    def test_trufflehog_stock_wrapper_and_clean_partial(self):
        for fixture, expected in (('stock', [1]), ('wrapper', [2, 1]), ('clean', [1])):
            with self.subTest(fixture=fixture):
                result = self.scan('trufflehog', fixture)
                self.assertEqual(result.returncode, 2)
                self.assertIsNone(self.scratch)
                self.assertIn('ref and merge coverage unverified', result.stderr)
                self.assertEqual([(mode, count) for _, mode, count in self.calls],
                                 [(mode, count) for mode in ('git', 'filesystem') for count in expected])
                if fixture == 'clean':
                    self.assertNotIn('\tFixture\t', result.stdout)
                else:
                    for scope in ('files', 'history'):
                        for ordinal in (1, 2):
                            self.assertIn(f'{scope}-{ordinal}\tFixture\t1\t', result.stdout)

    def test_mixed_failure_retains_diagnostics_and_history_lookup(self):
        result = self.scan('trufflehog', 'mixed')
        self.assertEqual(result.returncode, 1)
        self.assertIn('partial (TruffleHog ref and merge coverage unverified)', result.stderr)
        self.assertIn('Working tree: incomplete', result.stderr)
        self.assertIsNotNone(self.scratch)
        self.assertIn('SYNTH_DIAGNOSTIC', (self.scratch / 'files.log').read_text())
        hit = json.loads((self.scratch / 'history.json').read_text().splitlines()[1])
        self.assertEqual(hit['SourceMetadata']['Data']['Git']['file'], FILE)
        self.assertEqual([mode for _, mode, _ in self.calls], ['git', 'filesystem'])

    def test_malformed_and_additional_diagnostics_do_not_retry(self):
        for fixture in ('malformed', 'extra-diagnostic'):
            with self.subTest(fixture=fixture):
                result = self.scan('trufflehog', fixture)
                self.assertEqual(result.returncode, 1)
                self.assertIn('Git history: incomplete', result.stderr)
                self.assertIn('Working tree: scanner completed', result.stdout)
                self.assertIsNotNone(self.scratch)
                self.assertEqual([mode for _, mode, _ in self.calls], ['git', 'filesystem'])

    def test_patterns_read_working_tree_and_history_privately(self):
        result = self.scan('patterns')
        self.assertEqual(result.returncode, 0)
        self.assertIn('history-1\tpattern\t', result.stdout)
        self.assertIn('files-1\tpattern\t1\nfiles-2\tpattern\t1\n', result.stdout)
        self.assertIn('partial coverage', result.stdout)
        result = self.scan('patterns', path=self.repo / 'SYNTH_DIR' / 'missing')
        self.assertEqual(result.returncode, 1)
        self.assertIn('Working tree: not scanned', result.stderr)
        self.assertIsNotNone(self.scratch)
        self.assertIn('SYNTH_DIR', (self.scratch / 'files-setup.log').read_text())
        self.assertIn(f'history-1\t{FILE}\t', (self.scratch / 'history.locations').read_text())

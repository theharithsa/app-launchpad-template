import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
spec = importlib.util.spec_from_file_location('foundation', ROOT / 'scripts/check_foundation.py')
foundation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(foundation)

class FoundationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()

    def fixture(self):
        root = self.base / 'repo'
        for name in (*foundation.REQUIRED, 'project.json'):
            output = root / name
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, output)
        for name in ('scripts', 'skills', '.agents', '.claude', '.github', 'schemas', 'docs'):
            shutil.copytree(ROOT / name, root / name, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns('__pycache__'))
        return root

    def pending_project(self, root):
        file = root / 'project.json'
        project = json.loads(file.read_text(encoding='utf-8'))
        project['name'] = None
        project['template']['revision'] = None
        for key in foundation.DECISIONS:
            project['decisions'][key] = {'status': 'needs-user-input', 'value': None, 'approval': None}
        file.write_text(json.dumps(project), encoding='utf-8', newline='\n')
        return project

    def test_discovery_gate_requires_decisions_and_provenance(self):
        root = self.fixture()
        project = self.pending_project(root)
        self.assertEqual(foundation.validate(root), [])
        self.assertIn('Record the source template commit SHA', foundation.validate(root, ready=True))
        project['name'] = 'Synthetic app'
        project['template']['revision'] = 'a' * 40
        for key in foundation.DECISIONS:
            project['decisions'][key] = {'status': 'approved', 'value': 'Synthetic choice', 'approval': 'Test fixture'}
        (root / 'project.json').write_text(json.dumps(project), encoding='utf-8', newline='\n')
        self.assertEqual(foundation.validate(root, ready=True), [])
        project['decisions']['hosting']['approval'] = None
        (root / 'project.json').write_text(json.dumps(project), encoding='utf-8', newline='\n')
        self.assertTrue(foundation.validate(root, ready=True))

    def test_claude_entry_rejects_drift(self):
        root = self.fixture()
        entry = root / '.claude/skills/app-launchpad/SKILL.md'
        entry.write_text(entry.read_text(encoding='utf-8') + 'drift\n', encoding='utf-8')
        self.assertIn('Claude entry differs from canonical skill: app-launchpad', foundation.validate(root))

    def test_malformed_configuration_and_missing_files_fail(self):
        root = self.fixture()
        for invalid in ('[]', '{broken', '{"schemaVersion":1,"decisions":[]}'):
            (root / 'project.json').write_text(invalid, encoding='utf-8', newline='\n')
            self.assertTrue(foundation.validate(root))
        (root / 'AGENTS.md').unlink()
        (root / 'qa/evidence.json').write_text('[]', encoding='utf-8', newline='\n')
        self.assertTrue(any('Missing required' in error for error in foundation.validate(root)))
        self.assertTrue(any('evidence' in error for error in foundation.validate(root)))

    def test_version_metadata_and_release_notes_must_agree(self):
        root = self.fixture()
        (root / 'CHANGELOG.md').write_text('# Application changelog\n\n## [7.0.0]', encoding='utf-8', newline='\n')
        self.assertEqual(foundation.validate(root), [])
        for name, replacement, error in [
            ('TEMPLATE_VERSION', '1.09.0',
             'TEMPLATE_VERSION: invalid SemVer (numeric identifiers cannot have leading zeros)'),
            ('README.md', 'stale version', 'README template version differs from TEMPLATE_VERSION'),
            ('docs/template-changelog.md', '# Template changelog\n\n## [0.0.0]',
             'Newest template changelog version differs from TEMPLATE_VERSION'),
        ]:
            file = root / name
            before = file.read_text(encoding='utf-8')
            file.write_text(replacement, encoding='utf-8', newline='\n')
            self.assertIn(error, foundation.validate(root), name)
            file.write_text(before, encoding='utf-8', newline='\n')
        project = json.loads((root / 'project.json').read_text(encoding='utf-8'))
        project['template']['version'] = '0.0.0'
        (root / 'project.json').write_text(json.dumps(project), encoding='utf-8', newline='\n')
        self.assertIn('Project template version differs from TEMPLATE_VERSION', foundation.validate(root))

    def test_non_json_numeric_constants_are_rejected(self):
        root = self.fixture()
        project = json.loads((root/'project.json').read_text(encoding='utf-8'))
        project['extra'] = float('nan')
        (root/'project.json').write_text(json.dumps(project), encoding='utf-8', newline='\n')
        errors = foundation.validate(root)
        self.assertTrue(any('Invalid JSON numeric constant' in error for error in errors), errors)

    def test_stale_explicit_template_version_in_root_changelog_is_rejected(self):
        root = self.fixture()
        file = root / 'CHANGELOG.md'
        file.write_text('Template version **0.0.0**', encoding='utf-8', newline='\n')
        self.assertIn('Root changelog template version differs from TEMPLATE_VERSION', foundation.validate(root))
        file.write_text('Application releases: 7.0.0. See docs/template-changelog.md for template history.',
                        encoding='utf-8', newline='\n')
        self.assertEqual(foundation.validate(root), [])

    def test_pr_requires_a_registered_skill_change(self):
        root = self.fixture()

        def git(*args):
            return subprocess.check_output(['git', *args], cwd=root, encoding='utf-8', timeout=15).strip()

        def commit(label):
            git('add', '-A')
            git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.test',
                '-c', 'commit.gpgsign=false', 'commit', '-qm', label)

        git('init', '-q')
        commit('Generated app')
        base = git('rev-parse', 'HEAD')
        self.assertEqual(foundation.check_repository_skill_update(root, base), [])
        (root / 'README.md').write_text('App update', encoding='utf-8')
        (root / 'skills/extra.md').write_text('Unregistered notes', encoding='utf-8')
        commit('No registered skill changed')
        self.assertEqual(foundation.check_repository_skill_update(root, base),
                         ['Update a registered skill under skills/ in the same pull request'])
        skill = root / 'skills/project-testing/SKILL.md'
        skill.write_text(skill.read_text(encoding='utf-8') + '\nVerify the app update.\n', encoding='utf-8')
        commit('Update testing skill')
        self.assertEqual(foundation.check_repository_skill_update(root, base), [])

    def test_released_changelog_sections_are_frozen(self):
        root = self.fixture()
        file = root / 'docs/template-changelog.md'
        old = '# Changelog\n\n## [1.14.3] - released\n\n- Published notes.\n'
        file.write_text(old, encoding='utf-8', newline='\n')
        for args in [
            ('init', '-q'),
            ('add', 'docs/template-changelog.md'),
            ('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.test',
             '-c', 'commit.gpgSign=false', 'commit', '-qm', 'Baseline'),
            ('tag', 'v1.14.3'),
        ]:
            subprocess.run(['git', *args], cwd=root, check=True, capture_output=True, timeout=10)
        next_release = old.replace('## [1.14.3]', '## [1.15.0] - Unreleased\n\n- New work.\n\n## [1.14.3]')
        file.write_text(next_release, encoding='utf-8', newline='\n')
        self.assertEqual(foundation.check_released_changelog(root, 'HEAD'), [])
        for altered in (next_release.replace('Published notes.', 'Changed notes.'), next_release.split('## [1.14.3]')[0]):
            file.write_text(altered, encoding='utf-8', newline='\n')
            self.assertEqual(foundation.check_released_changelog(root, 'HEAD'),
                             ['Released template changelog section changed: v1.14.3'])

    def test_bundled_skill_edits_require_the_app_and_dt_obs_version_bumps(self):
        root = self.fixture()

        def git(*args):
            return subprocess.check_output(['git', *args], cwd=root, encoding='utf-8', timeout=15).strip()

        def commit(label):
            git('add', '.')
            git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.test',
                '-c', 'commit.gpgsign=false', 'commit', '-qm', label)

        git('init', '-q')
        commit('Published template')
        base = git('rev-parse', 'HEAD')
        skill = root / '.agents/skills/dt-obs/SKILL.md'
        source = skill.read_text(encoding='utf-8')
        skill.write_text(source + '\nA candidate-only example.\n', encoding='utf-8')
        commit('Changed bundled skill')
        template_error = 'Bump TEMPLATE_VERSION when changing a bundled skill'
        dt_error = 'Bump dt-obs metadata.version when changing the bundled dt-obs skill'
        self.assertEqual(foundation.check_skill_release(root, base), [template_error, dt_error])
        (root / 'TEMPLATE_VERSION').write_text('99.0.0\n', encoding='utf-8')
        self.assertEqual(foundation.check_skill_release(root, base), [dt_error])
        skill.write_text(source.replace(f'version: "{foundation.skill_version(source)}"', 'version: "99.0.0"'),
                         encoding='utf-8')
        self.assertEqual(foundation.check_skill_release(root, base), [])

    def test_semver_identifiers(self):
        from contracts import SEMVER_PATTERN
        for good in ('0.0.0','1.9.0','1.10.0','1.9.0-rc.1','1.9.0+build.09'):
            self.assertIsNotNone(re.fullmatch(SEMVER_PATTERN, good), good)
        for bad in ('01.9.0','1.09.0','1.9.00','1.9.0-01','1.9','v1.9.0','1.9.0-'):
            self.assertIsNone(re.fullmatch(SEMVER_PATTERN, bad), bad)

    def test_json_output_and_failure_exit_status(self):
        root = self.fixture()
        self.pending_project(root)
        command = [sys.executable, str(ROOT/'scripts/check_foundation.py'), '--root', str(root),
                   '--pr-base', '', '--skill-base', '', '--json']
        result = subprocess.run(command, capture_output=True, text=True, timeout=10, encoding='utf-8')
        payload = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(payload, {'ok': True, 'errors': [], 'ready': False})
        result = subprocess.run(command+['--ready'], capture_output=True, text=True, timeout=10, encoding='utf-8')
        payload = json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(payload['ok'])
        self.assertTrue(payload['ready'])
        self.assertEqual(payload['errors'], sorted(set(payload['errors'])))

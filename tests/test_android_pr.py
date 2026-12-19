import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from android_pr import CONTEXTS, configuration, verify_outputs
from repository_ruleset import build_ruleset


class AndroidVerificationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.config = json.loads((ROOT / 'examples/android/android-pr.json').read_text(encoding='utf-8'))
        self.config['reports'] = {
            'debug apk': 'build/debug.apk', 'release bundle': 'build/release.aab', 'mapping': 'build/mapping.txt',
            'release lint': 'build/lint.xml', 'jvm tests': 'build/unit.xml', 'emulator flows': 'build/emulator.xml',
        }
        self.write('.github/android-pr.json', json.dumps(self.config))
        self.write('gradlew', '# Synthetic wrapper')

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
        return path

    def test_missing_build_lint_failure_and_signed_bundle_are_rejected(self):
        config, gradle = configuration(self.root)
        with self.assertRaisesRegex(ValueError, 'no report'):
            verify_outputs(gradle, config, 'debug apk')
        self.write('build/lint.xml', '<issues><issue severity="Error"/></issues>')
        with self.assertRaisesRegex(ValueError, 'lint report'):
            verify_outputs(gradle, config, 'release lint')
        with zipfile.ZipFile(gradle / 'build/release.aab', 'w') as archive:
            archive.writestr('BundleConfig.pb', 'config')
            archive.writestr('META-INF/CERT.RSA', 'unexpected signature')
        with self.assertRaisesRegex(ValueError, 'unsigned app bundle'):
            verify_outputs(gradle, config, 'release bundle')
        with zipfile.ZipFile(gradle / 'build/release.aab', 'w') as archive:
            archive.writestr('BundleConfig.pb', 'config')
        with self.assertRaisesRegex(ValueError, 'mapping'):
            verify_outputs(gradle, config, 'release bundle')
        self.write('build/mapping.txt', 'example.app.App -> a:')
        self.assertEqual(verify_outputs(gradle, config, 'release bundle'), 1)

    def test_failed_skipped_and_empty_tests_fail(self):
        config, gradle = configuration(self.root)
        for report in ('<testsuite/>', '<testsuite><testcase><failure/></testcase></testsuite>',
                       '<testsuite><testcase><skipped/></testcase></testsuite>'):
            self.write('build/unit.xml', report)
            with self.assertRaises(ValueError):
                verify_outputs(gradle, config, 'jvm tests')
        self.write('build/unit.xml', '<testsuite><testcase classname="AppTest" name="test"/></testsuite>')
        self.assertEqual(verify_outputs(gradle, config, 'jvm tests'), 1)

    def test_all_emulator_flows_must_run(self):
        config, gradle = configuration(self.root)
        cases = [test.split('#') for test in config['flows'].values()]
        for total in (len(cases) - 1, len(cases)):
            body = ''.join(f'<testcase classname="{name}" name="{test}"/>' for name, test in cases[:total])
            self.write('build/emulator.xml', f'<testsuite>{body}</testsuite>')
            if total == len(cases):
                self.assertEqual(verify_outputs(gradle, config, 'emulator flows'), total)
            else:
                with self.assertRaisesRegex(ValueError, 'Missing Android emulator tests'):
                    verify_outputs(gradle, config, 'emulator flows')

    def test_gradle_failure_does_not_use_stale_output(self):
        from android_pr import main

        with patch('sys.argv', ['android_pr.py', 'run', 'debug apk']), patch('pathlib.Path.cwd', return_value=self.root):
            with patch('android_pr.subprocess.run', side_effect=subprocess.CalledProcessError(1, 'gradlew')):
                with patch('sys.stderr'), self.assertRaises(SystemExit) as exit:
                    main()
        self.assertEqual(exit.exception.code, 1)
        self.assertFalse((self.root / 'android-check.json').exists())

    def test_android_protection_has_all_checks_from_actions(self):
        template = build_ruleset()
        android = build_ruleset(android=True)
        self.assertNotEqual(template['name'], android['name'])
        expected = [{'context': name, 'integration_id': 15368} for name in ('foundation', *CONTEXTS)]
        status = next(rule['parameters'] for rule in android['rules'] if rule['type'] == 'required_status_checks')
        self.assertEqual(status['required_status_checks'], expected)
        self.assertTrue(status['strict_required_status_checks_policy'])

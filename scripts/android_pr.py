"""Run an Android PR check and verify its artifacts or test reports."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree
import zipfile


CHECKS = {
    'debug apk': ('assemble', 'debugVariant'),
    'release bundle': ('bundle', 'releaseVariant'),
    'release lint': ('lint', 'releaseVariant'),
    'jvm tests': ('test', 'debugVariant'),
    'emulator flows': ('connected', 'debugVariant'),
}
CONTEXTS = tuple(f'Android {check}' for check in CHECKS)
FLOWS = {'launch', 'navigation', 'create-edit-save-reopen', 'denied-or-invalid', 'offline-recovery'}
TEST_SUFFIX = {'jvm tests': 'UnitTest', 'emulator flows': 'AndroidTest'}


def configuration(root):
    config = json.loads((root / '.github/android-pr.json').read_text(encoding='utf-8'))
    fields = {'java': r'\d{2}', 'compileSdk': r'\d{2}(\.\d+)?', 'buildTools': r'\d+\.\d+\.\d+',
              'emulatorApi': r'\d{2}', 'module': r'(?::[A-Za-z0-9_-]+)+',
              'debugVariant': r'[A-Z][A-Za-z0-9]*', 'releaseVariant': r'[A-Z][A-Za-z0-9]*'}
    for name, pattern in fields.items():
        if not isinstance(config[name], str) or not re.fullmatch(pattern, config[name]):
            raise ValueError(f'Android configuration has an invalid {name}')
    path = root / config['gradleRoot']
    if not path.resolve().is_relative_to(root) or not (path / 'gradlew').is_file():
        raise ValueError('Android gradleRoot must contain the checked-in Gradle wrapper')
    reports = config['reports']
    expected = set(CHECKS) | {'mapping'}
    if set(reports) != expected:
        raise ValueError(f'Android configuration needs report patterns for {", ".join(sorted(expected))}')
    for pattern in reports.values():
        if Path(pattern).is_absolute() or '..' in Path(pattern).parts:
            raise ValueError('Android report paths must stay inside the Gradle root')
    flows = config['flows']
    if not FLOWS <= set(flows) or len(set(flows.values())) != len(flows) or any(
        not isinstance(test, str) or test.count('#') != 1 or not all(test.split('#')) for test in flows.values()
    ):
        raise ValueError('Android emulator flows need distinct class#method names for every required journey')
    return config, path


def reports_for(root, config, check):
    reports = sorted(path for path in root.glob(config['reports'][check])
                     if path.is_file() and path.resolve().is_relative_to(root.resolve()))
    if not reports or any(path.stat().st_size == 0 for path in reports):
        raise ValueError(f'Android {check} produced no report or an empty output')
    return reports


def verify_tests(paths, required):
    tests = set()
    for path in paths:
        document = ElementTree.parse(path).getroot()
        if document.tag not in ('testsuite', 'testsuites'):
            raise ValueError('Expected Android JUnit XML')
        cases = list(document.iter('testcase'))
        if not cases:
            raise ValueError('Android test report contains an empty suite')
        for case in cases:
            if any(case.find(outcome) is not None for outcome in ('error', 'failure', 'skipped')):
                raise ValueError('Android report contains a failed or skipped test')
            tests.add(f"{case.get('classname', '')}#{case.get('name', '')}")
    missing = set(required) - tests
    if missing:
        raise ValueError(f'Missing Android emulator tests: {", ".join(sorted(missing))}')
    return len(tests)


def verify_outputs(root, config, check):
    paths = reports_for(root, config, check)
    if check in TEST_SUFFIX:
        expected = config['flows'].values() if check == 'emulator flows' else ()
        return verify_tests(paths, expected)
    if check == 'release lint':
        for path in paths:
            issues = ElementTree.parse(path).getroot()
            if issues.tag != 'issues' or any(issue.get('severity') in ('Error', 'Fatal') for issue in issues):
                raise ValueError('Android release lint report is invalid or contains an error')
        return len(paths)
    for path in paths:
        with zipfile.ZipFile(path) as artifact:
            names = artifact.namelist()
        if check == 'debug apk' and 'AndroidManifest.xml' not in names:
            raise ValueError('Android debug artifact does not contain an APK manifest')
        if check == 'release bundle' and ('BundleConfig.pb' not in names or any(
            re.fullmatch(r'META-INF/[^/]+\.(SF|RSA|DSA|EC)', name, re.IGNORECASE) for name in names
        )):
            raise ValueError('Android release artifact must be an unsigned app bundle')
    if check == 'release bundle':
        reports_for(root, config, 'mapping')
    return len(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('config', 'run', 'verify'))
    parser.add_argument('check', nargs='?', choices=CHECKS)
    args = parser.parse_args()
    root = Path.cwd().resolve()
    try:
        config, gradle = configuration(root)
        if args.mode == 'config':
            for field in ('java', 'compileSdk', 'buildTools', 'emulatorApi'):
                print(f'{field}={config[field]}')
            return
        if not args.check:
            parser.error('Select an Android check')
        if args.mode == 'run':
            verb, variant = CHECKS[args.check]
            task = f"{config['module']}:{verb}{config[variant]}{TEST_SUFFIX.get(args.check, '')}"
            subprocess.run(['./gradlew', task, '--no-daemon'], cwd=gradle, check=True)
        count = verify_outputs(gradle, config, args.check)
        receipt = {'check': args.check, 'verified': count, 'sha': os.environ.get('GITHUB_SHA')}
        Path('android-check.json').write_text(json.dumps(receipt) + '\n', encoding='utf-8')
        print(json.dumps(receipt))
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError, ElementTree.ParseError,
            zipfile.BadZipFile) as error:
        parser.exit(1, f'Android verification failed: {error}\n')


if __name__ == '__main__':
    main()

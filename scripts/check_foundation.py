#!/usr/bin/env python3
"""Validate repository structure and metadata; --ready also checks discovery decisions."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from contracts import DECISIONS, SEMVER_PATTERN
from schema_validation import load_json, validate_record
from skill_catalog import validate_catalog

REQUIRED = ('TEMPLATE_VERSION', 'README.md', 'CHANGELOG.md', 'docs/template-changelog.md',
            'docs/versioning.md', 'AGENTS.md', 'docs/project-brief.md', 'docs/decisions.md',
            'docs/coverage.md', 'docs/release-plan.md', 'docs/testing.md', 'docs/delivery.md',
            'SECURITY.md', 'LICENSE', 'qa/evidence.json', '.agents/skills/app-launchpad/SKILL.md',
            '.agents/skills/dt-obs/SKILL.md')
APP_LAUNCHPAD = '.agents/skills/app-launchpad/'
DT_OBS = '.agents/skills/dt-obs/'


def skill_version(source):
    frontmatter = source.split('---', 2)
    if len(frontmatter) != 3 or frontmatter[0]:
        return None
    version = re.search(r'^metadata:\s*\n  version: "([^"]+)"$', frontmatter[1], re.MULTILINE)
    return version[1] if version else None


def check_repository_skill_update(root, base):
    """Compare committed content and both inventories, including removed paths."""
    def git(*args):
        return subprocess.run(['git', *args], cwd=root, check=True, capture_output=True,
                              encoding='utf-8', timeout=15).stdout

    changed = set(git('diff', '--name-only', '--no-renames', '-z', base, 'HEAD', '--').split('\0'))
    changed.discard('')
    if not changed:
        return []
    catalog_path = 'skills/catalog.json'
    tracked = set(git('ls-tree', '-r', '--name-only', '-z', base).split('\0'))
    current = json.loads(git('show', 'HEAD:' + catalog_path))
    catalogs = [current]
    if catalog_path in tracked and catalog_path in changed:
        catalogs.append(json.loads(git('show', base + ':' + catalog_path)))

    def meaningful(path):
        if path not in changed or not path.startswith('skills/') or not (root / path).is_file():
            return False
        before = git('show', base + ':' + path) if path in tracked else ''
        after = git('show', 'HEAD:' + path)
        return re.sub(r'\s+', '', before) != re.sub(r'\s+', '', after)

    skills = {item['path'] for item in current['skills'] if item['path'].startswith('skills/')}
    required = set()
    for inventory in catalogs:
        registered = {item['id']: item['path'] for item in inventory['skills']}
        for service in inventory['services']:
            if any(path == src or path.startswith(src.rstrip('/') + '/')
                   for src in service['sourcePaths'] for path in changed):
                required.update((registered[service['skillId']], service['continuation']))
    if not required and not any(meaningful(path) for path in skills):
        return ['Update a registered skill under skills/ in the same pull request']
    return [f'Update {path} with a substantive change for its service'
            for path in sorted(required) if not meaningful(path)]


def check_skill_release(root, base):
    def git(*args, check=True):
        return subprocess.run(['git', *args], cwd=root, check=check, capture_output=True, text=True,
                              encoding='utf-8', timeout=15)

    changed = git('diff', '--name-only', base, 'HEAD', '--', APP_LAUNCHPAD, DT_OBS).stdout.splitlines()
    if not changed:
        return []
    errors = []
    old_template = git('show', f'{base}:TEMPLATE_VERSION').stdout.strip()
    if (root / 'TEMPLATE_VERSION').read_text(encoding='utf-8').strip() == old_template:
        errors.append('Bump TEMPLATE_VERSION when changing a bundled skill')
    if any(path.startswith(DT_OBS) for path in changed):
        before = git('show', f'{base}:{DT_OBS}SKILL.md', check=False)
        after = (root / DT_OBS / 'SKILL.md').read_text(encoding='utf-8')
        if before.returncode == 0 and skill_version(before.stdout) == skill_version(after):
            errors.append('Bump dt-obs metadata.version when changing the bundled dt-obs skill')
    return errors


def check_released_changelog(root, base):
    def git(*args):
        return subprocess.run(['git', *args], cwd=root, check=True, capture_output=True,
                              text=True, encoding='utf-8', timeout=15).stdout

    def sections(changelog):
        headings = list(re.finditer(r'^## \[([^\]]+)\]', changelog, re.MULTILINE))
        entries = {}
        for index, heading in enumerate(headings):
            end = headings[index + 1].start() if index + 1 < len(headings) else len(changelog)
            entries.setdefault(heading[1], []).append(changelog[heading.start():end].rstrip())
        return entries

    tags = git('tag', '--merged', base, '--list', 'v*').splitlines()
    path = 'docs/template-changelog.md'
    before = sections(git('show', f'{base}:{path}'))
    after = sections((root / path).read_text(encoding='utf-8'))
    return [
        f'Released template changelog section changed: {tag}'
        for tag in tags
        if tag[1:] in before and before[tag[1:]] != after.get(tag[1:])
    ]


def read_record(root, filename, name, errors):
    try:
        value = load_json(root / filename)
    except (OSError, ValueError) as error:
        errors.append(f'{filename}: {error}')
        return None
    errors.extend(f'{filename}: {error}' for error in validate_record(root, name, value))
    return value


def claude_entry(root, name):
    canonical = root / '.agents/skills' / name / 'SKILL.md'
    description = re.search(r'^description: (.+)$', canonical.read_text(encoding='utf-8'), re.MULTILINE)
    if not description:
        raise ValueError(f'Canonical skill description is missing: {name}')
    target = f'../../../.agents/skills/{name}/SKILL.md'
    return f'''---
name: {name}
description: {description[1]}
---

# {name}

Read the [canonical {name} skill]({target}) and use its relevant references for the task.
'''


def validate(root, ready=False):
    root = root.resolve()
    errors = []
    for name in REQUIRED:
        if not (root / name).is_file():
            errors.append('Missing required file: ' + name)
    version = None
    try:
        version = (root / 'TEMPLATE_VERSION').read_text(encoding='utf-8').strip()
        if not re.fullmatch(SEMVER_PATTERN, version):
            errors.append('TEMPLATE_VERSION: invalid SemVer (numeric identifiers cannot have leading zeros)')
        if f'Template version: **{version}**' not in (root / 'README.md').read_text(encoding='utf-8'):
            errors.append('README template version differs from TEMPLATE_VERSION')
        changelog = (root / 'CHANGELOG.md').read_text(encoding='utf-8')
        named_versions = re.findall(r'Template version\s+\*\*([^*]+)\*\*', changelog)
        if any(named != version for named in named_versions):
            errors.append('Root changelog template version differs from TEMPLATE_VERSION')
        headings = re.findall(r'^## \[([^\]]+)\]', (root / 'docs/template-changelog.md').read_text(encoding='utf-8'), re.MULTILINE)
        if not headings or headings[0] != version:
            errors.append('Newest template changelog version differs from TEMPLATE_VERSION')
        app_version = skill_version((root / APP_LAUNCHPAD / 'SKILL.md').read_text(encoding='utf-8'))
        if app_version != version:
            errors.append('App Launchpad skill version differs from TEMPLATE_VERSION')
        dt_version = skill_version((root / DT_OBS / 'SKILL.md').read_text(encoding='utf-8'))
        if dt_version is None or not re.fullmatch(SEMVER_PATTERN, dt_version):
            errors.append('dt-obs metadata.version must be valid SemVer')
    except (OSError, ValueError) as error:
        errors.append('Invalid template version: ' + str(error))
    project = read_record(root, 'project.json', 'project', errors)
    if isinstance(project, dict):
        template = project.get('template')
        if isinstance(template, dict) and template.get('version') != version:
            errors.append('Project template version differs from TEMPLATE_VERSION')
        if ready:
            if not isinstance(project.get('name'), str) or not project['name'].strip():
                errors.append('Project name is required')
            if not isinstance(template, dict) or not re.fullmatch('[0-9a-f]{40}', str(template.get('revision', ''))):
                errors.append('Record the source template commit SHA')
            decisions = project.get('decisions')
            if isinstance(decisions, dict):
                for key in DECISIONS:
                    decision = decisions.get(key)
                    if not isinstance(decision, dict):
                        continue
                    if decision.get('status') not in ('approved', 'not-applicable'):
                        errors.append('Unresolved decision: ' + key)
                    for field in ('value', 'approval'):
                        if not isinstance(decision.get(field), str) or not decision[field].strip():
                            errors.append(f'{key} needs {field}')
    read_record(root, 'qa/evidence.json', 'evidence', errors)
    errors.extend(validate_catalog(root))
    for skill in ('app-launchpad', 'dt-obs'):
        path = root / '.claude/skills' / skill / 'SKILL.md'
        try:
            if path.read_text(encoding='utf-8') != claude_entry(root, skill):
                errors.append(f'Claude entry differs from canonical skill: {skill}')
        except (OSError, ValueError) as error:
            errors.append(f'Cannot validate Claude entry for {skill}: {error}')
    return sorted(set(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--ready', action='store_true')
    parser.add_argument('--json', action='store_true', dest='json_output')
    parser.add_argument('--pr-base', default=os.environ.get('APP_LAUNCHPAD_PR_BASE'))
    parser.add_argument('--skill-base', default=os.environ.get('APP_LAUNCHPAD_RELEASE_BASE'))
    args = parser.parse_args()
    errors = validate(args.root, args.ready)
    if args.pr_base and not errors:
        try:
            errors = check_repository_skill_update(args.root, args.pr_base)
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            errors = ['Could not verify repository skill changes against the PR base revision']
    if args.skill_base and not errors:
        try:
            errors = sorted(check_skill_release(args.root, args.skill_base)
                            + check_released_changelog(args.root, args.skill_base))
        except (OSError, subprocess.SubprocessError):
            errors = ['Could not verify release metadata against the base revision']
    if args.json_output:
        print(json.dumps({'ok': not errors, 'errors': errors, 'ready': args.ready}, indent=2))
    else:
        for error in errors:
            print('ERROR: ' + error)
        if not errors:
            print('Discovery gate passed; application/release checks still required.' if args.ready
                  else 'Foundation structure passed; application readiness not evaluated.')
    raise SystemExit(bool(errors))

if __name__ == '__main__':
    main()

"""Service ownership checks against real Git commit trees."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_foundation import check_repository_skill_update


class ServiceGate(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, encoding='utf-8', timeout=15).strip()

    def save(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding='utf-8', newline='')

    def commit(self):
        self.git('add', '-A')
        self.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.test',
                 '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Fixture')
        return self.git('rev-parse', 'HEAD')

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git('init', '-q')
        self.git('config', 'core.autocrlf', 'false')
        self.catalog = {'skills': [], 'services': []}
        for service in ('app', 'functions'):
            skill = 'skills/' + service + '/SKILL.md'
            notes = 'skills/' + service + '/continuation.md'
            self.catalog['skills'].append({'id': service, 'path': skill})
            self.catalog['services'].append({'skillId': service, 'sourcePaths': [service], 'continuation': notes})
            self.save(skill, 'Read this.\n')
            self.save(notes, 'Prior checks.\n')
            self.save(service + '/file', 'old')
        self.save('skills/catalog.json', json.dumps(self.catalog))
        self.base = self.commit()

    def errors(self):
        self.commit()
        return check_repository_skill_update(self.root, self.base)

    def test_both_files_for_all_owners_after_rename(self):
        (self.root / 'functions/file').rename(self.root / 'app/moved')
        self.save('skills/app/SKILL.md', 'Updated client')
        self.save('skills/app/continuation.md', 'Client checked')
        self.assertEqual(len(self.errors()), 2)
        self.save('skills/functions/SKILL.md', ' Read\tthis.  \r\n')
        self.save('skills/functions/continuation.md', 'Server checked')
        self.assertIn('skills/functions/SKILL.md', self.errors()[0])
        self.save('skills/functions/SKILL.md', 'Updated server')
        self.assertEqual(self.errors(), [])

    def test_cannot_change_mapping_to_avoid_original_owner(self):
        self.save('functions/new', 'checkout')
        self.catalog['services'][1]['sourcePaths'] = ['elsewhere']
        self.save('skills/catalog.json', json.dumps(self.catalog))
        self.save('skills/app/SKILL.md', 'Unrelated update')
        self.assertEqual(len(self.errors()), 2)
        self.save('skills/functions/SKILL.md', 'Service change')
        self.assertIn('continuation.md', self.errors()[0])

    def test_path_boundary_and_whitespace_only_fallback(self):
        self.save('apple/example', 'example')
        self.save('skills/app/SKILL.md', ' Read this.  \r\n')
        self.assertTrue(self.errors())
        self.save('skills/app/SKILL.md', 'Updated example')
        self.assertEqual(self.errors(), [])

    def test_new_source_in_inventory_and_deleted_continuation(self):
        self.catalog['services'][0]['sourcePaths'].append('pkg')
        self.save('skills/catalog.json', json.dumps(self.catalog))
        self.save('pkg/nested/a', 'new')
        self.save('skills/app/SKILL.md', 'Package contract')
        (self.root / 'skills/app/continuation.md').unlink()
        self.assertIn('skills/app/continuation.md', self.errors()[0])

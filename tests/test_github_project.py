from datetime import date
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from github_project import assign_intake, verify_onboarding


def connection(*nodes):
    return {'nodes': list(nodes), 'pageInfo': {'hasNextPage': False}}


class PortfolioFixture:
    def __init__(self, kind):
        self.repo = f'example/{kind}-app'
        self.repo_url = f'https://github.com/{self.repo}'
        self.issue_url = f'{self.repo_url}/issues/10'
        self.milestone = f'{self.repo_url}/milestone/1'
        self.release = f'{self.repo_url}/releases/tag/v1.0.0'
        self.project = 'https://github.com/users/example/projects/3'
        self.iterations = [{'id': 'active', 'title': 'Sprint 3', 'startDate': '2026-12-10', 'duration': 14}]
        self.item = None
        self.labels = []
        self.changes = []

    def request(self, endpoint, *, method='GET', payload=None):
        if endpoint == 'graphql':
            variables = payload['variables']
            if 'addProjectV2ItemById(' in payload['query']:
                self.changes.append('add')
                self.item = {'id': 'item', 'project': {'id': 'board'}, 'isArchived': False, 'status': None}
            elif 'updateProjectV2ItemFieldValue(' in payload['query']:
                self.changes.append(variables['field'])
                if variables['field'] == 'status':
                    self.item['status'] = {'name': 'Planned'}
                else:
                    self.item['sprint'] = {'iterationId': variables['value']['iterationId'], 'title': 'Sprint 3'}
            views = ('Backlog', 'Sprint planning', 'Milestones', 'Roadmap', 'Kanban')
            workflows = ('Auto-add to project', 'Item closed', 'Item reopened', 'Pull request merged')
            board = {'id': 'board', 'url': self.project, 'public': True, 'closed': False,
                     'repositories': connection({'nameWithOwner': self.repo}),
                     'views': connection(*({'name': name} for name in views)),
                     'workflows': connection(*({'name': name, 'enabled': True} for name in workflows)),
                     'status': {'id': 'status', 'options': [{'id': 'planned', 'name': 'Planned'}]},
                     'sprint': {'id': 'sprint', 'configuration': {'iterations': self.iterations}}}
            return {'data': {'repositoryOwner': {'projectV2': board},
                             'repository': {'visibility': 'PUBLIC', 'isArchived': False,
                                            'issue': {'projectItems': connection(*([self.item] if self.item else []))}}}}
        if endpoint == f'repos/{self.repo}':
            return {'visibility': 'public', 'archived': False, 'html_url': self.repo_url, 'default_branch': 'main'}
        if endpoint == f'repos/{self.repo}/issues/10':
            return {'state': 'open', 'labels': [{'name': name} for name in self.labels], 'node_id': 'issue',
                    'html_url': self.issue_url, 'milestone': {'html_url': self.milestone}}
        if '/actions/workflows/' in endpoint:
            return {'state': 'active'}
        if endpoint.endswith('/variables/APP_LAUNCHPAD_PROJECT_NUMBER'):
            return {'value': '3'}
        if endpoint.endswith('/secrets/APP_LAUNCHPAD_PROJECT_TOKEN'):
            return {'name': 'APP_LAUNCHPAD_PROJECT_TOKEN'}
        if endpoint == f'repos/{self.repo}/releases/latest':
            return {'tag_name': 'v1.0.0', 'html_url': self.release, 'published_at': '2026-12-19T00:00:00Z'}
        raise AssertionError(endpoint)

    def feed(self):
        return {'directoryOwners': ['example'],
                'projects': [{'url': self.project, 'repos': [self.repo],
                              'items': [{'url': self.issue_url, 'repo': self.repo, 'status': 'Planned',
                                         'sprint': 'active', 'milestone': self.milestone}]}],
                'repositories': {self.repo: {'published': {'tagName': 'v1.0.0', 'url': self.release}}}}

    def intake(self, today=date(2026, 12, 19)):
        return assign_intake(self.repo, 3, 10, 'Sprint', today, self.request)

    def verify(self, feed, **options):
        return verify_onboarding(self.repo, 3, 10, 'Sprint', self.request, feed, **options)


class GitHubProjectTests(unittest.TestCase):
    def test_same_gate_for_new_web_and_mobile_apps(self):
        for kind in ('web', 'ios', 'android'):
            with self.subTest(kind=kind):
                fixture = PortfolioFixture(kind)
                self.assertEqual(fixture.intake()['result'], 'assigned')
                self.assertEqual(fixture.changes, ['add', 'status', 'sprint'])
                result = fixture.verify(fixture.feed(), board_settings=True, tag='v1.0.0')
                self.assertTrue(result['ok'], result)
                self.assertEqual(result['sprint'], 'Sprint 3')
                self.assertEqual(fixture.intake()['result'], 'preserved')
                self.assertEqual(fixture.changes, ['add', 'status', 'sprint'])

    def test_preserve_deferred_work_and_previous_sprint(self):
        fixture = PortfolioFixture('android')
        fixture.labels = ['status: deferred']
        self.assertEqual(fixture.intake()['result'], 'preserved')
        self.assertEqual(fixture.changes, [])
        fixture.labels = []
        fixture.item = {'id': 'item', 'project': {'id': 'board'}, 'isArchived': False,
                        'status': {'name': 'Backlog'}, 'sprint': {'iterationId': 'previous'}}
        self.assertEqual(fixture.intake()['result'], 'preserved')
        self.assertEqual(fixture.changes, [])

    def test_no_active_sprint_does_not_write_and_end_date_is_exclusive(self):
        fixture = PortfolioFixture('web')
        with self.assertRaisesRegex(ValueError, 'needs exactly one active sprint'):
            fixture.intake(date(2026, 12, 24))
        self.assertEqual(fixture.changes, [])

    def test_missing_pipeline_and_release_evidence_fails(self):
        fixture = PortfolioFixture('web')
        fixture.intake()
        feed = fixture.feed()
        feed['projects'][0]['items'][0]['sprint'] = 'wrong'
        result = fixture.verify(feed, tag='v2.0.0')
        self.assertFalse(result['ok'])
        self.assertEqual(result['missing'], [
            'Verify the default intake repository and auto-add filter in Project settings',
            'Pipeline status, sprint, or milestone differs from GitHub',
            'GitHub latest published release is missing the expected v2.0.0',
        ])

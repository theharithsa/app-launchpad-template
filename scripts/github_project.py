"""Verify App Launchpad onboarding or assign an issue to the active sprint."""
import argparse
from datetime import UTC, date, datetime, timedelta
import json
import os
import re
import subprocess
from urllib.request import urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from github_intake import GitHubError, api

PIPELINE = 'https://pipeline.theharithsanotes.com/api/v1/portfolio'
VIEWS = {'backlog', 'sprint planning', 'milestones', 'roadmap', 'kanban'}
WORKFLOWS = {'auto-add to project', 'item closed', 'item reopened', 'pull request merged'}
DEFERRED_LABELS = {'deferred', 'status: deferred', 'wontfix'}
QUERY = """
query($owner:String!, $repo:String!, $project:Int!, $issue:Int!, $iteration:String!) {
  repositoryOwner(login:$owner) {
    ... on User { projectV2(number:$project) { ...Board } }
    ... on Organization { projectV2(number:$project) { ...Board } }
  }
  repository(owner:$owner,name:$repo) {
    visibility isArchived
    issue(number:$issue) {
      projectItems(first:100) {
        nodes {
          id isArchived project { id }
          status:fieldValueByName(name:"Status") {
            ... on ProjectV2ItemFieldSingleSelectValue { name }
          }
          sprint:fieldValueByName(name:$iteration) {
            ... on ProjectV2ItemFieldIterationValue { iterationId title }
          }
        }
        pageInfo { hasNextPage }
      }
    }
  }
}
fragment Board on ProjectV2 {
  id url public closed
  repositories(first:100) { nodes { nameWithOwner } pageInfo { hasNextPage } }
  views(first:100) { nodes { name } pageInfo { hasNextPage } }
  workflows(first:100) { nodes { name enabled } pageInfo { hasNextPage } }
  status:field(name:"Status") { ... on ProjectV2SingleSelectField { id options { id name } } }
  sprint:field(name:$iteration) {
    ... on ProjectV2IterationField {
      id
      configuration { iterations { id title startDate duration } }
    }
  }
}
"""


def graphql(query, variables, request):
    result = request('graphql', method='POST', payload={'query': query, 'variables': variables})
    if result.get('errors') or not isinstance(result.get('data'), dict):
        raise ValueError('GitHub Project query failed; check the Project schema and credential permissions')
    return result['data']


def unpaginated(connection, label):
    if connection['pageInfo']['hasNextPage']:
        raise ValueError(f'{label} exceeds the supported 100 records; verify it directly in GitHub')
    return connection['nodes']


def read_context(repo, project, number, iteration, request):
    owner, name = repo.split('/')
    data = graphql(QUERY, {'owner': owner, 'repo': name, 'project': project,
                           'issue': number, 'iteration': iteration}, request)
    board = (data.get('repositoryOwner') or {}).get('projectV2')
    if not board:
        raise ValueError('The selected GitHub Project is missing or unreadable')
    if board['closed'] or not board['public']:
        raise ValueError('The selected GitHub Project must be open and public')
    linked = unpaginated(board['repositories'], 'Linked repositories')
    if repo.casefold() not in {item['nameWithOwner'].casefold() for item in linked}:
        raise ValueError('GitHub Project is missing the repository link')
    if not board['sprint'] or not board['status']:
        raise ValueError(f'GitHub Project needs a native {iteration} iteration and a Status field')
    repository = data.get('repository') or {}
    if repository.get('visibility') != 'PUBLIC' or repository.get('isArchived'):
        raise ValueError('The repository must be public and active')
    issue = repository.get('issue')
    if not issue:
        raise ValueError('The intake issue is missing or unreadable')
    items = unpaginated(issue['projectItems'], 'Issue Project memberships')
    item = next((entry for entry in items if entry['project']['id'] == board['id']), None)
    if item and item['isArchived']:
        raise ValueError('The intake issue is archived on the selected Project')
    return board, item


def active_iteration(field, today):
    def covers_date(iteration):
        start = date.fromisoformat(iteration['startDate'])
        return start <= today < start + timedelta(days=iteration['duration'])

    active = [iteration for iteration in field['configuration']['iterations'] if covers_date(iteration)]
    if len(active) != 1:
        raise ValueError('GitHub Project needs exactly one active sprint; schedule the iteration first')
    return active[0]


def field_value(item, field, key):
    return ((item or {}).get(field) or {}).get(key)


def assign_intake(repo, project, number, iteration, today, request):
    issue = request(f'repos/{repo}/issues/{number}')
    if 'pull_request' in issue:
        raise ValueError('Sprint intake accepts issues')
    labels = {label['name'].casefold() for label in issue['labels']}
    if issue['state'] != 'open' or labels & DEFERRED_LABELS:
        return {'result': 'preserved', 'detail': 'Closed or deliberately deferred issue'}

    board, item = read_context(repo, project, number, iteration, request)
    status = field_value(item, 'status', 'name')
    if field_value(item, 'sprint', 'iterationId') or status not in (None, 'Backlog', 'Planned'):
        return {'result': 'preserved', 'detail': 'Existing sprint or execution status'}

    active = active_iteration(board['sprint'], today)
    planned = next((option for option in board['status']['options'] if option['name'] == 'Planned'), None)
    if planned is None:
        raise ValueError('GitHub Project is missing the Planned status option')
    if item is None:
        graphql(
            'mutation($board:ID!,$issue:ID!){addProjectV2ItemById(input:{projectId:$board,contentId:$issue}){item{id}}}',
            {'board': board['id'], 'issue': issue['node_id']}, request,
        )
        board, item = read_context(repo, project, number, iteration, request)
        if item is None:
            raise ValueError('GitHub Project item was added but has not appeared in read-back; rerun intake')
        status = field_value(item, 'status', 'name')
        if field_value(item, 'sprint', 'iterationId') or status not in (None, 'Backlog', 'Planned'):
            return {'result': 'preserved', 'detail': 'Existing sprint or execution status'}

    def set_field(field, value):
        graphql(
            'mutation($board:ID!,$item:ID!,$field:ID!,$value:ProjectV2FieldValue!)'
            '{updateProjectV2ItemFieldValue(input:{projectId:$board,itemId:$item,fieldId:$field,value:$value})'
            '{projectV2Item{id}}}',
            {'board': board['id'], 'item': item['id'], 'field': field['id'], 'value': value}, request,
        )

    if status != 'Planned':
        set_field(board['status'], {'singleSelectOptionId': planned['id']})
    set_field(board['sprint'], {'iterationId': active['id']})
    _, verified = read_context(repo, project, number, iteration, request)
    if (field_value(verified, 'status', 'name') != 'Planned'
            or field_value(verified, 'sprint', 'iterationId') != active['id']):
        raise ValueError('Sprint assignment or Planned status differs on GitHub read-back')
    return {'result': 'assigned', 'project': board['url'], 'issue': issue['html_url'],
            'sprint': active['title'], 'status': 'Planned'}


def verify_intake_workflows(repo, project, request):
    endpoint = f'repos/{repo}/actions'
    missing = []
    for workflow in ('project-issue-types.yml', 'project-milestones.yml', 'project-sprint.yml'):
        try:
            if request(f'{endpoint}/workflows/{workflow}').get('state') != 'active':
                missing.append(f'Enable {workflow}')
        except GitHubError:
            missing.append(f'{workflow} is missing or unreadable')
    try:
        settings = request(f'{endpoint}/variables/APP_LAUNCHPAD_PROJECT_NUMBER')
        if settings.get('value') != str(project):
            missing.append('The configured Project number differs from the selected Project')
    except GitHubError:
        missing.append('APP_LAUNCHPAD_PROJECT_NUMBER is missing or unreadable')
    try:
        request(f'{endpoint}/secrets/APP_LAUNCHPAD_PROJECT_TOKEN')
    except GitHubError:
        missing.append('APP_LAUNCHPAD_PROJECT_TOKEN metadata is missing or unreadable')
    return missing


def verify_onboarding(repo, project, number, iteration, request, feed, *, board_settings=False, tag=None):
    repository = request(f'repos/{repo}')
    if repository.get('visibility') != 'public' or repository.get('archived'):
        raise ValueError('GitHub repository must be public and active')
    issue = request(f'repos/{repo}/issues/{number}')
    board, item = read_context(repo, project, number, iteration, request)
    missing = verify_intake_workflows(repo, project, request)
    if not item:
        missing.append('Link the intake issue to the Project')
    if not VIEWS <= {view['name'].casefold() for view in unpaginated(board['views'], 'Project views')}:
        missing.append('Configure Backlog, Sprint planning, Milestones, Roadmap and Kanban views')
    workflows = {workflow['name'].casefold() for workflow in unpaginated(board['workflows'], 'Project workflows')
                 if workflow['enabled']}
    if not WORKFLOWS <= workflows:
        missing.append('Enable Project auto-add, item closed, item reopened and PR merged workflows')
    if 'auto-close issue' in workflows:
        missing.append('Disable automatic issue closure from Project status')
    if not board_settings:
        missing.append('Verify the default intake repository and auto-add filter in Project settings')
    status = field_value(item, 'status', 'name')
    sprint = field_value(item, 'sprint', 'iterationId')
    milestone = (issue.get('milestone') or {}).get('html_url')
    if issue['state'] == 'open' and not (
        {item['name'].casefold() for item in issue['labels']} & DEFERRED_LABELS
    ) and not (status and sprint and milestone):
        missing.append('Verify Status, Sprint and milestone on the active intake issue')

    owners = {owner.casefold() for owner in feed['directoryOwners']}
    if repo.split('/')[0].casefold() not in owners:
        missing.append('Pipeline portfolio does not track the repository owner')
    pipeline_project = next((record for record in feed['projects'] if record['url'] == board['url']), {})
    pipeline_repo = feed['repositories'].get(repo)
    linked = next((record for record in pipeline_project.get('items', [])
                   if record['url'] == issue['html_url'] and record['repo'] == repo), None)
    if repo not in pipeline_project.get('repos', []) or not pipeline_repo or not linked:
        missing.append('Pipeline is missing the Project, repository, or linked intake issue')
    elif (linked['status'], linked['sprint'], linked['milestone']) != (status, sprint, milestone):
        missing.append('Pipeline status, sprint, or milestone differs from GitHub')

    try:
        release = request(f'repos/{repo}/releases/latest')
    except GitHubError as error:
        if error.status != 404:
            raise
        release = None
    published = (pipeline_repo or {}).get('published') or {}
    if tag and (not release or release['tag_name'] != tag):
        missing.append(f'GitHub latest published release is missing the expected {tag}')
    if release and (not release.get('published_at') or published.get('tagName') != release['tag_name']
                    or published.get('url') != release['html_url']):
        missing.append('Pipeline published release differs from GitHub latest')

    return {'ok': not missing, 'missing': missing, 'repo': repository['html_url'],
            'branch': repository['default_branch'], 'project': board['url'], 'issue': issue['html_url'],
            'status': status, 'sprint': field_value(item, 'sprint', 'title'), 'milestone': milestone,
            'release': release['html_url'] if release else None, 'pipeline': PIPELINE}


def portfolio():
    with urlopen(PIPELINE, timeout=20) as response:
        body = response.read(16_000_001)
    if len(body) > 16_000_000:
        raise ValueError('Pipeline portfolio exceeds the supported response size')
    return json.loads(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('verify', 'intake'))
    parser.add_argument('--repo', default=os.environ.get('GITHUB_REPOSITORY'))
    parser.add_argument('--project', required=True, type=int)
    parser.add_argument('--issue', required=True, type=int)
    parser.add_argument('--iteration-field', default='Sprint')
    parser.add_argument('--timezone', default='UTC')
    parser.add_argument('--board-settings-verified', action='store_true')
    parser.add_argument('--tag', help='Expected latest published release')
    args = parser.parse_args()
    if (not args.repo or not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', args.repo)
            or args.project < 1 or args.issue < 1):
        parser.error('Expected an owner/repository and positive Project and issue numbers')
    try:
        if args.mode == 'intake':
            zone = UTC if args.timezone == 'UTC' else ZoneInfo(args.timezone)
            receipt = assign_intake(args.repo, args.project, args.issue, args.iteration_field,
                                    datetime.now(zone).date(), api)
        else:
            receipt = verify_onboarding(args.repo, args.project, args.issue, args.iteration_field,
                                        api, portfolio(), board_settings=args.board_settings_verified, tag=args.tag)
    except (KeyError, OSError, subprocess.SubprocessError, ValueError, ZoneInfoNotFoundError) as error:
        parser.exit(1, f'Project {args.mode} failed: {error}\n')
    print(json.dumps(receipt, indent=2))
    raise SystemExit(not receipt.get('ok', True))


if __name__ == '__main__':
    main()

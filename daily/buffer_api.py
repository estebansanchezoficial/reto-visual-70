"""Buffer API connection checks. No publication mutations in the preflight."""
import json
import os
import urllib.request
import urllib.error

import subprocess
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, date
from zoneinfo import ZoneInfo

DAILY_LIMIT = 10
QUOTA_REF = 'refs/heads/rv70-buffer-quota'


def _git(*args, data=None):
    result = subprocess.run(['git', '-c', 'user.name=RV70 quota',
                             '-c', 'user.email=github-actions[bot]@users.noreply.github.com',
                             *args], input=data, text=True, capture_output=True, timeout=30)
    if result.returncode:
        raise RuntimeError('Cannot confirm Buffer quota reservation; request blocked')
    return result.stdout.strip()


def _today():
    return datetime.now(ZoneInfo('America/Mexico_City')).date()


def reserve_requests(count=1):
    """Commit before sending. A concurrent non-fast-forward push fails closed."""
    if not 1 <= count <= DAILY_LIMIT:
        raise ValueError('Invalid reservation')
    today = _today()
    used = 0
    parents = []
    if _git('ls-remote', '--refs', 'origin', QUOTA_REF):
        _git('fetch', '--no-tags', 'origin', QUOTA_REF)
        parent = _git('rev-parse', 'FETCH_HEAD')
        parents = ['-p', parent]
        state = json.loads(_git('show', parent + ':quota.json'))
        previous = date.fromisoformat(state['day'])
        used = state['used']
        if previous > today or type(used) is not int or not 1 <= used <= DAILY_LIMIT:
            raise RuntimeError('Invalid Buffer quota state')
        if previous < today:
            used = 0
    if used + count > DAILY_LIMIT:
        raise RuntimeError('Buffer daily limit: insufficient requests remaining (10/day CDMX)')
    state = json.dumps(dict(day=today.isoformat(), used=used + count))
    blob = _git('hash-object', '-w', '--stdin', data=state)
    tree = _git('mktree', data=f'100644 blob {blob}\tquota.json\n')
    # Unique commits prevent two clients accepting an identical push as their own.
    commit = _git('commit-tree', tree, *parents, '-m', f'Buffer {today} {uuid.uuid4()}')
    _git('push', 'origin', f'{commit}:{QUOTA_REF}')
    if today != _today():
        raise RuntimeError('Buffer reservation expired at midnight')
    return today


_slots = ContextVar('buffer_slots', default=None)


@contextmanager
def delivery_slots():
    """Reserve creation and readback together before preparing a delivery."""
    token = _slots.set([reserve_requests(2), 2])
    try:
        yield
    finally:
        _slots.reset(token)


def take_slot():
    slots = _slots.get()
    if slots is None:
        reserve_requests()
    elif slots[0] != _today() or slots[1] <= 0:
        raise RuntimeError('Buffer delivery reservation expired or exhausted')
    else:
        slots[1] -= 1


CHANNEL_ID = '6ae78a17e29c69a1712b879a'
USERNAME = 'retovisual70'


def query(document, variables=None):
    token = os.environ.get('BUFFER_API_KEY', '').strip()
    if not token:
        raise RuntimeError('BUFFER_API_KEY is not configured')
    request = urllib.request.Request('https://api.buffer.com',
        data=json.dumps({'query': document, 'variables': variables or {}}).encode(),
        headers={'Authorization': 'Bearer '+token, 'Content-Type': 'application/json'}, method='POST')
    take_slot()
    # No automatic retries: a publication response can be ambiguous.
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        # Expose the HTTP category, never the response body or API key.
        status = exc.code
        retry = str(exc.headers.get('Retry-After', '')).strip() if exc.headers else ''
        # Never print quota policy identifiers, tokens, request or response bodies.
        # RateLimit may list multiple windows, not necessarily the exhausted one.
        # Retry-After is the authoritative reset duration for a HTTP 429.
        window = 'not-confirmed'
        retry_info = f'; retry-after={retry}s' if status == 429 and retry.isdigit() and len(retry) <= 9 else ''
        window_info = f'; window={window}' if status == 429 else ''
        reason = ('API key invalid or expired' if status == 401 else
                  'insufficient API permissions' if status == 403 else
                  'rate limit' if status == 429 else
                  'server error' if 500 <= status <= 599 else
                  'HTTP rejection')
        raise RuntimeError(f'Buffer HTTP {status} ({reason}){window_info}{retry_info}; inspect credential/permissions and reconcile before retrying') from None
    except (TimeoutError, urllib.error.URLError) as exc:
        raise RuntimeError(f'Buffer transport error ({type(exc).__name__}); reconcile before retrying') from None
    except (ValueError, OSError) as exc:
        raise RuntimeError(f'Buffer response/transport error ({type(exc).__name__}); reconcile before retrying') from None
    if result.get('errors'):
        messages = [e.get('message', 'GraphQL error').replace(token, '[redacted]') for e in result['errors']]
        raise RuntimeError('Buffer: '+ '; '.join(messages))
    return result['data']


def preflight(schema=False):
    orgs = query('query { account { organizations { id } } }')['account']['organizations']
    matches = []
    for org in orgs:
        channels = query('query($org: OrganizationId!) { channels(input:{organizationId:$org}) { id name displayName service isQueuePaused } }', {'org': org['id']})['channels']
        for channel in channels:
            if channel['id'] == CHANNEL_ID:
                matches.append((org['id'], channel))
    if len(matches) != 1:
        raise RuntimeError('Expected TikTok channel was not uniquely found')
    org_id, channel = matches[0]
    if channel['service'].lower() != 'tiktok' or channel['name'].lstrip('@').lower() != USERNAME:
        raise RuntimeError('Wrong destination account')
    if channel['isQueuePaused']:
        raise RuntimeError('Buffer queue is paused')
    result = {'status':'CONNECTION_READ_VERIFIED', 'organization_id':org_id, 'channel':channel,
              'published':False, 'scheduled':False, 'mutation_performed':False}
    print(json.dumps(result, ensure_ascii=False))
    if schema:
        for name in ['CreatePostInput','PostInputMetaData','TikTokPostMetadataInput','PostInput','Post','PostStatus']:
            info = query('query($name:String!) { __type(name:$name) { name inputFields { name type { name kind ofType { name kind } } } fields { name type { name kind ofType { name kind } } } enumValues { name } } }', {'name':name})
            print(json.dumps(info))
    return result


POST_FIELDS = 'id channelId dueAt status schedulingType text externalLink assets { source } metadata { ... on TiktokPostMetadata { isAiGenerated } }'


def read_post(post_id):
    return query('query($input:PostInput!) { post(input:$input) { '+POST_FIELDS+' } }', {'input':{'id':post_id}})['post']


def create_post(payload):
    result = query('mutation($input:CreatePostInput!) { createPost(input:$input) { ... on PostActionSuccess { post { '+POST_FIELDS+' } } ... on MutationError { message } } }', {'input':payload})['createPost']
    if not result.get('post'):
        raise RuntimeError('Buffer rejected the post; reconcile before retrying: '+result.get('message','Unknown result'))
    return result['post']


if __name__ == '__main__':
    preflight()

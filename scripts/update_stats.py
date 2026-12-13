"""Generate profile artwork from public GitHub data using the standard library."""
import collections
import datetime
import html
import json
import os
import pathlib
import urllib.request

USER = 'selfcry'
ROOT = pathlib.Path(__file__).resolve().parents[1]
TOKEN = os.environ['GH_TOKEN']

def api(path, body=None):
    request = urllib.request.Request('https://api.github.com/' + path,
        data=json.dumps(body).encode() if body else None,
        headers={'Authorization': 'Bearer ' + TOKEN, 'Accept': 'application/vnd.github+json', 'User-Agent': 'selfcry-profile'})
    with urllib.request.urlopen(request, timeout=40) as response:
        return json.load(response)

def text(x, y, value, size=16, fill='#a6adc8', extra=''):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{html.escape(str(value))}</text>'

def svg(name, height, elements):
    content = f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}" role="img"><title>{name}</title><defs><linearGradient id="g"><stop stop-color="#c4b5fd"/><stop offset="1" stop-color="#7dd3fc"/></linearGradient></defs><rect width="960" height="{height}" rx="24" fill="#131522"/><g font-family="Arial, Helvetica, sans-serif">' + ''.join(elements) + '</g></svg>\n'
    (ROOT / 'assets' / (name + '.svg')).write_text(content)

profile = api('users/' + USER)
repos = []
page = 1
while True:
    batch = api(f'users/{USER}/repos?per_page=100&page={page}')
    repos.extend(r for r in batch if not r['private'])
    if len(batch) < 100:
        break
    page += 1
query = '{ user(login: "selfcry") { contributionsCollection { totalCommitContributions totalIssueContributions totalPullRequestContributions totalPullRequestReviewContributions contributionCalendar { totalContributions weeks { contributionDays { date contributionCount weekday } } } } } }'
result = api('graphql', {'query': query})
if result.get('errors'):
    raise RuntimeError(result['errors'])
c = result['data']['user']['contributionsCollection']
calendar = c['contributionCalendar']
languages = collections.Counter()
for repo in repos:
    if not repo['fork'] and repo['name'] != USER:
        languages.update(api(f"repos/{USER}/{repo['name']}/languages"))

svg('header', 300, [
    '<path d="M620 0L850 300M700 0L930 300M780 0L1010 300" stroke="#24283e" stroke-width="50"/>',
    '<circle cx="817" cy="92" r="44" fill="none" stroke="url(#g)" stroke-width="2"/>',
    '<circle cx="817" cy="92" r="66" fill="none" stroke="#363650"/>',
    text(48, 62, 'software / interfaces / infrastructure', 17, '#c4b5fd'),
    text(43, 163, 'selfcry', 100, '#f3f0ff', 'font-weight="700" letter-spacing="-6"'),
    text(48, 217, 'From an idea to something you can actually use.', 23, '#d0d5eb'),
    text(48, 266, 'Web apps. Native experiences. Developer tooling.', 16),
])

items = [('Contributions', calendar['totalContributions']), ('Commits', c['totalCommitContributions']), ('Pull requests', c['totalPullRequestContributions']), ('Reviews', c['totalPullRequestReviewContributions']), ('Issues opened', c['totalIssueContributions']), ('Public repos', len(repos)), ('Stars received', sum(r['stargazers_count'] for r in repos)), ('Followers', profile['followers'])]
e = [text(36, 44, 'The numbers behind the work', 24, '#f3f0ff', 'font-weight="700"'), text(36, 70, 'Contributions: rolling year · Repository metrics: public GitHub data', 14)]
for i, (label, value) in enumerate(items):
    x, y = 36 + i % 4 * 232, 123 + i // 4 * 104
    e.extend([text(x, y, f'{value:,}', 36, '#c4b5fd', 'font-weight="700"'), text(x, y + 28, label, 15)])
e.append(text(36, 303, 'Updated ' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), 12))
svg('stats', 325, e)

e = [text(36, 44, 'A year of building', 24, '#f3f0ff', 'font-weight="700"'), text(36, 72, f"{calendar['totalContributions']:,} contributions across the last 12 months", 15)]
colors = ['#242839', '#45436b', '#71629c', '#a28bd2', '#d2baff']
maximum = max(d['contributionCount'] for w in calendar['weeks'] for d in w['contributionDays']) or 1
for wi, week in enumerate(calendar['weeks']):
    for day in week['contributionDays']:
        count = day['contributionCount']
        level = 0 if not count else min(4, 1 + int(count / maximum * 3))
        e.append(f'<rect x="{36 + wi * 16.6:.1f}" y="{100 + day["weekday"] * 19}" width="13" height="15" rx="3" fill="{colors[level]}"><title>{day["date"]}: {count} contributions</title></rect>')
e.append(text(36, 265, 'Every square is a day. Every day adds up.', 13))
svg('activity', 290, e)

e = [text(36, 44, 'Languages in public source', 24, '#f3f0ff', 'font-weight="700"'), text(36, 71, 'GitHub Linguist · source bytes · forks excluded', 14)]
top = languages.most_common(7)
total = sum(languages.values()) or 1
palette = ['#c4b5fd', '#7dd3fc', '#f9a8d4', '#a7f3d0', '#fcd34d', '#fb923c', '#94a3b8']
for i, (language, count) in enumerate(top):
    y = 105 + i * 36
    e.extend([text(36, y + 7, language, 15, '#e8e7f2'), f'<rect x="185" y="{y-6}" width="620" height="10" rx="5" fill="#242839"/>', f'<rect x="185" y="{y-6}" width="{max(2,620*count/total):.2f}" height="10" rx="5" fill="{palette[i]}"/>', text(834, y + 5, f'{count/total:.1%}', 14)])
svg('languages', 120 + 36 * len(top), e)
print('Generated header, statistics, contribution calendar and language chart.')

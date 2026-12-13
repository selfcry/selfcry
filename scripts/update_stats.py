"""Generate profile artwork from public GitHub data using the standard library."""
import collections
import concurrent.futures
import datetime
import html
import json
import os
import pathlib
import urllib.request
import urllib.error
import urllib.parse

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
    batch = api(f'user/repos?affiliation=owner&per_page=100&page={page}')
    repos.extend(batch)
    if len(batch) < 100:
        break
    page += 1
query = '{ user(login: "selfcry") { contributionsCollection { restrictedContributionsCount totalCommitContributions totalIssueContributions totalPullRequestContributions totalPullRequestReviewContributions contributionCalendar { totalContributions weeks { contributionDays { date contributionCount weekday } } } } } }'
result = api('graphql', {'query': query})
if result.get('errors'):
    raise RuntimeError(result['errors'])
c = result['data']['user']['contributionsCollection']
calendar = c['contributionCalendar']
languages = collections.Counter()
sources = [r for r in repos if not r['fork'] and r['name'] != USER]
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    for result in pool.map(lambda r: api(f"repos/{USER}/{r['name']}/languages"), sources):
        languages.update(result)

svg('header', 300, [
    '<path d="M620 0L850 300M700 0L930 300M780 0L1010 300" stroke="#24283e" stroke-width="50"/>',
    '<circle cx="817" cy="92" r="44" fill="none" stroke="url(#g)" stroke-width="2"/>',
    '<circle cx="817" cy="92" r="66" fill="none" stroke="#363650"/>',
    '<style>@keyframes orbit{to{transform:rotate(360deg)}}@keyframes breathe{50%{opacity:.35}}.orbit{transform-origin:817px 92px;animation:orbit 24s linear infinite}.pulse{animation:breathe 5s ease-in-out infinite}@media(prefers-reduced-motion:reduce){.orbit,.pulse{animation:none}}</style><g class="orbit"><ellipse cx="817" cy="92" rx="92" ry="45" fill="none" stroke="#7dd3fc" stroke-width="2"/><circle cx="909" cy="92" r="5" fill="#c4b5fd"/></g><circle class="pulse" cx="817" cy="92" r="21" fill="#c4b5fd" opacity=".7"/>',
    text(48, 62, 'software / interfaces / infrastructure', 17, '#c4b5fd'),
    text(43, 163, 'selfcry', 100, '#f3f0ff', 'font-weight="700" letter-spacing="-6"'),
    text(48, 217, 'From an idea to something you can actually use.', 23, '#d0d5eb'),
    text(48, 266, 'Web apps. Native experiences. Developer tooling.', 16),
])

items = [('Contributions', calendar['totalContributions']), ('Visible commits', c['totalCommitContributions']), ('Pull requests', c['totalPullRequestContributions']), ('Reviews', c['totalPullRequestReviewContributions']), ('Issues opened', c['totalIssueContributions']), ('Repositories', len(repos)), ('Stars received', sum(r['stargazers_count'] for r in repos)), ('Followers', profile['followers']), ('Private repos', sum(r['private'] for r in repos)), ('Private contributions', c['restrictedContributionsCount']), ('Active days', sum(d['contributionCount'] > 0 for w in calendar['weeks'] for d in w['contributionDays'])), ('Public originals', sum(1 for r in repos if not r['private'] and not r['fork']))]
e = [text(36, 44, 'The numbers behind the work', 24, '#f3f0ff', 'font-weight="700"'), text(36, 70, 'Contributions: rolling year · Repository metrics: public + private, aggregated', 14)]
for i, (label, value) in enumerate(items):
    x, y = 36 + i % 4 * 232, 123 + i // 4 * 104
    e.extend([text(x, y, f'{value:,}', 36, '#c4b5fd', 'font-weight="700"'), text(x, y + 28, label, 15)])
e.append(text(36, 407, 'Updated ' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), 12))
svg('stats', 430, e)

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

e = [text(36, 44, 'Languages across my repositories', 24, '#f3f0ff', 'font-weight="700"'), text(36, 71, 'Public + private source bytes · forks excluded', 14)]
top = languages.most_common(7)
total = sum(languages.values()) or 1
palette = ['#c4b5fd', '#7dd3fc', '#f9a8d4', '#a7f3d0', '#fcd34d', '#fb923c', '#94a3b8']
for i, (language, count) in enumerate(top):
    y = 105 + i * 36
    e.extend([text(36, y + 7, language, 15, '#e8e7f2'), f'<rect x="185" y="{y-6}" width="620" height="10" rx="5" fill="#242839"/>', f'<rect x="185" y="{y-6}" width="{max(2,620*count/total):.2f}" height="10" rx="5" fill="{palette[i]}"/>', text(834, y + 5, f'{count/total:.1%}', 14)])
svg('languages', 120 + 36 * len(top), e)
print('Generated header, statistics, contribution calendar and language chart.')

# Keep private metadata in memory only. Only aggregates enter generated assets.
public_repos = [r for r in repos if not r['private']]
days = sorted((d for w in calendar['weeks'] for d in w['contributionDays']), key=lambda d: d['date'])
today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
days = [d for d in days if d['date'] <= today]
longest = run = 0
for day in days:
    run = run + 1 if day['contributionCount'] else 0
    longest = max(longest, run)
current = 0
eligible = days[:-1] if days and days[-1]['date'] == today and not days[-1]['contributionCount'] else days
for day in reversed(eligible):
    if not day['contributionCount']:
        break
    current += 1
svg('streaks', 200, [text(36, 44, 'Consistency over time', 24, '#f3f0ff'), text(36, 100, current, 42, '#c4b5fd'), text(36, 132, 'Current streak · days', 16), text(366, 100, longest, 42, '#7dd3fc'), text(366, 132, 'Longest streak · days', 16), text(36, 174, 'Rolling year · UTC days · today may still be in progress', 13)])

# Traverse every calendar cell in adjacent serpentine order, consuming active cells.
e = [text(36, 40, 'One contribution at a time', 24, '#f3f0ff')]
route = []
for wi, week in enumerate(calendar['weeks']):
    by_day = {d['weekday']: d for d in week['contributionDays']}
    for weekday in (range(7) if wi % 2 == 0 else range(6, -1, -1)):
        if weekday in by_day:
            route.append((wi, weekday, by_day[weekday]))
duration = 26
for i, (wi, weekday, day) in enumerate(route):
    x, y = 36 + wi * 16.6, 70 + weekday * 19
    fill = '#71629c' if day['contributionCount'] else '#242839'
    t = min(.999999, (i + 1) / len(route))
    animation = f'<animate attributeName="fill" values="{fill};#242839;#242839" keyTimes="0;{t:.6f};1" calcMode="discrete" dur="{duration}s" repeatCount="indefinite"/>' if day['contributionCount'] else ''
    e.append(f'<rect x="{x:.1f}" y="{y}" width="13" height="15" rx="3" fill="{fill}">{animation}</rect>')
points = ';'.join(f'{36+wi*16.6:.1f},{70+weekday*19}' for wi, weekday, _ in route)
for offset, color in [(3, '#71629c'), (2, '#a28bd2'), (1, '#c4b5fd'), (0, '#7dd3fc')]:
    shifted = route[:1] * offset + route[:len(route)-offset] if offset else route
    values = ';'.join(f'{36+wi*16.6:.1f},{70+weekday*19}' for wi, weekday, _ in shifted)
    e.append(f'<rect width="13" height="15" rx="4" fill="{color}"><animateTransform attributeName="transform" type="translate" values="{values}" calcMode="discrete" dur="{duration}s" repeatCount="indefinite"/></rect>')
e.append(text(36, 236, 'A playful lap through the contribution calendar', 13))
svg('snake', 260, e)

releases = []
commits = []
for repo in public_repos:
    name = repo['full_name']
    try:
        releases.extend((repo['name'], r) for r in api(f'repos/{name}/releases?per_page=5') if not r['draft'])
        if repo['name'] != USER:
            commits.extend((repo['name'], item) for item in api(f'repos/{name}/commits?per_page=2'))
    except urllib.error.HTTPError as error:
        if error.code not in (404, 409):
            raise
releases.sort(key=lambda pair: pair[1]['published_at'] or '', reverse=True)
commits.sort(key=lambda pair: pair[1]['commit']['committer']['date'], reverse=True)
def safe(value):
    return html.escape(str(value)).replace('|', '&#124;').replace('\n', ' ')
for lang in ('en', 'ru'):
    ru = lang == 'ru'
    release_rows = []
    for name, release in releases[:5]:
        assets = sorted(release['assets'], key=lambda a: (a['name'].endswith(('.json', '.yml', '.yaml', '.txt', '.sha256')), a['name']))
        downloads = ' '.join(f'<a href="{html.escape(a["browser_download_url"], quote=True)}" title="{html.escape(a["name"], quote=True)}"><img src="https://img.shields.io/badge/{urllib.parse.quote(a["name"].replace("-", "--").replace("_", "__"), safe="")}-131522?style=flat-square&amp;logo=github&amp;logoColor=c4b5fd" alt="{safe(a["name"])}" /></a>' for a in assets[:2])
        if not downloads:
            downloads = f'<a href="{release["zipball_url"]}">{"Исходники ZIP" if ru else "Source ZIP"}</a>'
        release_rows.append(f'| [{safe(name)}]({release["html_url"]}) | {safe(release["tag_name"])} | {release["published_at"][:10]} | {downloads} |')
    rel = ('| Проект | Версия | Дата | Скачать |' if ru else '| Project | Version | Date | Download |') + '\n| :--- | :--- | :--- | :--- |\n' + '\n'.join(release_rows) if release_rows else ('Публичных релизов пока нет. Новые появятся здесь автоматически.' if ru else 'No public releases yet. New releases will appear here automatically.')
    activity = []
    for name, commit in commits[:6]:
        message = safe(commit['commit']['message'].splitlines()[0][:105]).replace('[', '&#91;').replace(']', '&#93;')
        activity.append(f'| {commit["commit"]["committer"]["date"][:10]} | [{safe(name)}](https://github.com/{USER}/{name}) | [{message}]({commit["html_url"]}) |')
    act = ('| Дата | Проект | Последний коммит |' if ru else '| Date | Project | Recent commit |') + '\n| :--- | :--- | :--- |\n' + '\n'.join(activity)
    path = ROOT / ('README.ru.md' if ru else 'README.md')
    content = path.read_text()
    for marker, body in [('RELEASES', rel), ('ACTIVITY', act)]:
        start, end = f'<!-- {marker}:START -->', f'<!-- {marker}:END -->'
        before, remainder = content.split(start, 1)
        _, after = remainder.split(end, 1)
        content = before + start + '\n' + body + '\n' + end + after
    path.write_text(content)

translations = {
    'The numbers behind the work': 'Статистика разработки',
    'Contributions: rolling year · Repository metrics: public + private, aggregated': 'Вклад за год · Публичные и приватные репозитории вместе',
    'Private contributions': 'Скрытый вклад', 'Private repos': 'Приватные проекты', 'Active days': 'Активных дней', 'Public originals': 'Публичные без форков', 'Visible commits': 'Открытые коммиты', 'Contributions': 'Вклад', 'Commits': 'Коммиты', 'Pull requests': 'Пул-реквесты', 'Reviews': 'Ревью',
    'Issues opened': 'Задачи', 'Repositories': 'Репозитории', 'Stars received': 'Звёзды', 'Followers': 'Подписчики',
    'A year of building': 'Год разработки', 'contributions across the last 12 months': 'изменений за последние 12 месяцев',
    'Every square is a day. Every day adds up.': 'Каждый квадрат — день. Каждый день имеет значение.',
    'Languages across my repositories': 'Языки моих проектов',
    'Public + private source bytes · forks excluded': 'Публичный и приватный код · без форков',
    'Consistency over time': 'Серии активности', 'Current streak · days': 'Текущая серия · дней',
    'Longest streak · days': 'Самая длинная серия · дней',
    'Rolling year · UTC days · today may still be in progress': 'За последний год · Дни по UTC · Сегодняшний день ещё идёт',
    'One contribution at a time': 'По одному изменению',
    'A playful lap through the contribution calendar': 'Небольшое путешествие по календарю активности',
    'Updated ': 'Обновлено ',
    'software / interfaces / infrastructure': 'разработка / интерфейсы / инфраструктура',
    'From an idea to something you can actually use.': 'От идеи до работающего продукта.',
    'Web apps. Native experiences. Developer tooling.': 'Веб-приложения. Нативные клиенты. Инструменты.'
}
for name in ('header', 'stats', 'activity', 'languages', 'streaks', 'snake'):
    content = (ROOT / 'assets' / f'{name}.svg').read_text()
    for source, target in translations.items():
        content = content.replace(source, target)
    (ROOT / 'assets' / f'{name}-ru.svg').write_text(content)
print('Updated bilingual releases, public activity, private aggregates, streaks and animated assets.')

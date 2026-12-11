import html
import json
import math
import os
import urllib.request

USERNAME = "harigot"
REPOS_TO_PIN = ["welcome-to-the-django", "react-movie-app-project"]
TOKEN = os.environ["GITHUB_TOKEN"]

# Paleta Monokai
BG = "#262922"
BORDER = "#49483e"
TRACK = "#3e3d32"
TITLE = "#f40060"
TEXT = "#edf0e8"
MUTED = "#a6a69c"
ACCENT = "#de8f01"


def graphql_query(query):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "github-readme-cards",
        },
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))["data"]


def fetch_github_data():
    years_data = graphql_query(
        f"""
        {{
          user(login: "{USERNAME}") {{
            contributionsCollection {{
              contributionYears
            }}
          }}
        }}
        """
    )
    years = years_data["user"]["contributionsCollection"]["contributionYears"]

    yearly_queries = "\n".join(
        f"""
        y{year}: contributionsCollection(
          from: "{year}-01-01T00:00:00Z",
          to: "{year}-12-31T23:59:59Z"
        ) {{
          totalCommitContributions
          restrictedContributionsCount
        }}
        """
        for year in years
    )

    repos_query = "\n".join(
        f"""
        repo{i}: repository(owner: "{USERNAME}", name: "{name}") {{
          name
          description
          stargazerCount
          forkCount
          primaryLanguage {{ name color }}
        }}
        """
        for i, name in enumerate(REPOS_TO_PIN)
    )

    query = f"""
    {{
      user(login: "{USERNAME}") {{
        followers {{ totalCount }}
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {{
          nodes {{
            stargazerCount
            languages(first: 10, orderBy: {{field: SIZE, direction: DESC}}) {{
              edges {{
                size
                node {{ name color }}
              }}
            }}
          }}
        }}
        contributionsCollection {{
          totalPullRequestReviewContributions
        }}
        repositoriesContributedTo(
          first: 1,
          contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]
        ) {{
          totalCount
        }}
        pullRequests(first: 1) {{ totalCount }}
        issues(first: 1) {{ totalCount }}
        {yearly_queries}
      }}
      {repos_query}
    }}
    """
    return graphql_query(query), years


def calculate_rank(commits, prs, issues, reviews, stars, followers):
    def exp_cdf(x):
        return 1.0 - (2.0 ** (-x))

    def log_cdf(x):
        return x / (1.0 + x)

    score = (
        2.0 * exp_cdf(commits / 250.0)
        + 3.0 * exp_cdf(prs / 50.0)
        + 1.0 * exp_cdf(issues / 25.0)
        + 1.0 * exp_cdf(reviews / 2.0)
        + 4.0 * log_cdf(stars / 50.0)
        + 1.0 * log_cdf(followers / 10.0)
    )
    percentile = (1.0 - (score / 12.0)) * 100.0

    thresholds = [1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100]
    levels = ["S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"]
    level = "C"
    for t, lv in zip(thresholds, levels):
        if percentile <= t:
            level = lv
            break

    progress = max(0.08, min(1.0, 1.0 - (percentile / 100.0)))
    return level, progress


def wrap_text(text, max_chars=54, max_lines=2):
    words = (text or "No description provided.").split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars:
            current = candidate
        else:
            lines.append(current)
            current = word
            if len(lines) == max_lines:
                break
    if len(lines) < max_lines and current:
        lines.append(current)
    elif len(lines) == max_lines and current and lines[-1] != current:
        lines[-1] = lines[-1][: max_chars - 3].rstrip() + "..."
    return lines


def build_stats_svg(user, years):
    repos = user["repositories"]["nodes"]
    total_stars = sum(r["stargazerCount"] for r in repos)
    total_commits = sum(
        user[f"y{y}"]["totalCommitContributions"]
        + user[f"y{y}"]["restrictedContributionsCount"]
        for y in years
    )
    total_prs = user["pullRequests"]["totalCount"]
    total_issues = user["issues"]["totalCount"]
    contributed_to = user["repositoriesContributedTo"]["totalCount"]
    reviews = user["contributionsCollection"]["totalPullRequestReviewContributions"]
    followers = user["followers"]["totalCount"]

    level, progress = calculate_rank(
        total_commits, total_prs, total_issues, reviews, total_stars, followers
    )

    metrics = [
        ("Total Stars", str(total_stars)),
        ("Total Commits", str(total_commits)),
        ("Total PRs", str(total_prs)),
        ("Total Issues", str(total_issues)),
        ("Contributed To", str(contributed_to)),
    ]

    cols_svg = []
    col_width = 136
    for idx, (label, value) in enumerate(metrics):
        x = 20 + idx * col_width
        cols_svg.append(
            f"""
            <g transform="translate({x}, 64)">
              <text x="0" y="22" fill="{TEXT}" font-size="22" font-weight="700">{html.escape(value)}</text>
              <text x="0" y="42" fill="{ACCENT}" font-size="12" font-weight="600">{html.escape(label)}</text>
            </g>
            """
        )

    radius = 34
    circumference = 2.0 * math.pi * radius
    dash = circumference * progress

    return f"""<svg width="840" height="128" viewBox="0 0 840 128" fill="none" xmlns="http://www.w3.org/2000/svg">
  <style>
    text {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; }}
  </style>
  <rect x="0.5" y="0.5" width="839" height="127" rx="6" fill="{BG}" stroke="{BORDER}"/>
  <text x="20" y="32" fill="{TITLE}" font-size="16" font-weight="700">Bruno B. Mello — GitHub Stats</text>
  <line x1="20" y1="46" x2="695" y2="46" stroke="{BORDER}" stroke-width="1"/>
  {''.join(cols_svg)}
  <g>
    <circle cx="768" cy="66" r="{radius}" stroke="{TRACK}" stroke-width="6" fill="none"/>
    <circle cx="768" cy="66" r="{radius}" stroke="{TITLE}" stroke-width="6" stroke-linecap="round"
            stroke-dasharray="{dash:.2f} {circumference:.2f}" fill="none" transform="rotate(-90 768 66)"/>
    <text x="768" y="72" text-anchor="middle" fill="{TEXT}" font-size="18" font-weight="700">{level}</text>
  </g>
</svg>"""


def build_languages_svg(user):
    lang_totals = {}
    lang_colors = {}

    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#858585"
            lang_totals[name] = lang_totals.get(name, 0) + edge["size"]
            lang_colors[name] = color

    sorted_langs = sorted(lang_totals.items(), key=lambda item: item[1], reverse=True)[:6]
    total_bytes = sum(size for _, size in sorted_langs) or 1

    bar_segments = []
    cursor_x = 20.0
    bar_width = 800.0
    for name, size in sorted_langs:
        w = (size / total_bytes) * bar_width
        bar_segments.append(
            f'<rect x="{cursor_x:.2f}" y="48" width="{w:.2f}" height="10" fill="{lang_colors[name]}"/>'
        )
        cursor_x += w

    legend_items = []
    for idx, (name, size) in enumerate(sorted_langs):
        col = idx % 3
        row = idx // 3
        x = 20 + col * 275
        y = 84 + row * 24
        pct = (size / total_bytes) * 100
        legend_items.append(
            f"""
            <g transform="translate({x}, {y})">
              <circle cx="5" cy="-4" r="5" fill="{lang_colors[name]}"/>
              <text x="16" y="0" fill="{TEXT}" font-size="13" font-weight="600">{html.escape(name)}<tspan fill="{MUTED}" font-weight="400">  {pct:.2f}%</tspan></text>
            </g>
            """
        )

    return f"""<svg width="840" height="128" viewBox="0 0 840 128" fill="none" xmlns="http://www.w3.org/2000/svg">
  <style>
    text {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; }}
  </style>
  <defs>
    <clipPath id="lang-bar">
      <rect x="20" y="48" width="800" height="10" rx="5"/>
    </clipPath>
  </defs>
  <rect x="0.5" y="0.5" width="839" height="127" rx="6" fill="{BG}" stroke="{BORDER}"/>
  <text x="20" y="32" fill="{TITLE}" font-size="16" font-weight="700">Most Used Languages</text>
  <g clip-path="url(#lang-bar)">
    {''.join(bar_segments)}
  </g>
  {''.join(legend_items)}
</svg>"""


def build_repo_svg(repo):
    name = html.escape(repo["name"])
    desc_lines = wrap_text(repo.get("description"))
    lang = repo.get("primaryLanguage") or {"name": "Code", "color": "#858585"}
    lang_name = html.escape(lang["name"])
    lang_color = lang["color"] or "#858585"
    stars = repo["stargazerCount"]
    forks = repo["forkCount"]

    desc_svg = "".join(
        f'<text x="20" y="{54 + i * 18}" fill="{TEXT}" font-size="12.5">{html.escape(line)}</text>'
        for i, line in enumerate(desc_lines)
    )

    return f"""<svg width="414" height="120" viewBox="0 0 414 120" fill="none" xmlns="http://www.w3.org/2000/svg">
  <style>
    text {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; }}
  </style>
  <rect x="0.5" y="0.5" width="413" height="119" rx="6" fill="{BG}" stroke="{BORDER}"/>
  <text x="20" y="30" fill="{TITLE}" font-size="15" font-weight="700">{name}</text>
  {desc_svg}
  <g transform="translate(20, 100)">
    <circle cx="5" cy="-4" r="5" fill="{lang_color}"/>
    <text x="15" y="0" fill="{MUTED}" font-size="12">{lang_name}</text>
    <text x="125" y="0" fill="{ACCENT}" font-size="12" font-weight="600">★ {stars}</text>
    <text x="175" y="0" fill="{MUTED}" font-size="12">⑂ {forks}</text>
  </g>
</svg>"""


def main():
    os.makedirs("assets", exist_ok=True)
    data, years = fetch_github_data()
    user = data["user"]

    with open("assets/stats.svg", "w", encoding="utf-8") as f:
        f.write(build_stats_svg(user, years))

    with open("assets/languages.svg", "w", encoding="utf-8") as f:
        f.write(build_languages_svg(user))

    for idx in range(len(REPOS_TO_PIN)):
        with open(f"assets/repo-{idx + 1}.svg", "w", encoding="utf-8") as f:
            f.write(build_repo_svg(data[f"repo{idx}"]))


if __name__ == "__main__":
    main()

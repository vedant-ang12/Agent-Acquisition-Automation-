"""Finds candidate agency websites with free web search (DuckDuckGo, through the ddgs package)."""
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

from app import config


_region = "in-en"  # set by query_plan for the run in progress


def _country_plan(country):
    """Country first, then every state, then every district city; after that, the other wordings."""
    states = config.COUNTRIES[country]
    districts = [c for cities in states.values() for c in cities]
    first = config.COUNTRY_TEMPLATES
    plan = [t.format(area=country) for t in first + config.QUERY_TEMPLATES]
    plan += [q.format(city=country) for q in config.STUDENT_QUERIES]
    for places, templates in ((states, first), (districts, first),
                              (list(states) + districts, config.QUERY_TEMPLATES)):
        plan += [t.format(area=p) for p in places for t in templates]
    return list(dict.fromkeys(plan))[: config.MAX_COUNTRY_QUERIES]


def _modifiers(cycle):
    """Cycle 0 uses the normal words. Each later cycle uses one new word, so its searches are new."""
    if cycle == 0:
        return config.MODIFIERS
    return [config.EXTRA_MODIFIERS[(cycle - 1) % len(config.EXTRA_MODIFIERS)]]


def _extra_plan(areas, cycle):
    """Searches for a country after its first pass: new words in front of each template."""
    plan = []
    for modifier in _modifiers(cycle):
        for area in areas:
            for template in config.QUERY_TEMPLATES:
                plan.append(f"{modifier} {template.format(area=area)}".strip())
    return list(dict.fromkeys(plan))[: config.MAX_COUNTRY_QUERIES]


def _search(query):
    """Try each search service in turn, twice each, before giving up on this query."""
    from ddgs import DDGS  # imported here so the app still starts if the package is missing
    last = None
    for backend in config.SEARCH_BACKENDS:
        for _ in range(2):
            try:
                results = DDGS().text(query, region=_region, max_results=config.MAX_RESULTS_PER_SEARCH,
                                      backend=backend)
                return [r["href"] for r in results]
            except Exception as exc:
                if "no results" in str(exc).lower():  # an empty search is not a failure
                    return []
                last = exc
                time.sleep(1)
    raise last


def _host(url):
    host = urlparse(url).netloc.lower().removeprefix("www.")
    if not host or "." not in host:
        return None
    if any(s in host for s in config.SKIP_HOSTS) or host.endswith((".edu", ".gov.in", ".ac.in")):
        return None
    return host


def query_plan(city, cycle=0):
    """Every search to try, in order. Cycle 0 is the full first pass; later cycles use new wordings."""
    areas = [city] + config.NEARBY_AREAS.get(city, [])
    global _region
    _region = config.CITY_REGION.get(city, "in-en")
    if city in config.COUNTRIES:
        return _country_plan(city) if cycle == 0 else _extra_plan(areas, cycle)
    plan = list(config.CITY_EXTRA_QUERIES.get(city, [])) if cycle == 0 else []
    plan += [q.format(city=city) for q in config.STUDENT_QUERIES] if cycle == 0 else []
    seen_queries = set(plan)
    for modifier in _modifiers(cycle):
        for area in areas:
            for template in config.QUERY_TEMPLATES:
                q = " ".join(part for part in (modifier, template.format(area=area)) if part)
                if q not in seen_queries:
                    seen_queries.add(q)
                    plan.append(q)
    return plan[: config.MAX_QUERIES]


def run_queries(queries, tried, log, search=_search):
    """Run one round of searches. Returns the websites not seen before, most often found first."""
    def run(q):
        try:
            return q, search(q), None
        except Exception as exc:  # one failed search must not stop the others
            return q, [], exc

    hits, points, failed = {}, {}, 0
    with ThreadPoolExecutor(max_workers=config.SEARCH_WORKERS) as pool:
        for q, urls, exc in pool.map(run, queries):
            if exc:
                failed += 1
                log(f"Search problem: {str(exc)[:100]}")
                continue
            seen_here = set()
            for pos, url in enumerate(urls):
                host = _host(url)
                if not host or host in seen_here or host in tried:
                    continue
                seen_here.add(host)
                hits[host] = hits.get(host, 0) + 1
                points[host] = points.get(host, 0) + 1 / (pos + 1)

    if failed == len(queries):
        raise RuntimeError("Web search did not respond. Check the internet connection and try again.")
    return sorted(hits, key=lambda h: (-hits[h], -points[h]))
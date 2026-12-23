# /// script
# requires-python = ">=3.10"
# dependencies = ["pytest", "playwright"]
# ///
"""Browser tests for docs/index.html. Run: uv run test/test_polliword.py

First time only: uvx playwright install chromium
"""
import re
import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

GAME = Path(__file__).resolve().parent.parent / "docs" / "index.html"


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page(browser):
    ctx = browser.new_context(viewport={"width": 1100, "height": 760})
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(GAME.as_uri() + "#2026-12-23")
    yield pg
    ctx.close()
    assert errors == []


def test_generator(page):
    """60 seeds: word count in range, every letter in 2+ words, no unused stems."""
    puzzles = page.evaluate("""() => [...Array(60)].map((_, d) => {
        const g = generate('t' + d), use = Array(16).fill(0), stems = new Set();
        for (const ps of g.sol.values()) {
            for (const i of new Set(ps.flat())) use[i]++;
            for (const p of ps) p.slice(1).forEach((x, k) => stems.add(ek(p[k], x)));
        }
        return {words: g.sol.size, minUse: Math.min(...use), unused: g.E.size - stems.size};
    })""")
    for seed, p in enumerate(puzzles):
        assert 14 <= p["words"] <= 30, (seed, p)
        assert p["minUse"] >= 2, (seed, p)
        assert p["unused"] == 0, (seed, p)


def test_generator_is_deterministic(page):
    assert page.evaluate("""() => {
        const s = () => { const g = generate('q'); return JSON.stringify([g.L, [...g.E], [...g.sol]]) };
        return s() === s();
    }""")


def test_solver_only_follows_stems(page):
    """P-O-N-D runs along the top row; without the last stem there is no word."""
    solve = """stems => [...solve([...'pondzzzzzzzzzzzz'],
        new Set(stems.map(e => ek(...e)))).keys()]"""
    assert page.evaluate(solve, [[0, 1], [1, 2], [2, 3]]) == ["pond"]
    assert page.evaluate(solve, [[0, 1], [1, 2]]) == []


def test_full_playthrough(page):
    """Clear a puzzle by dragging, tapping and typing in turn, on a rotated board, then reload."""

    def pos(i):
        box = page.locator("#pond").bounding_box()
        x, y = page.evaluate("i => xy(i)", i)
        return box["x"] + x * box["width"] / 400, box["y"] + y * box["height"] / 400

    words = page.evaluate("[...G.sol.keys()]")
    for n, w in enumerate(words):
        if n == 1:
            page.click("#rot")
            page.wait_for_function("!document.getElementById('pond').getAnimations().length")
        path = page.evaluate("w => pathFor(w)", w)
        if n % 3 == 0:
            page.mouse.move(*pos(path[0]))
            page.mouse.down()
            for i in path[1:]:
                page.mouse.move(*pos(i), steps=6)
            page.mouse.up()
        elif n % 3 == 1:
            for i in [*path, path[-1]]:
                page.mouse.click(*pos(i))
        else:
            page.keyboard.type(w)
            page.keyboard.press("Enter")
        assert page.evaluate("S.found.length") == n + 1, w
    assert "Pond cleared" in page.inner_text("#end")
    page.reload()
    assert page.inner_text("#n") == f"{len(words)} of {len(words)} words"


def test_play_on_after_reveal(page):
    """Revealed words turn from red to the normal text colour as they are found, without earning anything."""

    def enter(w):
        page.keyboard.type(w)
        page.keyboard.press("Enter")

    def colour(w):
        return page.locator("#list span", has_text=re.compile(f"^{w}$")).evaluate("e => getComputedStyle(e).color")

    words = page.evaluate("[...G.sol.keys()].sort((a, b) => a.length - b.length)")
    enter(words[0])
    page.click("#give")
    page.click("#give")
    ink = page.evaluate("getComputedStyle(document.body).color")
    assert page.locator("#list .miss").count() == len(words) - 1
    assert colour(words[0]) == ink
    time = page.evaluate("S.time")
    for n, w in enumerate(words[1:], 2):
        assert colour(w) != ink, w
        enter(w)
        assert colour(w) == ink, w
        assert page.locator("#list .miss").count() == len(words) - n
        if n == 3:
            page.reload()
            assert page.locator("#list .miss").count() == len(words) - n
    assert "with the words revealed" in page.inner_text("#end")
    assert page.locator("#share").count() == 0
    assert page.evaluate("[S.starAt, S.time, store.get('done', []).length]") == [0, time, 0]


def test_rotate_animates(page):
    """The board swings a quarter turn from where it was, letters stay upright, and taps land mid-turn."""
    page.evaluate("""() => {
        window.at = () => [...document.querySelectorAll('.cell .up')].map(g => {
            const m = g.getScreenCTM(), b = document.getElementById('pond').getBoundingClientRect();
            return [(m.e - b.left) * 400 / b.width, (m.f - b.top) * 400 / b.height, m.b];
        });
        window.spin = ms => {
            document.getElementById('rot').click();
            window.anim = document.getElementById('pond').getAnimations().at(-1);
            anim.pause();
            anim.currentTime = ms;
        };
    }""")
    rest = page.evaluate("at()")
    start = page.evaluate("() => { spin(0); return at(); }")
    for a, b in zip(rest, start):
        assert a == pytest.approx(b, abs=0.1)
    half = page.evaluate("() => { anim.currentTime = 225; return at(); }")
    # The top-left letter passes the top middle of the board on its way to the top right.
    assert half[0] == pytest.approx([200, 200 - 150 * 2 ** 0.5, 0], abs=0.5)
    assert page.evaluate("""() => {
        const b = document.getElementById('pond').getBoundingClientRect(), [x, y] = at()[5];
        return hit({clientX: b.left + x * b.width / 400, clientY: b.top + y * b.height / 400}, 10);
    }""") == 5
    # A second click mid-turn carries on from the same place.
    for a, b in zip(half, page.evaluate("() => { spin(0); return at(); }")):
        assert a == pytest.approx(b, abs=0.5)
    end = page.evaluate("() => { document.getAnimations().forEach(a => a.finish()); return at(); }")
    assert end[0] == pytest.approx([350, 350, 0], abs=0.1)
    page.emulate_media(reduced_motion="reduce")
    page.click("#rot")
    assert page.evaluate("document.getElementById('pond').getAnimations().length") == 0


def test_only_new_tadpoles_animate(page):
    """Finding a word animates the tadpoles it creates; the rest stay still, as they do on rotate and reload."""
    page.evaluate("""() => {
        window.shown = () => [...document.querySelectorAll('#frogs > g')].map(g => +g.dataset.i).sort();
        window.moving = () => document.getAnimations().filter(a => a.effect.target.matches('.frog'))
            .map(a => +a.effect.target.closest('[data-i]').dataset.i).sort();
    }""")
    batches = 0
    for w in page.evaluate("[...G.sol.keys()]")[:-1]:
        before, after, moving, names = page.evaluate("""w => {
            document.getAnimations().forEach(a => a.finish());
            const before = shown();
            path = pathFor(w);
            submit();
            const names = document.getAnimations().filter(a => a.effect.target.matches('.frog')).map(a => a.animationName);
            return [before, shown(), moving(), [...new Set(names)].sort()];
        }""", w)
        assert names == (["jig", "pop"] if moving else []), w
        assert set(moving) == set(after) - set(before), w
        batches += bool(before and moving)
    assert batches > 1
    assert page.evaluate("""() => {
        document.getAnimations().forEach(a => a.finish());
        document.getElementById('rot').click();
        return moving();
    }""") == []
    assert page.evaluate("() => { load(id); return [shown().length > 0, moving()]; }") == [True, []]


def test_consecutive_reveals_differ_in_colour(page):
    """Tadpoles from one word share a colour, which is never that of the reveal before. Reloading keeps them."""
    for seed in range(1, 13):
        reveals, kept = page.evaluate("""id => {
            load(id);
            const reveals = [];
            for (const w of [...G.sol.keys()]) {
                const before = {...frogs};
                path = pathFor(w);
                submit();
                const fresh = Object.keys(frogs).filter(i => !(i in before)).map(i => frogs[i]);
                if (fresh.length) reveals.push([...new Set(fresh)]);
            }
            const was = JSON.stringify(frogs);
            load(id);
            return [reveals, JSON.stringify(frogs) === was];
        }""", f"r{seed}")
        assert len(reveals) > 1 and kept, seed
        assert all(len(c) == 1 for c in reveals), (seed, reveals)
        assert all(a != b for a, b in zip(reveals, reveals[1:])), (seed, reveals)


def test_tadpoles_dance_when_finished(page):
    """Nobody dances until the last word; then all 16 do, rippling out from one corner."""
    dancers = """() => document.getAnimations().filter(a => a.animationName === 'dance')
        .map(a => a.effect.getTiming().delay)"""
    solve = "ws => { for (const w of ws) { path = pathFor(w); submit(); } }"
    words = page.evaluate("[...G.sol.keys()]")
    page.evaluate(solve, words[:-1])
    assert page.evaluate(dancers) == []
    page.evaluate(solve, words[-1:])
    delays = page.evaluate(dancers)
    assert len(delays) == 16
    assert len({round(d) for d in delays}) == 7
    page.locator("#pond").click(position={"x": 60, "y": 60})
    assert page.locator("#frogs .frog").count() == 16
    assert page.inner_text("#word") == "Every word found"
    page.emulate_media(reduced_motion="reduce")
    assert page.evaluate(dancers) == []


def test_title_bounces_on_load_and_hover(page):
    """The title bounces once when the page loads and once per hover, and still reads as Polliword."""
    bouncing = """() => document.getAnimations().filter(a => a.animationName === 'bounce')
        .map(a => a.effect.getTiming().iterations)"""
    settle = "document.getAnimations().forEach(a => a.finish())"
    assert page.get_by_role("heading", name="Polliword").count() == 1
    page.reload()
    assert page.evaluate(bouncing) == [1] * 9
    page.evaluate(settle)
    assert page.evaluate(bouncing) == []
    for _ in range(2):
        page.hover("#logo")
        assert page.evaluate(bouncing) == [1] * 9
        page.evaluate(settle)
        page.mouse.move(5, 700)
        assert page.evaluate(bouncing) == []


def test_fits_phone_width(page):
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


@pytest.mark.parametrize("sandbox", [None, "allow-scripts", "allow-scripts allow-same-origin"])
def test_embedded_frame(browser, sandbox):
    """Embedded previews block history.replaceState and may block localStorage."""
    pg = browser.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.route("https://host.test/**",
             lambda r: r.fulfill(body="<!DOCTYPE html><body></body>", content_type="text/html"))
    pg.goto("https://host.test/?a=1")
    pg.evaluate("""([html, sandbox]) => {
        const f = document.createElement('iframe');
        if (sandbox) f.setAttribute('sandbox', sandbox);
        f.width = 1000; f.height = 700; f.srcdoc = html;
        document.body.append(f);
    }""", [GAME.read_text(encoding="utf-8"), sandbox])
    f = pg.frame_locator("iframe")
    f.locator("#rand").click()
    f.locator("#which", has_text="Puzzle").wait_for()
    frame = pg.frames[1]
    word = frame.evaluate("[...G.sol.keys()][0]")
    frame.evaluate("window.focus()")
    pg.keyboard.type(word)
    pg.keyboard.press("Enter")
    assert f.locator("#n").inner_text().startswith("1 of ")
    assert errors == []
    pg.close()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", *sys.argv[1:]]))

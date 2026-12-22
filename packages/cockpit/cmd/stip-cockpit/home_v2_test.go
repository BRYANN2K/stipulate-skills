package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"testing"

	"github.com/charmbracelet/lipgloss"
	"github.com/muesli/termenv"
)

var ansiTestRE = regexp.MustCompile(`\x1b\[[0-9;?]*[A-Za-z]`)

// v2 is a home, 150 by 44, on beta: a PR with a cost, tokens, titled
// criteria and a try checklist in the given states.
func v2(t *testing.T, top string, states ...string) model {
	t.Helper()
	var checks []string
	for _, st := range states {
		checks = append(checks, `{"n": 1, "scenario": "it runs", "state": "`+st+`"}`)
	}
	raw := `{"schema_version": 1, "engine": "3", "project": "lab", "base": "dev",
 "run": {"state": "idle", "label": "run ended"}, "cost": 8.94, ` + top + `
 "specs": [{"id": "beta", "title": "answer beta", "status": "pr", "proven": true, "stage": 3,
   "attempts": 1, "max_attempts": 6, "cost": 2.56, "elapsed": 1680, "passing": 2, "total": 2,
   "tokens": {"in": 612000, "out": 41000, "cache": 498000},
   "criteria": [{"id": "AC-1", "title": "Every change appends a line", "text": "When a state changes", "ok": true, "known": true},
                {"id": "AC-2", "title": "", "text": "When no file exists", "ok": true, "known": true}],
   "try": {"command": "true", "scenarios": ["it runs"], "checks": [` + strings.Join(checks, ",") + `]}}],
 "needs_you": [{"kind": "review", "id": "beta", "text": "#8", "commands": ["accept beta"]}]}`
	mod, err := parseModel([]byte(raw))
	if err != nil {
		t.Fatal(err)
	}
	m := newModel(Engine{Python: "python3", Path: "/x/stip.py", Root: t.TempDir()})
	m.m, m.w, m.h = mod, 150, 44
	return m
}

func plain(m model) string { return ansiTestRE.ReplaceAllString(m.View(), "") }

func TestTokensAreWrittenAsTheDesignSays(t *testing.T) {
	for n, want := range map[float64]string{0: "0", 999: "999", 1000: "1k", 186000: "186k", 185600: "186k",
		999600: "1M", 1100000: "1.1M", 2410000: "2.41M", 2000000: "2M", 1920000: "1.92M"} {
		if got := tokens(n); got != want {
			t.Errorf("tokens(%v) = %q, want %q", n, got, want)
		}
	}
}

func TestTheHeaderShowsTheRunsTokensAfterItsCost(t *testing.T) {
	view := plain(v2(t, `"tokens": {"in": 2410000, "out": 186000, "cache": 1920000},`))
	if !regexp.MustCompile(`\$8\.94\s+·\s+tokens 2\.41M in 186k out 1\.92M cache`).MatchString(view) {
		t.Fatalf("no token figures after the cost:\n%s", view)
	}
	if old := plain(v2(t, "")); strings.Contains(old, "tokens ") || !strings.Contains(old, "$8.94") {
		t.Fatalf("a status without tokens should show the cost alone:\n%s", old)
	}
}

func TestTheDetailShowsCostTokensAndCriteriaTitles(t *testing.T) {
	view := plain(v2(t, "", "untried"))
	for _, want := range []string{"COST      $2.56 · try 1/6 · 28 min", "TOKENS    612k in · 41k out · 498k cache",
		"ACCEPTANCE CRITERIA  2/2", "✓ AC-1 Every change appends a line", "✓ AC-2 When no file exists"} {
		if !strings.Contains(view, want) {
			t.Errorf("the detail lacks %q:\n%s", want, view)
		}
	}
}

func TestTheTryRowFollowsTheChecklist(t *testing.T) {
	for want, states := range map[string][]string{
		"· not tried 0/3 checks · p opens the checklist": {"untried", "untried", "untried"},
		"· tried 1/3 checks · p opens the checklist":     {"ok", "untried", "untried"},
		"✗ 1 failed · 1/3 ok · p opens the checklist":    {"ok", "failed", "untried"},
		"✓ tried 3/3 ok": {"ok", "ok", "ok"},
	} {
		if view := plain(v2(t, "", states...)); !strings.Contains(view, "try       "+want) {
			t.Errorf("%v: no %q in:\n%s", states, want, view)
		}
	}
	if view := plain(v2(t, "")); strings.Contains(view, "tried") {
		t.Errorf("a spec without checks has no try row:\n%s", view)
	}
}

func TestHOpensTheHelpOverTheHomeAndHOrEscClosesIt(t *testing.T) {
	m := v2(t, "", "untried")
	if !strings.Contains(plain(m), "h help") {
		t.Fatal("the key bar should end with h help")
	}
	m, _ = press(t, m, "h")
	view := plain(m)
	for _, want := range []string{"The list", "The signs", "The header", "Keys", "read again from the cache", "stip cockpit"} {
		if !strings.Contains(view, want) {
			t.Errorf("the help lacks %q:\n%s", want, view)
		}
	}
	for _, l := range strings.Split(view, "\n") {
		if n := len([]rune(l)); n > 150 {
			t.Fatalf("the help widens the screen to %d cells: %q", n, l)
		}
	}
	if got := len(strings.Split(view, "\n")); got != 44 {
		t.Fatalf("the help changes the screen's height to %d", got)
	}
	m, _ = press(t, m, "down") // a key of the home does nothing behind the help
	if m.home.row != 0 || !m.help {
		t.Fatal("the help should swallow the home's keys")
	}
	for _, k := range []string{"h", "esc"} {
		closed, _ := press(t, m, k)
		if view := plain(closed); strings.Contains(view, "The signs") || !strings.Contains(view, "ACCEPTANCE CRITERIA") {
			t.Errorf("%s should close the help:\n%s", k, view)
		}
	}
}

func TestTheHelpFitsTheSmallestTerminal(t *testing.T) {
	m := v2(t, "", "untried")
	m.w, m.h = 80, 24
	m, _ = press(t, m, "h")
	lines := strings.Split(plain(m), "\n")
	if len(lines) != 24 {
		t.Fatalf("%d lines in a terminal of 24", len(lines))
	}
	for _, l := range lines {
		if n := len([]rune(l)); n > 80 {
			t.Fatalf("a line of %d cells in a terminal of 80: %q", n, l)
		}
	}
}

// fakeEngine is a stip.py that prints a fixed status and logs every other command.
func fakeEngine(t *testing.T, m model) (model, string) {
	t.Helper()
	dir := t.TempDir()
	script := `import json, sys
from pathlib import Path
here = Path(__file__).parent
if sys.argv[1:] == ["status", "--json"]:
    print(json.dumps({"schema_version": 1, "engine": "fake", "specs": [{"id": "beta", "title": "read again", "status": "pr"}]}))
else:
    open(here / "calls.txt", "a").write(" | ".join(sys.argv[1:]) + "\n")
    print("done")
`
	if err := os.WriteFile(filepath.Join(dir, "stip.py"), []byte(script), 0o644); err != nil {
		t.Fatal(err)
	}
	m.eng = Engine{Python: "python3", Path: filepath.Join(dir, "stip.py"), Root: dir}
	return m, filepath.Join(dir, "calls.txt")
}

func TestKeysAreParsedAsNamesOrTextToType(t *testing.T) {
	var got []string
	for _, k := range parseKeys("right,Down, esc ,not ok,enter,space,comma,,h") {
		got = append(got, k.String())
	}
	want := "right down esc n o t   o k enter   , h"
	if strings.Join(got, " ") != want {
		t.Fatalf("got %q, want %q", strings.Join(got, " "), want)
	}
}

func TestAReplayRunsTheEngineCommandToItsEndAndReadsTheProjectAgain(t *testing.T) {
	if _, err := exec.LookPath("python3"); err != nil {
		t.Skip("python3 is needed for the fake engine")
	}
	replaying = true
	defer func() { replaying = false }()
	m, calls := fakeEngine(t, v2(t, "", "untried"))
	m = m.replay(parseKeys("r,not ready,enter"))
	raw, _ := os.ReadFile(calls)
	if strings.TrimSpace(string(raw)) != "reject | beta | not ready" {
		t.Fatalf("the engine was called with %q", raw)
	}
	if m.scr != scrHome || len(m.busy) != 0 || m.loading {
		t.Fatalf("the replay should end on the home with nothing running: screen %d, busy %v, loading %v", m.scr, m.busy, m.loading)
	}
	if view := plain(m); !strings.Contains(view, "stip fake") || !strings.Contains(view, "✓ done") {
		t.Fatalf("the frame should show the project read after the command:\n%s", view)
	}
}

func TestAReplayRunsATerminalCommandWithoutATerminalAndStopsOnQuit(t *testing.T) {
	if _, err := exec.LookPath("python3"); err != nil {
		t.Skip("python3 is needed for the fake engine")
	}
	m, calls := fakeEngine(t, v2(t, "", "untried"))
	m = m.replay(parseKeys("t,q,r"))
	raw, _ := os.ReadFile(calls)
	if strings.TrimSpace(string(raw)) != "try | beta | --run" {
		t.Fatalf("the engine was called with %q", raw)
	}
	if m.term != nil || m.ask != nil {
		t.Fatal("no terminal opens in a replay, and no key is replayed after q")
	}
}

func TestANarrowHomeCutsNoTokenFigure(t *testing.T) {
	m := v2(t, `"tokens": {"in": 2410000, "out": 186000, "cache": 1920000},`, "untried")
	m.w, m.h = 100, 34
	m.m.Run = Run{State: "running", Label: "run active · 01:12"}
	view := plain(m)
	for _, want := range []string{"01:12  ·  $8.94", "tokens     2.41M in 186k out 1.92M cache", "TOKENS    612k in 41k out 498k cache", "h help  │  q quit"} {
		if !strings.Contains(view, want) {
			t.Errorf("a home of 100 by 34 lacks %q:\n%s", want, view)
		}
	}
}

func TestEveryHelpLineFitsItsBox(t *testing.T) {
	for _, l := range helpLines(scrHome) {
		if n := lipgloss.Width(l); n > 72 {
			t.Errorf("a help line of %d cells would wrap: %q", n, ansiTestRE.ReplaceAllString(l, ""))
		}
	}
}

func TestAWideHeaderWithALongRunLabelAndNoTokensStillDraws(t *testing.T) {
	m := v2(t, "")
	m.w, m.h = 100, 40
	m.m.Run.Label = "run interrupted while the builder of beta was fixing the reviewer's findings, try 3 of 6"
	view := plain(m) // an older engine sends no tokens: the header must not look for them
	if strings.Contains(view, "tokens ") || !strings.Contains(view, "run interrupted") {
		t.Fatalf("the run line should be cut, with no token line:\n%s", view)
	}
	for _, l := range strings.Split(view, "\n") {
		if lipgloss.Width(l) > m.w {
			t.Fatalf("a line is wider than the window: %q", l)
		}
	}
}

func TestAReplayStartsNoTimer(t *testing.T) {
	replaying = true
	defer func() { replaying = false }()
	if tick() != nil {
		t.Fatal("a replay has no clock: tick should start no timer")
	}
	if (&embTerm{watch: func() bool { return false }}).poll() != nil {
		t.Fatal("a replay should not wait on a terminal's watcher")
	}
}

func TestTheCostRowShowsTheAgentsTimeAndTheTotal(t *testing.T) {
	mod, err := parseModel([]byte(`{"schema_version": 1, "engine": "3", "project": "lab", "base": "dev",
 "run": {"state": "idle", "label": "run ended"},
 "specs": [{"id": "beta", "title": "answer beta", "status": "pr", "proven": true, "stage": 3,
   "attempts": 1, "max_attempts": 6, "cost": 2.56, "elapsed": 1680, "time": {"agents": 2460, "total": 3900}}],
 "needs_you": [{"kind": "review", "id": "beta", "text": "#8", "commands": ["accept beta"]}]}`))
	if err != nil {
		t.Fatal(err)
	}
	m := newModel(Engine{Python: "python3", Path: "/x/stip.py", Root: t.TempDir()})
	m.m, m.w, m.h = mod, 150, 44
	view := plain(m)
	if want := "COST      $2.56 · try 1/6 · agents 41 min · total 1 h 05 min"; !strings.Contains(view, want) {
		t.Errorf("the detail lacks %q:\n%s", want, view)
	}
}

// highlighted is what a view's cursor line shows on the selection background.
func highlighted(t *testing.T, view string) string {
	t.Helper()
	for _, line := range strings.Split(view, "\n") {
		if !strings.Contains(line, "❯") {
			continue
		}
		var on strings.Builder
		bg, at := "", 0
		for _, m := range append(ansiTestRE.FindAllStringIndex(line, -1), []int{len(line), len(line)}) {
			if bg == "36;36;36" {
				on.WriteString(line[at:m[0]])
			}
			code := line[m[0]:m[1]]
			if _, rgb, ok := strings.Cut(code, "48;2;"); ok {
				bg = strings.TrimSuffix(rgb, "m")
			} else if code == "\x1b[0m" {
				bg = ""
			}
			at = m[1]
		}
		return on.String()
	}
	t.Fatalf("no row under the cursor:\n%s", view)
	return ""
}

// The colours of a row (its mark, its reason, its PR number) once cut the
// highlight after two cells.
func TestTheRowUnderTheCursorIsHighlightedAcrossItsList(t *testing.T) {
	lipgloss.SetColorProfile(termenv.TrueColor)
	t.Cleanup(func() { lipgloss.SetColorProfile(termenv.Ascii) })

	home := v2(t, "")
	live := v2(t, "")
	live.scr = scrLive
	live.live = &liveModel{id: "beta", sel: -1, steps: []stepInfo{{name: "01-build-1", seconds: 274}, {name: "02-review-1", seconds: 61}}}
	for name, c := range map[string]struct {
		view string
		row  string
		w    int
	}{
		"home": {home.View(), "❯ ◆ beta     review", lipgloss.Width(home.homeList(40, 0)[1])},
		"live": {live.View(), "❯ ✓ 02-review-1    1:01", 26},
	} {
		got := highlighted(t, c.view)
		if !strings.HasPrefix(got, c.row) || lipgloss.Width(got) < c.w {
			t.Errorf("%s highlights %q, want %q over %d cells or more", name, got, c.row, c.w)
		}
	}
}

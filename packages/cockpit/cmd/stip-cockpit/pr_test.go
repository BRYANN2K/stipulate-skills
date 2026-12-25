package main

import (
	"os"
	"os/exec"
	"regexp"
	"strings"
	"testing"
)

// prModelOn is a cockpit, 150 by 44, on alpha: a proven PR whose try
// scenarios are in the given states. No state: a spec without scenarios.
func prModelOn(t *testing.T, states ...string) model {
	t.Helper()
	scenarios := []string{"A run writes start and end lines", "events --spec prints only its lines",
		"events --follow shows new lines", "a torn last line is skipped", "docs explain the line format"}
	var checks, names []string
	for i, st := range states {
		note := ""
		if st == "failed" {
			note = "the next event was lost"
		}
		checks = append(checks, `{"n": `+itoa(i+1)+`, "scenario": "`+scenarios[i]+`", "state": "`+st+`", "note": "`+note+`"}`)
		names = append(names, `"`+scenarios[i]+`"`)
	}
	command := ""
	if len(states) > 0 {
		command = "python3 .stip/stip.py events --follow"
	}
	raw := `{"schema_version": 1, "engine": "3", "project": "lab", "base": "dev",
 "run": {"state": "idle", "label": "run ended"}, "cost": 2.56,
 "specs": [{"id": "alpha", "title": "The engine's event stream", "status": "pr", "proven": true, "stage": 3,
   "attempts": 1, "max_attempts": 6, "cost": 2.56, "passing": 2, "total": 2, "diff_lines": 517,
   "pr": "https://github.com/o/lab/pull/8", "pr_label": "#8",
   "tokens": {"in": 612000, "out": 41000, "cache": 498000},
   "criteria": [{"id": "AC-1", "title": "Every state change appends one line", "text": "When a state changes", "ok": true, "known": true},
                {"id": "AC-2", "title": "", "text": "When no file exists", "ok": false, "known": true}],
   "review": {"verdict": "ok", "findings": [{"where": "scripts/stip.py:322", "problem": "os.pread is missing on Windows", "severity": "medium"}]},
   "decisions": [{"decision": "Kept seq as the only total order", "why": "ts has one-second precision"}],
   "ci": {"state": "pass", "checks": [{"name": "test", "bucket": "pass", "required": true}]},
   "try": {"command": "` + command + `", "scenarios": [` + strings.Join(names, ",") + `], "checks": [` + strings.Join(checks, ",") + `]}}],
 "needs_you": [{"kind": "review", "id": "alpha", "text": "#8", "commands": ["accept alpha"]}]}`
	mod, err := parseModel([]byte(raw))
	if err != nil {
		t.Fatal(err)
	}
	m := newModel(Engine{Python: "python3", Path: "/x/stip.py", Root: t.TempDir()})
	m.m, m.w, m.h = mod, 150, 44
	return m
}

var mixed = []string{"ok", "failed", "untried", "untried", "untried"}

func TestThePRScreenShowsTheChecklistWithItsSignsNoteAndCommand(t *testing.T) {
	m, _ := press(t, prModelOn(t, mixed...), "p")
	view := plain(m)
	for _, want := range []string{`TRY IT.*1/5 ok · 1 failed`, `✓ A run writes start and end lines`,
		`✗ events --spec prints only its lines`, `you: the next event was lost`, `· events --follow shows new lines`,
		`\$ python3 \.stip/stip\.py events --follow`, `DECIDE`, `merge into dev`, `when all 5 are ok, or with a reason`} {
		if !regexp.MustCompile(want).MatchString(view) {
			t.Errorf("the PR screen lacks %q:\n%s", want, view)
		}
	}
	// the command sits under the selected scenario, and follows the cursor
	lines := strings.Split(view, "\n")
	under := func(view []string, scenario string) bool {
		for i, l := range view {
			if strings.Contains(l, scenario) {
				return i+1 < len(view) && strings.Contains(view[i+1], "$ python3")
			}
		}
		return false
	}
	if !under(lines, "A run writes start and end lines") {
		t.Errorf("the command should be under the first scenario:\n%s", view)
	}
	m, _ = press(t, m, "down", "down")
	if !under(strings.Split(plain(m), "\n"), "events --follow shows new lines") {
		t.Errorf("the command should follow the cursor:\n%s", plain(m))
	}
}

func TestASpecWithoutScenariosSaysSoAndMergesAtOnce(t *testing.T) {
	m, _ := press(t, prModelOn(t), "p")
	if view := plain(m); !strings.Contains(view, "No try scenario to check.") {
		t.Fatalf("an empty checklist should say so:\n%s", view)
	}
	if _, ran := press(t, m, " "); ran != nil {
		t.Fatalf("space without a scenario ran %v", ran)
	}
	if _, ran := press(t, m, "x"); ran != nil {
		t.Fatalf("x without a scenario ran %v", ran)
	}
	if _, ran := press(t, m, "m"); strings.Join(ran, " ") != "accept alpha" {
		t.Fatalf("ran %v", ran)
	}
}

func TestSpaceMarksTheSelectedScenarioOkAndTheArrowsMoveBetweenThem(t *testing.T) {
	m, ran := press(t, prModelOn(t, mixed...), "p", " ")
	if strings.Join(ran, " ") != "try alpha --ok 1" {
		t.Fatalf("ran %v", ran)
	}
	if _, ran = press(t, m, "down", "down", "up", " "); strings.Join(ran, " ") != "try alpha --ok 2" {
		t.Fatalf("ran %v", ran)
	}
	// the cursor stops at both ends
	if _, ran = press(t, m, "up", "up", " "); strings.Join(ran, " ") != "try alpha --ok 1" {
		t.Fatalf("ran %v", ran)
	}
	if _, ran = press(t, m, "down", "down", "down", "down", "down", "down", "down", " "); strings.Join(ran, " ") != "try alpha --ok 5" {
		t.Fatalf("ran %v", ran)
	}
}

func TestXAsksForANoteAndMarksTheScenarioFailed(t *testing.T) {
	m, ran := press(t, prModelOn(t, mixed...), "p", "down", "down", "x")
	if m.ask == nil || ran != nil {
		t.Fatalf("x should ask for a note, ran %v", ran)
	}
	if view := plain(m); !strings.Contains(view, "events --follow shows new lines") || !strings.Contains(view, "TRY IT") {
		t.Fatalf("the note is asked over the checklist:\n%s", view)
	}
	if _, ran = press(t, m, "b", "r", "o", "k", "e", "n", "enter"); strings.Join(ran, "|") != "try|alpha|--failed|3|--note|broken" {
		t.Fatalf("ran %v", ran)
	}
	m, ran = press(t, m, "esc")
	if m.ask != nil || ran != nil || m.scr != scrPR {
		t.Fatalf("esc cancels the note and stays on the PR, ran %v", ran)
	}
}

func TestANoteOrAReasonStartingWithADashReachesTheEngineAsText(t *testing.T) {
	m, _ := press(t, prModelOn(t, mixed...), "p")
	if _, ran := press(t, m, "x", "-", "v", "enter"); strings.Join(ran, "|") != "try|alpha|--failed|1|--note=-v" {
		t.Fatalf("ran %v", ran)
	}
	if _, ran := press(t, m, "m", "-", "v", "enter"); strings.Join(ran, "|") != "accept|alpha|--reason=-v" {
		t.Fatalf("ran %v", ran)
	}
}

func TestEnterRunsTheTry(t *testing.T) {
	_, ran := press(t, prModelOn(t, mixed...), "p", "enter")
	// the embedded terminal runs: sh -c 'cd "$1" && "$2" "$3" try "$4" --run' sh <root> <python> <engine> <id>
	if len(ran) == 0 || !strings.HasSuffix(ran[0], `try "$4" --run`) || ran[len(ran)-1] != "alpha" {
		t.Fatalf("ran %v", ran)
	}
}

func TestMMergesWhenEveryScenarioIsOkAndAsksWhyOtherwise(t *testing.T) {
	if _, ran := press(t, prModelOn(t, "ok", "ok", "ok"), "p", "m"); strings.Join(ran, " ") != "accept alpha" {
		t.Fatalf("ran %v", ran)
	}
	if _, ran := press(t, prModelOn(t, "ok", "ok"), "m"); strings.Join(ran, " ") != "accept alpha" {
		t.Fatalf("from the home, ran %v", ran)
	}
	for _, keys := range [][]string{{"p", "m"}, {"m"}} { // on the PR screen, then on the home
		m, ran := press(t, prModelOn(t, "ok", "failed", "untried"), keys...)
		if m.ask == nil || ran != nil {
			t.Fatalf("m with a scenario not ok should ask why, ran %v", ran)
		}
		if !strings.Contains(plain(m), "1 of 3") {
			t.Fatalf("the question says how many scenarios are ok:\n%s", plain(m))
		}
		if _, ran = press(t, m, "o", "k", "enter"); strings.Join(ran, "|") != "accept|alpha|--reason|ok" {
			t.Fatalf("ran %v", ran)
		}
	}
}

func TestRSendsThePRBackWithAReason(t *testing.T) {
	m, _ := press(t, prModelOn(t, mixed...), "p", "r")
	if m.ask == nil {
		t.Fatal("r should ask why")
	}
	if _, ran := press(t, m, "n", "o", "enter"); strings.Join(ran, "|") != "reject|alpha|no" {
		t.Fatalf("ran %v", ran)
	}
}

func TestThePRCrumbAndTheLeftColumn(t *testing.T) {
	m, _ := press(t, prModelOn(t, mixed...), "p")
	view := plain(m)
	crumb := strings.Split(view, "\n")[0]
	if !strings.Contains(crumb, "PR #8 · 517 lines · try 1/6 · $2.56 · 612k in · 41k out") {
		t.Errorf("the crumb is %q", crumb)
	}
	for _, want := range []string{`PROVEN BY THE ENGINE`, `✓ AC-1\s+Every state change appends one line`,
		`✗ AC-2\s+When no file exists`, `CI`, `REVIEW`, `medium\s+scripts/stip.py:322`, `os.pread is missing on Windows`,
		`WHAT THE BUILDER DECIDED`, `Kept seq as the only total order`,
		`↑↓ check.*enter run.*space ok.*x failed.*m merge.*r send back.*d diff.*esc back.*h help`} {
		if !regexp.MustCompile(want).MatchString(view) {
			t.Errorf("the PR screen lacks %q:\n%s", want, view)
		}
	}
	// an engine that prints no tokens: the crumb leaves them out
	m.m.Specs[0].Tokens = nil
	if crumb := strings.Split(plain(m), "\n")[0]; !strings.Contains(crumb, "$2.56") || strings.Contains(crumb, " in") {
		t.Errorf("the crumb without tokens is %q", crumb)
	}
}

func TestHOpensThePRScreensHelpAndClosesIt(t *testing.T) {
	m, _ := press(t, prModelOn(t, mixed...), "p")
	if strings.Contains(plain(m), "Keys") {
		t.Fatal("the help is closed at first")
	}
	m, _ = press(t, m, "h")
	view := plain(m)
	for _, want := range []string{"Keys", "space", "with a reason", "TRY IT"} {
		if !strings.Contains(view, want) {
			t.Errorf("the help lacks %q:\n%s", want, view)
		}
	}
	for _, l := range prHelp(false) {
		if n := len([]rune(ansiTestRE.ReplaceAllString(l, ""))); n > 72 {
			t.Errorf("a help line of %d cells: %q", n, l)
		}
	}
	if m, _ = press(t, m, "h"); strings.Contains(plain(m), "Keys") || m.scr != scrPR {
		t.Fatal("h closes the help and stays on the PR")
	}
}

// An engine older than the checklist prints scenarios and no checks: they
// show untried, and m asks for a reason.
func TestScenariosWithoutChecksShowUntried(t *testing.T) {
	m := prModelOn(t, mixed...)
	m.m.Specs[0].Try.Checks = nil
	m, _ = press(t, m, "p")
	if view := plain(m); !regexp.MustCompile(`TRY IT.*0/5 ok · 0 failed`).MatchString(view) ||
		!strings.Contains(view, "· events --spec prints only its lines") {
		t.Fatalf("the scenarios should show untried:\n%s", view)
	}
	if _, ran := press(t, m, "down", " "); strings.Join(ran, " ") != "try alpha --ok 2" {
		t.Fatalf("ran %v", ran)
	}
	if m, _ = press(t, m, "m"); m.ask == nil {
		t.Fatal("m should ask why")
	}
}

func TestALongChecklistKeepsItsCursorOnAShortScreen(t *testing.T) {
	m := prModelOn(t, mixed...)
	m.w, m.h = 80, 24
	m, _ = press(t, m, "p")
	for i := 0; i < 4; i++ {
		m, _ = press(t, m, "down")
	}
	view := plain(m)
	if !strings.Contains(view, "docs explain the line") || !strings.Contains(view, "TRY IT") {
		t.Fatalf("the last scenario, selected, should be on screen under the title:\n%s", view)
	}
	if got := len(strings.Split(view, "\n")); got != 24 {
		t.Fatalf("the screen has %d lines, not 24", got)
	}
}

func TestAMarkStaysOnThePRScreenAndARefusedMergeStaysOnTheWaitScreen(t *testing.T) {
	if _, err := exec.LookPath("python3"); err != nil {
		t.Skip("python3 is needed for the fake engine")
	}
	replaying = true
	defer func() { replaying = false }()
	m, calls := fakeEngine(t, v2(t, "", "untried"))
	m = m.replay(parseKeys("p,space"))
	raw, _ := os.ReadFile(calls)
	if strings.TrimSpace(string(raw)) != "try | beta | --ok | 1" {
		t.Fatalf("the engine was called with %q", raw)
	}
	if m.scr != scrPR || len(m.busy) != 0 {
		t.Fatalf("a mark should come back to the PR screen, got screen %d", m.scr)
	}
	m.eng.Path = "/no/such/engine.py" // the engine refuses
	m = m.replay(parseKeys("m"))
	if m.scr != scrWait || m.wait == nil || !m.wait.done || len(m.wait.reasons) == 0 {
		t.Fatalf("a refused merge should stay on the wait screen with its reasons, got screen %d", m.scr)
	}
}

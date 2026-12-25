package main

import (
	"encoding/json"
	"strings"
	"testing"

	"github.com/charmbracelet/lipgloss"
)

func checkOf(t *testing.T, raw string) *CriteriaCheck {
	t.Helper()
	var c CriteriaCheck
	if err := json.Unmarshal([]byte(raw), &c); err != nil {
		t.Fatal(err)
	}
	return &c
}

const refused = `{"head": "1a2b3c4d5e6f7a8b", "reason": "AC-2 not held, AC-3 unclear", "held_back": "criteria", "criteria": [
 {"id": "AC-1", "verdict": "held", "evidence": "it printed 42"},
 {"id": "AC-2", "verdict": "not held", "quote": "exit 2", "evidence": "it exits 0, twice"},
 {"id": "AC-3", "verdict": "unclear", "quote": "an invalid address", "readings": ["empty is invalid", "empty means the default"]}],
 "notes": ["slow on a big file"]}`

const redTests = `{"head": "", "reason": "the attempt budget (6) ran out", "held_back": "tests", "criteria": []}`

// heldModel is the cockpit on alpha's PR screen, parked with the given check.
func heldModel(t *testing.T, check string) model {
	t.Helper()
	m := prModelOn(t, "ok")
	s := m.m.spec("alpha")
	s.Status, s.PR, s.PRLabel, s.Proven = "parked", "", "", false
	s.Question = "No pull request is open.\nFAILED tests/x_test.py::test_y"
	s.Check = checkOf(t, check)
	m, _ = press(t, m, "p")
	return m
}

func TestTheCheckBlockGivesWhatEachRefusedCriterionNeeds(t *testing.T) {
	want := `CRITERIA CHECK  on 1a2b3c4d5e
✓ AC-1 held
✗ AC-2 not held · “exit 2”
  it exits 0, twice
? AC-3 unclear · “an invalid address”
  reads as: empty is invalid
  or as: empty means the default
· note: slow on a big file`
	if got := plainLines(checkLines(checkOf(t, refused), 100)); got != want {
		t.Errorf("got:\n%s\nwant:\n%s", got, want)
	}
	if checkLines(nil, 100) != nil {
		t.Error("a block without a check")
	}
}

func TestTheCheckBlockWrapsInsideItsColumn(t *testing.T) {
	c := checkOf(t, refused)
	c.Criteria[1].Evidence = strings.Repeat("a long evidence ", 20)
	c.OpenedAnyway = strings.Repeat("a long reason ", 10)
	for _, l := range checkLines(c, 40) {
		if lipgloss.Width(l) > 40 {
			t.Errorf("line wider than the column: %q", l)
		}
	}
}

func TestAHeldSpecShowsItsWaysOutAndNoMerge(t *testing.T) {
	view := plain(heldModel(t, refused))
	for _, want := range []string{"held back: no pull request", "s  fine as it is", "o  open the PR anyway"} {
		if !strings.Contains(view, want) {
			t.Errorf("the screen lacks %q:\n%s", want, view)
		}
	}
	for _, no := range []string{"merge", "open on GitHub", "QUESTION", "Not proven:"} {
		if strings.Contains(view, no) {
			t.Errorf("a held spec shows %q:\n%s", no, view)
		}
	}
}

func TestRedTestsKeepTheirOutputAndCannotBeFineAsTheyAre(t *testing.T) {
	m := heldModel(t, redTests)
	view := plain(m)
	for _, want := range []string{"the attempt budget (6) ran out", "FAILED tests/x_test.py::test_y"} {
		if !strings.Contains(view, want) {
			t.Errorf("the screen lacks %q:\n%s", want, view)
		}
	}
	if strings.Contains(view, "fine as it is") || strings.Contains(view, "the builder parked") {
		t.Errorf("red tests shown as a question or as fine:\n%s", view)
	}
	if m, ran := press(t, m, "s"); m.ask != nil || ran != nil {
		t.Errorf("s should do nothing: ask %v ran %v", m.ask, ran)
	}
}

func TestEachKeyOfAHeldSpecRunsItsCommand(t *testing.T) {
	for k, want := range map[string]string{"a": "answer|alpha|ok", "s": "answer|alpha|--as-is|ok", "o": "open|alpha|ok"} {
		if _, ran := press(t, heldModel(t, refused), k, "o", "k", "enter"); strings.Join(ran, "|") != want {
			t.Errorf("%s ran %v, want %s", k, ran, want)
		}
		if m, ran := press(t, heldModel(t, refused), k, "o", "k", "esc"); m.ask != nil || ran != nil {
			t.Errorf("%s then esc: ask %v ran %v", k, m.ask, ran)
		}
	}
	// a text that starts with a dash is not an option
	if _, ran := press(t, heldModel(t, refused), "s", "-", "1", "enter"); strings.Join(ran, "|") != "answer|alpha|--as-is|--|-1" {
		t.Errorf("ran %v", ran)
	}
}

func TestALongPromptKeepsItsInputOnASmallScreen(t *testing.T) {
	m := heldModel(t, refused)
	m.w, m.h = 80, 24
	for _, k := range []string{"a", "s", "o"} {
		m, _ := press(t, m, k, "o", "k")
		if view := plain(m); !strings.Contains(view, "› ok") || !strings.Contains(view, "enter send") {
			t.Errorf("%s: the input is cut:\n%s", k, view)
		}
	}
}

func TestMergeNamesTheCriteriaThatAreNotHeldUnlessOpenedAnyway(t *testing.T) {
	m := prModelOn(t, "ok")
	s := m.m.spec("alpha")
	s.Check = checkOf(t, refused)
	s.Check.HeldBack = ""
	m, _ = press(t, m, "p", "m")
	want := "AC-2 is not held, AC-3 is unclear. Why merge alpha anyway? It stays in its history."
	if m.ask == nil || m.ask.prompt != want {
		t.Fatalf("ask %+v, want prompt %q", m.ask, want)
	}
	m, _ = press(t, m, "esc")
	s.Check.OpenedAnyway = "the demo is tomorrow"
	if m, ran := press(t, m, "m"); m.ask != nil || strings.Join(ran, "|") != "accept|alpha" {
		t.Errorf("ask %v ran %v", m.ask, ran)
	}
	s.QA = []QAResult{{Recipe: "qa/smoke", State: "failed"}} // the reason given was not about it
	if m, _ := press(t, m, "m"); m.ask == nil || strings.Contains(m.ask.prompt, "AC-2") {
		t.Errorf("a failed QA still needs its reason, and only it: %+v", m.ask)
	}
}

func TestThePRHelpFitsAndExplainsAHeldSpec(t *testing.T) {
	for _, held := range []bool{false, true} {
		lines := prHelp(held)
		if help := plainLines(lines); !strings.Contains(help, "open the PR anyway") || !strings.Contains(help, "CRITERIA") {
			t.Errorf("held %v: the help does not explain it:\n%s", held, help)
		}
		if len(lines) > 42 { // a terminal of 44 lines cuts the rest
			t.Errorf("held %v: %d lines", held, len(lines))
		}
		for _, l := range lines {
			if lipgloss.Width(l) > 72 {
				t.Errorf("a help line wider than 72 cells: %q", l)
			}
		}
	}
}

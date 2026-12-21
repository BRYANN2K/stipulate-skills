package main

import (
	"strings"
	"testing"
)

// lineWith is the index of the first line of the view holding text, or -1.
func lineWith(view, text string) int {
	for i, l := range strings.Split(view, "\n") {
		if strings.Contains(l, text) {
			return i
		}
	}
	return -1
}

func narrowPR(t *testing.T, w, h int, states ...string) model {
	t.Helper()
	m := prModelOn(t, states...)
	m.w, m.h = w, h
	m, _ = press(t, m, "p")
	return m
}

func TestUnder100ColumnsThePRScreenIsOneColumnTheChecklistFirst(t *testing.T) {
	view := plain(narrowPR(t, 80, 60, mixed...))
	try, decide, proven := lineWith(view, "TRY IT"), lineWith(view, "DECIDE"), lineWith(view, "PROVEN BY THE ENGINE")
	if !(0 <= try && try < decide && decide < proven) {
		t.Fatalf("want TRY IT, DECIDE, then PROVEN BY THE ENGINE; got lines %d, %d, %d:\n%s", try, decide, proven, view)
	}
	for _, want := range []string{"AC-1  Every state change appends one line", "REVIEW", "WHAT THE BUILDER DECIDED",
		"1/5 ok · 1 failed", "$ python3 .stip/stip.py events --follow"} {
		if !strings.Contains(view, want) {
			t.Errorf("no %q in one column:\n%s", want, view)
		}
	}
	for i, l := range strings.Split(view, "\n") {
		if n := len([]rune(l)); n > 80 {
			t.Errorf("line %d is %d cells wide, over 80: %q", i, n, l)
		}
	}
}

func TestTheBreakpointIsAt100Columns(t *testing.T) {
	view := plain(narrowPR(t, 99, 60, mixed...))
	if lineWith(view, "TRY IT") == lineWith(view, "PROVEN BY THE ENGINE") {
		t.Errorf("two columns at 99:\n%s", view)
	}
	view = plain(narrowPR(t, 100, 60, mixed...))
	if lineWith(view, "TRY IT") != lineWith(view, "PROVEN BY THE ENGINE") {
		t.Errorf("one column at 100:\n%s", view)
	}
}

func TestTheKeysRunTheSameCommandsInOneColumn(t *testing.T) {
	m := narrowPR(t, 80, 60, mixed...)
	if _, ran := press(t, m, "down", " "); strings.Join(ran, " ") != "try alpha --ok 2" {
		t.Errorf("space ran %q", ran)
	}
	m, _ = press(t, m, "down", "x")
	if m.ask == nil {
		t.Fatalf("x asked for no note")
	}
	if _, ran := press(t, narrowPR(t, 80, 60, "ok", "ok"), "m"); strings.Join(ran, " ") != "accept alpha" {
		t.Errorf("m ran %q", ran)
	}
}

func TestOneColumnScrollsToTheEngineSectionsAndTheArrowsBringTheCursorBack(t *testing.T) {
	m := narrowPR(t, 80, 24, mixed...)
	if view := plain(m); strings.Contains(view, "WHAT THE BUILDER DECIDED") || !strings.Contains(view, "TRY IT") {
		t.Fatalf("a short screen starts on the checklist:\n%s", view)
	}
	for i := 0; i < 6; i++ {
		m, _ = press(t, m, "pgdown")
	}
	if view := plain(m); !strings.Contains(view, "WHAT THE BUILDER DECIDED") || strings.Contains(view, "TRY IT") {
		t.Fatalf("pgdn did not reach the builder's decisions:\n%s", view)
	}
	m, _ = press(t, m, "down")
	if view := plain(m); !strings.Contains(view, "✗ events --spec prints only its lines") ||
		!strings.Contains(view, "$ python3 .stip/stip.py events --follow") {
		t.Fatalf("down did not bring the selected scenario back:\n%s", view)
	}
	m, _ = press(t, m, "up")
	if view := plain(m); !strings.Contains(view, "TRY IT") {
		t.Fatalf("the first scenario comes without its title:\n%s", view)
	}
}

func TestAReviewNoteWithoutAVerdictIsShown(t *testing.T) {
	m := prModelOn(t, mixed...)
	s := m.m.spec("alpha")
	s.Review.Verdict, s.Review.Findings, s.Review.Note = "", nil, "the reviewer timed out"
	m, _ = press(t, m, "p")
	view := plain(m)
	if !strings.Contains(view, "the reviewer timed out") || strings.Contains(view, "not reviewed yet") {
		t.Fatalf("the note is dropped:\n%s", view)
	}
	s.Review.Note = ""
	if view := plain(m); !strings.Contains(view, "not reviewed yet") {
		t.Fatalf("no verdict and no note should read not reviewed yet:\n%s", view)
	}
}

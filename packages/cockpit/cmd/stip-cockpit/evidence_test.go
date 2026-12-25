package main

import (
	"encoding/json"
	"strings"
	"testing"

	"github.com/charmbracelet/lipgloss"
)

func evidenceOf(t *testing.T, raw string) *Evidence {
	t.Helper()
	var s Spec
	if err := json.Unmarshal([]byte(`{"evidence": `+raw+`}`), &s); err != nil {
		t.Fatal(err)
	}
	return s.Evidence
}

func plainLines(lines []string) string {
	return ansiTestRE.ReplaceAllString(strings.Join(lines, "\n"), "")
}

func TestTheEvidenceBlockShowsTheCommitTheCommandsAndTheDocs(t *testing.T) {
	e := evidenceOf(t, `{"head": "1a2b3c4d5e6f7a8b9c0d", "acceptance": {"cmd": "python3 -m unittest", "code": 0},
 "check": {"cmd": "make check", "code": 2}, "docs": [{"path": "docs/stip3.md", "ok": true}, {"path": "README.md", "ok": false}]}`)
	got := plainLines(evidenceLines(e, nil, 80))
	want := "EVIDENCE  on 1a2b3c4d5e\n✓ python3 -m unittest → exit 0\n✗ make check → exit 2\n✓ docs/stip3.md\n✗ README.md missing"
	if got != want {
		t.Errorf("got:\n%s\nwant:\n%s", got, want)
	}
}

func TestTheEvidenceBlockSaysWhenThereIsNoCheck(t *testing.T) {
	e := evidenceOf(t, `{"head": "1a2b", "acceptance": {"cmd": "t", "code": 1}, "check": null, "docs": []}`)
	got := plainLines(evidenceLines(e, nil, 80))
	if want := "EVIDENCE  on 1a2b\n✗ t → exit 1\n· no check"; got != want {
		t.Errorf("got:\n%s\nwant:\n%s", got, want)
	}
}

func TestALongEvidenceCommandWrapsInsideTheColumn(t *testing.T) {
	cmd := strings.Repeat("python3 -m unittest ", 6) + "end"
	e := &Evidence{Head: "1a2b3c4d5e6f", Acceptance: &EvidenceRun{Cmd: cmd, Code: 0}}
	lines := evidenceLines(e, nil, 40)
	for _, l := range lines {
		if lipgloss.Width(l) > 40 {
			t.Errorf("line wider than the column: %q", l)
		}
	}
	got := plainLines(lines)
	if strings.Count(got, "→ exit 0") != 1 || !strings.Contains(got, "\n  python3") {
		t.Errorf("the command does not wrap with its exit code:\n%s", got)
	}
}

func TestNoEvidenceGivesNoBlockAndThePRScreenKeepsItsSections(t *testing.T) {
	if l := evidenceLines(nil, nil, 80); l != nil {
		t.Errorf("a block without evidence: %q", l)
	}
	m, _ := press(t, prModelOn(t), "p")
	view := plain(m)
	if strings.Contains(view, "EVIDENCE") {
		t.Errorf("EVIDENCE without evidence:\n%s", view)
	}
	for _, want := range []string{"PROVEN BY THE ENGINE", "CI", "REVIEW"} {
		if !strings.Contains(view, want) {
			t.Errorf("no %s:\n%s", want, view)
		}
	}
}

func TestThePRScreenShowsTheEvidenceBeforeTheCIAndTheReviewersNoteAfterTheFindings(t *testing.T) {
	m := prModelOn(t)
	s := m.m.spec("alpha")
	s.Evidence = &Evidence{Head: "1a2b3c4d5e6f", Acceptance: &EvidenceRun{Cmd: "make test", Code: 0}}
	s.Review.Note = "two nits left as they are"
	m, _ = press(t, m, "p")
	view := plain(m)
	at := func(s string) int { return strings.Index(view, s) }
	if !(0 <= at("PROVEN BY THE ENGINE") && at("PROVEN BY THE ENGINE") < at("EVIDENCE  on 1a2b3c4d5e") &&
		at("EVIDENCE") < at("CI  ") && at("os.pread is missing") < at("two nits left as they are") &&
		at("two nits left as they are") < at("WHAT THE BUILDER DECIDED")) {
		t.Errorf("the order is wrong:\n%s", view)
	}
	if !strings.Contains(view, "ts has one-second precision") {
		t.Errorf("the decision lost its why:\n%s", view)
	}
}

func TestThePRHelpExplainsTheEvidence(t *testing.T) {
	help := plainLines(prHelp(false))
	for _, want := range []string{"EVIDENCE", "exit code"} {
		if !strings.Contains(help, want) {
			t.Errorf("the help does not say %q:\n%s", want, help)
		}
	}
	for _, l := range prHelp(false) {
		if lipgloss.Width(l) > 72 {
			t.Errorf("a help line wider than 72 cells: %q", l)
		}
	}
}

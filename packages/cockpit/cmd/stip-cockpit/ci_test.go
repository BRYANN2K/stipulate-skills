package main

import (
	"fmt"
	"regexp"
	"strings"
	"testing"
)

var ansi = regexp.MustCompile(`\x1b\[[0-9;?]*[A-Za-z]`)

// ciHome is the home screen of a cockpit whose model holds one PR per CI
// given (raw JSON, "" for an engine that prints no `ci`), and the needs given.
func ciHome(t *testing.T, needs string, cis ...string) string {
	t.Helper()
	var specs []string
	for i, ci := range cis {
		s := fmt.Sprintf(`{"id": "s%d", "title": "answer", "status": "pr", "proven": true, "stage": 3,
			"pr": "https://github.com/o/lab/pull/%d", "pr_label": "#%d"`, i, i, i)
		if ci != "" {
			s += `, "ci": ` + ci
		}
		specs = append(specs, s+"}")
	}
	raw := `{"schema_version": 1, "project": "lab", "base": "dev", "run": {"state": "ended", "label": "last run ended"},
		"specs": [` + strings.Join(specs, ",") + `], "needs_you": [` + needs + `]}`
	mod, err := parseModel([]byte(raw))
	if err != nil {
		t.Fatal(err)
	}
	m := newModel(Engine{Python: "python3", Path: "/x/stip.py", Root: t.TempDir()})
	m.m, m.w, m.h = mod, 160, 44
	return ansi.ReplaceAllString(m.View(), "")
}

func ciRowOf(screen string) string {
	re := regexp.MustCompile(`(^|[\s│])CI\s{2,}\S`)
	for _, l := range strings.Split(screen, "\n") {
		if re.MatchString(l) {
			return l
		}
	}
	return ""
}

const review0 = `{"kind": "review", "id": "s0", "text": "#0", "commands": []}`

func TestARedCIShowsItsFailedRequiredChecksAndWhatItTook(t *testing.T) {
	row := ciRowOf(ciHome(t, `{"kind": "ci", "id": "s0", "text": "red", "commands": []}`,
		`{"state": "fail", "reruns": 1, "fixes": 2, "checks": [
			{"name": "commitlint", "bucket": "fail", "required": true},
			{"name": "build", "bucket": "cancel", "required": true},
			{"name": "unit", "bucket": "pass", "required": true},
			{"name": "scan", "bucket": "fail", "required": false}]}`))
	for _, want := range []string{"✗", "commitlint", "build", "rerun 1", "fix 2"} {
		if !strings.Contains(row, want) {
			t.Errorf("the CI row lacks %q: %q", want, row)
		}
	}
	for _, not := range []string{"unit", "scan"} {
		if strings.Contains(row, not) {
			t.Errorf("the CI row lists %q as a failed required check: %q", not, row)
		}
	}
}

func TestEveryCheckCountsWhenTheBranchRequiresNone(t *testing.T) {
	row := ciRowOf(ciHome(t, review0, `{"state": "fail", "counted": "all", "checks": [
		{"name": "lint", "bucket": "fail", "required": false}, {"name": "unit", "bucket": "pass", "required": false}]}`))
	if !strings.Contains(row, "lint") || strings.Contains(row, "optional") || strings.Contains(row, "unit") {
		t.Errorf("expected lint alone as failed: %q", row)
	}
}

func TestAGreenCICountsRequiredChecksAndNamesFailingOptionalOnes(t *testing.T) {
	row := ciRowOf(ciHome(t, review0, `{"state": "pass", "checks": [
		{"name": "commitlint", "bucket": "pass", "required": true},
		{"name": "unit", "bucket": "pass", "required": true},
		{"name": "scan", "bucket": "fail", "required": false},
		{"name": "docs", "bucket": "pass", "required": false}]}`))
	for _, want := range []string{"✓", "2/2", "scan (optional)"} {
		if !strings.Contains(row, want) {
			t.Errorf("the CI row lacks %q: %q", want, row)
		}
	}
	if strings.Contains(row, "docs") || strings.Contains(row, "rerun") || strings.Contains(row, "fix") {
		t.Errorf("the CI row says too much: %q", row)
	}
}

func TestAPendingCICountsRequiredChecksDone(t *testing.T) {
	row := ciRowOf(ciHome(t, review0, `{"state": "pending", "checks": [
		{"name": "commitlint", "bucket": "pass", "required": true},
		{"name": "unit", "bucket": "pending", "required": true},
		{"name": "scan", "bucket": "pending", "required": false}]}`))
	if !strings.Contains(row, "pending") || !strings.Contains(row, "1/2") {
		t.Errorf("expected pending 1/2: %q", row)
	}
}

func TestNoCIRowWithoutACI(t *testing.T) {
	word := regexp.MustCompile(`\bCI\b`)
	for _, ci := range []string{"", `{"state": "none", "checks": []}`, `{"state": "", "checks": []}`} {
		if screen := ciHome(t, review0, ci); word.MatchString(screen) {
			t.Errorf("ci %q: the screen mentions CI:\n%s", ci, screen)
		}
	}
}

func TestALongListOfFailedChecksIsShortened(t *testing.T) {
	var checks []string
	for i := 0; i < 12; i++ {
		checks = append(checks, fmt.Sprintf(`{"name": "check-number-%d", "bucket": "fail", "required": true}`, i))
	}
	screen := ciHome(t, review0, `{"state": "fail", "checks": [`+strings.Join(checks, ",")+`]}`)
	row := ciRowOf(screen)
	if !strings.Contains(row, "check-number-0") || !strings.Contains(screen, "+8 more") || strings.Contains(screen, "check-number-11") {
		t.Errorf("expected the first names then +8 more:\n%s", screen)
	}
}

func TestRedCIsAreCountedInNeedsYouAndMarkedInTheSpecColumn(t *testing.T) {
	red := `{"state": "fail", "checks": [{"name": "lint", "bucket": "fail", "required": true}]}`
	one := ciHome(t, `{"kind": "ci", "id": "s0", "text": "red", "commands": []}`, red)
	if !strings.Contains(one, "1 red CI") || strings.Contains(one, "1 red CIs") {
		t.Errorf("expected 1 red CI:\n%s", one)
	}
	two := ciHome(t, `{"kind": "ci", "id": "s0", "text": "red", "commands": []},
		{"kind": "ci", "id": "s1", "text": "red", "commands": []}`, red, red)
	if !strings.Contains(two, "2 red CIs") || strings.Count(two, "✗ s") != 2 || strings.Count(two, "CI red") != 2 {
		t.Errorf("expected 2 red CIs, each marked CI red:\n%s", two)
	}
}

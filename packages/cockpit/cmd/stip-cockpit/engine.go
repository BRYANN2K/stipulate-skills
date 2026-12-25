package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"hash/fnv"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

// SchemaVersion is the version of `stip.py status --json` this cockpit reads.
const SchemaVersion = 1

// The model printed by `stip.py status --json` (schema 1). The engine computes
// everything; the cockpit only draws it.
type Model struct {
	SchemaVersion  int     `json:"schema_version"`
	Engine         string  `json:"engine"`
	At             string  `json:"at"`
	Project        string  `json:"project"`
	Root           string  `json:"root"`
	Base           string  `json:"base"`
	Run            Run     `json:"run"`
	Specs          []Spec  `json:"specs"`
	Drafts         []Draft `json:"drafts"`
	NeedsYou       []Need  `json:"needs_you"`
	Progress       float64 `json:"progress"`
	MergedProgress float64 `json:"merged_progress"`
	Passing        int     `json:"passing"`
	Total          int     `json:"total"`
	Merged         int     `json:"merged"`
	Count          int     `json:"count"`
	Cost           float64 `json:"cost"`
	Tokens         *Tokens `json:"tokens"` // every spec's tokens; nil with an engine that does not count them
	Events         []Event `json:"events"`
}

// Tokens are what the agents read (in), wrote (out) and read again from the
// cache. Floats, so a number the engine prints as 1.0 still parses.
type Tokens struct {
	In    float64 `json:"in"`
	Out   float64 `json:"out"`
	Cache float64 `json:"cache"`
}

type Run struct {
	State   string   `json:"state"`
	Label   string   `json:"label"`
	Running []string `json:"running"`
}

type Criterion struct {
	ID    string `json:"id"`
	Title string `json:"title"` // the readable name; empty with an older engine
	Text  string `json:"text"`
	OK    bool   `json:"ok"`
	Known bool   `json:"known"`
	// The test plan, in plain words; empty with an engine older than it.
	Steps  []string `json:"steps"`
	Expect []string `json:"expect"`
	Tests  []string `json:"tests"`
}

// Comment is one comment of the tech lead on a line of contract.md. State is
// open until a revision reads it, then applied or not_applied, with what the
// LLM did (or why it did nothing) in Outcome.
type Comment struct {
	ID      string  `json:"id"`
	Line    float64 `json:"line"`
	Section string  `json:"section"`
	Quote   string  `json:"quote"`
	Text    string  `json:"text"`
	State   string  `json:"state"`
	Outcome string  `json:"outcome"`
}

func (c Comment) open() bool { return c.State == "" || c.State == "open" }

// Revision is the LLM's last rewrite of a contract from its comments: what
// it cost, and the whole base contract as a diff.
type Revision struct {
	N       float64    `json:"n"`
	Cost    float64    `json:"cost_usd"`
	Seconds float64    `json:"seconds"`
	Tokens  *Tokens    `json:"tokens"`
	Changes float64    `json:"changes"`
	Diff    []DiffLine `json:"diff"`
}

// DiffLine is one line of a revision's diff: Op is "-", "+" or " ".
type DiffLine struct {
	Op   string `json:"op"`
	Text string `json:"text"`
}

type Decision struct {
	Decision string `json:"decision"`
	Why      string `json:"why"`
}

type Finding struct {
	Where    string `json:"where"`
	Problem  string `json:"problem"`
	Severity string `json:"severity"`
}

type Review struct {
	Verdict  string    `json:"verdict"`
	Findings []Finding `json:"findings"`
	Fixed    bool      `json:"fixed"`
	Note     string    `json:"note"`
	Undone   string    `json:"undone"`
}

// Evidence is what the engine ran on the commit it tested; nil with an
// engine older than it.
type Evidence struct {
	Head       string        `json:"head"`
	Acceptance *EvidenceRun  `json:"acceptance"`
	Check      *EvidenceRun  `json:"check"` // nil: the project has no check
	Docs       []EvidenceDoc `json:"docs"`
}

// QAResult is one QA recipe of a spec, as the engine left it: passed, failed,
// unavailable or error, with its counts and the reason when there is one.
type QAResult struct {
	Recipe  string `json:"recipe"`
	State   string `json:"state"`
	Passed  int    `json:"passed"`
	Failed  int    `json:"failed"`
	Blocked int    `json:"blocked"`
	Runs    int    `json:"runs"`
	Report  string `json:"report"`
	Reason  string `json:"reason"`
}

// EvidenceRun is one command the engine ran, with its exit code.
type EvidenceRun struct {
	Cmd  string `json:"cmd"`
	Code int    `json:"code"`
}

// EvidenceDoc is one doc the spec had to update: there or missing.
type EvidenceDoc struct {
	Path string `json:"path"`
	OK   bool   `json:"ok"`
}

type Live struct {
	Activity string `json:"activity"`
	Step     string `json:"step"`
	Kind     string `json:"kind"`
}

type TryKit struct {
	Command   string     `json:"command"`
	Scenarios []string   `json:"scenarios"`
	Checks    []TryCheck `json:"checks"` // the manual try, one check per scenario; none with an older engine
}

// TryCheck is one scenario of the manual try: untried, ok or failed.
type TryCheck struct {
	N        int    `json:"n"`
	Scenario string `json:"scenario"`
	State    string `json:"state"`
	Note     string `json:"note"`
}

// list is the checklist: the engine's checks, or, with an engine older than
// them, its scenarios, all untried.
func (t TryKit) list() []TryCheck {
	if len(t.Checks) > 0 || len(t.Scenarios) == 0 {
		return t.Checks
	}
	out := make([]TryCheck, len(t.Scenarios))
	for i, sc := range t.Scenarios {
		out[i] = TryCheck{N: i + 1, Scenario: sc, State: "untried"}
	}
	return out
}

// tally counts the checks marked ok and failed; the rest are untried.
func (t TryKit) tally() (ok, failed int) {
	for _, c := range t.Checks {
		switch c.State {
		case "ok":
			ok++
		case "failed":
			failed++
		}
	}
	return ok, failed
}

type Event struct {
	At    string `json:"at"`
	ID    string `json:"id"`
	Event string `json:"event"`
}

type Spec struct {
	ID             string         `json:"id"`
	Title          string         `json:"title"`
	Status         string         `json:"status"`
	Glyph          string         `json:"glyph"`
	Label          string         `json:"label"`
	Colour         string         `json:"colour"`
	Stage          int            `json:"stage"`
	Attempts       int            `json:"attempts"`
	MaxAttempts    int            `json:"max_attempts"`
	Criteria       []Criterion    `json:"criteria"`
	Passing        int            `json:"passing"`
	Total          int            `json:"total"`
	Cost           float64        `json:"cost"`
	Tokens         *Tokens        `json:"tokens"`
	Elapsed        *float64       `json:"elapsed"`
	Time           *SpecTime      `json:"time"`
	DiffLines      int            `json:"diff_lines"`
	PR             string         `json:"pr"`
	PRLabel        string         `json:"pr_label"`
	Detail         string         `json:"detail"`
	Proven         bool           `json:"proven"`
	Question       string         `json:"question"`
	Error          string         `json:"error"`
	Decisions      []Decision     `json:"decisions"`
	Review         Review         `json:"review"`
	Evidence       *Evidence      `json:"evidence"`
	QA             []QAResult     `json:"qa"`             // absent or empty: no QA
	Check          *CriteriaCheck `json:"criteria_check"` // nil: no check of the criteria
	Findings       string         `json:"findings"`
	Live           Live           `json:"live"`
	Worktree       string         `json:"worktree"`
	BaseCommit     string         `json:"base_commit"`
	Warning        string         `json:"warning"`
	UnprovenReason string         `json:"unproven_reason"`
	Inputs         []string       `json:"inputs"`
	ContractPath   string         `json:"contract_path"`
	TestsPath      string         `json:"tests_path"`
	AcceptanceTail string         `json:"acceptance_tail"`
	Try            TryKit         `json:"try"`
	History        []Event        `json:"history"`
	CI             CI             `json:"ci"`
	Comments       []Comment      `json:"comments"` // none with an engine older than comments
	Revision       *Revision      `json:"revision"` // nil unless the LLM revised the contract
}

// CI is the CI of the spec's PR, as the engine follows it. State is pass,
// pending, fail or none; an older engine prints no `ci`, which reads as none.
type CI struct {
	State   string  `json:"state"`
	Checks  []Check `json:"checks"`
	Reruns  int     `json:"reruns"`
	Fixes   int     `json:"fixes"`
	Counted string  `json:"counted"` // "all" when the base branch requires no check: every check counts
}

type Check struct {
	Name     string `json:"name"`
	Bucket   string `json:"bucket"` // pass, fail, cancel, pending, skipping
	Required bool   `json:"required"`
	Link     string `json:"link"`
}

func (c Check) red() bool { return c.Bucket == "fail" || c.Bucket == "cancel" }

// counts reports whether a check decides the CI's state.
func (ci CI) counts(c Check) bool { return c.Required || ci.Counted == "all" }

type Draft struct {
	ID           string      `json:"id"`
	Title        string      `json:"title"`
	Questions    []string    `json:"questions"`
	Criteria     []Criterion `json:"criteria"`
	Inputs       []string    `json:"inputs"`
	ContractPath string      `json:"contract_path"`
	TestsPath    string      `json:"tests_path"`
	Rejected     string      `json:"rejected"`
	Comments     []Comment   `json:"comments"`
	Revision     *Revision   `json:"revision"`
}

// Need is one thing that waits for the tech lead, with the engine commands that settle it.
type Need struct {
	Kind     string   `json:"kind"`
	ID       string   `json:"id"`
	Text     string   `json:"text"`
	Commands []string `json:"commands"`
}

func (m *Model) spec(id string) *Spec {
	for i := range m.Specs {
		if m.Specs[i].ID == id {
			return &m.Specs[i]
		}
	}
	return nil
}

func (m *Model) draft(id string) *Draft {
	for i := range m.Drafts {
		if m.Drafts[i].ID == id {
			return &m.Drafts[i]
		}
	}
	return nil
}

// Engine runs the project's stip.py. Every action of the cockpit is one of its commands.
type Engine struct {
	Python string
	Path   string
	Root   string
}

func (e Engine) command(ctx context.Context, args ...string) *exec.Cmd {
	c := exec.CommandContext(ctx, e.Python, append([]string{e.Path}, args...)...)
	c.Dir = e.Root
	return c
}

// Line is the command as the key bar shows it, so it can be typed by hand.
func (e Engine) Line(args ...string) string {
	parts := []string{"stip.py"}
	for _, a := range args {
		if a == "" || strings.ContainsAny(a, " \"'$`\\") {
			a = "\"" + strings.ReplaceAll(a, "\"", "\\\"") + "\""
		}
		parts = append(parts, a)
	}
	return strings.Join(parts, " ")
}

// Status reads the whole model.
func (e Engine) Status() (*Model, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	out, err := e.command(ctx, "status", "--json").Output()
	if err != nil {
		var ee *exec.ExitError
		if errors.As(err, &ee) && len(ee.Stderr) > 0 {
			return nil, fmt.Errorf("stip.py status --json: %s", strings.TrimSpace(string(ee.Stderr)))
		}
		return nil, fmt.Errorf("stip.py status --json: %w", err)
	}
	return parseModel(out)
}

func parseModel(raw []byte) (*Model, error) {
	var m Model
	if err := json.Unmarshal(raw, &m); err != nil {
		return nil, fmt.Errorf("stip.py status --json: unreadable output (%v); the engine may be older than the cockpit", err)
	}
	if m.SchemaVersion != SchemaVersion {
		return nil, fmt.Errorf("this cockpit reads status schema %d, the engine prints schema %d: update the older one",
			SchemaVersion, m.SchemaVersion)
	}
	return &m, nil
}

// Run runs an engine command and returns its combined output.
func (e Engine) Run(args ...string) (string, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Minute)
	defer cancel()
	out, err := e.command(ctx, args...).CombinedOutput()
	return strings.TrimSpace(string(out)), err
}

// findRoot returns the nearest folder, from dir upwards, holding .stip/config.json.
func findRoot(dir string) (string, error) {
	if dir == "" {
		wd, err := os.Getwd()
		if err != nil {
			return "", err
		}
		dir = wd
	}
	dir, _ = filepath.Abs(dir)
	for d := dir; ; d = filepath.Dir(d) {
		if _, err := os.Stat(filepath.Join(d, ".stip", "config.json")); err == nil {
			return d, nil
		}
		if filepath.Dir(d) == d {
			return "", fmt.Errorf("no .stip/config.json in %s or above: run the cockpit in a Stip 3 project, or pass --root", dir)
		}
	}
}

// signature changes when a file the model depends on changes: spec states,
// the run's heartbeat, live activity, drafts. A stat walk, far cheaper than
// asking the engine every second.
func signature(root string) string {
	h := fnv.New64a()
	for _, dir := range []string{".stip/state", ".stip/drafts"} {
		base := filepath.Join(root, dir)
		_ = filepath.WalkDir(base, func(p string, d fs.DirEntry, err error) error {
			if err != nil {
				return nil
			}
			rel, _ := filepath.Rel(base, p)
			depth := strings.Count(rel, string(filepath.Separator))
			if d.IsDir() {
				if p != base && (d.Name() == "steps" || d.Name() == "__pycache__" || depth >= 2) {
					return filepath.SkipDir
				}
				return nil
			}
			if info, err := d.Info(); err == nil {
				fmt.Fprintf(h, "%s %d %d\n", rel, info.ModTime().UnixNano(), info.Size())
			}
			return nil
		})
	}
	return fmt.Sprintf("%x", h.Sum64())
}

// readTests concatenates a spec's acceptance tests, one header per file.
func readTests(dir string) []string {
	var out []string
	_ = filepath.WalkDir(dir, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return nil
		}
		if d.IsDir() {
			if d.Name() == "__pycache__" || d.Name() == "node_modules" {
				return filepath.SkipDir
			}
			return nil
		}
		raw, err := os.ReadFile(p)
		if err != nil || len(raw) > 512*1024 {
			return nil
		}
		rel, _ := filepath.Rel(dir, p)
		if len(out) > 0 {
			out = append(out, "")
		}
		out = append(out, sViolet.Render("── "+rel+" ──"))
		out = append(out, strings.Split(strings.TrimRight(expandTabs(string(raw)), "\n"), "\n")...)
		return nil
	})
	if len(out) == 0 {
		return []string{sDim.Render("No acceptance test in " + dir)}
	}
	return out
}

func readLines(path string) []string {
	raw, err := os.ReadFile(path)
	if err != nil {
		return []string{sRed.Render("Cannot read " + path + ": " + err.Error())}
	}
	return strings.Split(strings.TrimRight(expandTabs(string(raw)), "\n"), "\n")
}

func expandTabs(s string) string { return strings.ReplaceAll(s, "\t", "    ") }

// SpecTime is the two durations of a started spec: the agents' own seconds,
// and the seconds from its start until it was ready for the human.
type SpecTime struct {
	Agents float64 `json:"agents"`
	Total  float64 `json:"total"`
}

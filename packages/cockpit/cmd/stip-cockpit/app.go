package main

import (
	"fmt"
	"os"
	"os/exec"
	"runtime"
	"strings"
	"time"

	"github.com/charmbracelet/bubbles/textinput"
	tea "github.com/charmbracelet/bubbletea"
)

// execCmd lets tests replace the programs the cockpit hands the terminal to.
type execCmd = exec.Cmd

type screen int

const (
	scrNeeds screen = iota
	scrSpecs
	scrSpec
	scrPR
	scrLive
)

var screenNames = []string{"Needs you", "Specs", "Spec", "PR", "Live"}

// app is the cockpit. It holds no project state of its own: everything it
// shows comes from `stip.py status --json`, and every action is a stip.py
// command, shown in the key bar.
type app struct {
	eng Engine
	m   *Model
	err string

	w, h   int
	screen screen
	frame  int

	needSel, specSel int
	focus            string // the spec the Spec, PR and Live screens show

	// Spec screen: the contract and its tests, side by side.
	contract, tests []string
	left, right     scroller
	pane            int
	readL, readR    bool

	// PR and Live screens.
	prScroll  scroller
	logLines  []string
	logScroll scroller
	logAt     time.Time

	// A one-line answer: a parked question, a rejection, a merge without a try.
	input    textinput.Model
	inputFor string
	inputID  string

	lastCmd, lastOut string
	lastOK           bool
	busy             bool

	sig      string
	loadedAt time.Time
	loading  bool
	help     bool

	// run starts an engine command; tests replace it to see what would run.
	run  func(args ...string) tea.Cmd
	exec func(what string, c *execCmd) tea.Cmd
}

type tickMsg time.Time
type modelMsg struct {
	m   *Model
	err error
	sig string
}
type doneMsg struct {
	line, out string
	err       error
}
type logMsg struct {
	id, text string
}
type execMsg struct {
	what string
	err  error
}

func newApp(eng Engine) *app {
	ti := textinput.New()
	ti.Prompt = "› "
	ti.CharLimit = 600
	a := &app{eng: eng, input: ti, logScroll: scroller{follow: true}}
	a.run = a.runEngine
	a.exec = func(what string, c *execCmd) tea.Cmd {
		return tea.ExecProcess(c, func(err error) tea.Msg { return execMsg{what, err} })
	}
	return a
}

func (a *app) Init() tea.Cmd { return tea.Batch(a.load(), tick()) }

func tick() tea.Cmd {
	return tea.Tick(time.Second, func(t time.Time) tea.Msg { return tickMsg(t) })
}

func (a *app) load() tea.Cmd {
	a.loading = true
	eng := a.eng
	return func() tea.Msg {
		sig := signature(eng.Root)
		m, err := eng.Status()
		return modelMsg{m, err, sig}
	}
}

func (a *app) loadLog(id string) tea.Cmd {
	eng := a.eng
	return func() tea.Msg {
		out, err := eng.Run("log", id)
		if err != nil && out == "" {
			out = err.Error()
		}
		return logMsg{id, out}
	}
}

func (a *app) runEngine(args ...string) tea.Cmd {
	a.busy = true
	a.lastCmd, a.lastOut = a.eng.Line(args...), "running…"
	eng := a.eng
	return func() tea.Msg {
		out, err := eng.Run(args...)
		return doneMsg{eng.Line(args...), out, err}
	}
}

func (a *app) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch msg := msg.(type) {
	case tea.WindowSizeMsg:
		a.w, a.h = msg.Width, msg.Height
		return a, nil
	case tickMsg:
		a.frame++
		var cmds []tea.Cmd
		if !a.loading && (signature(a.eng.Root) != a.sig || time.Since(a.loadedAt) > 10*time.Second) {
			cmds = append(cmds, a.load())
		}
		if a.screen == scrLive && a.focus != "" && time.Since(a.logAt) > 2*time.Second {
			a.logAt = time.Now()
			cmds = append(cmds, a.loadLog(a.focus))
		}
		return a, tea.Batch(append(cmds, tick())...)
	case modelMsg:
		a.loading, a.loadedAt = false, time.Now()
		if msg.err != nil {
			a.err = msg.err.Error()
			return a, nil
		}
		a.err, a.m, a.sig = "", msg.m, msg.sig
		a.clampSelection()
		return a, nil
	case doneMsg:
		a.busy = false
		a.lastCmd, a.lastOK = msg.line, msg.err == nil
		a.lastOut = firstLines(msg.out, 2)
		if msg.err != nil && a.lastOut == "" {
			a.lastOut = msg.err.Error()
		}
		return a, a.load()
	case execMsg:
		if msg.err != nil {
			a.lastOut, a.lastOK = msg.what+": "+msg.err.Error(), false
		}
		return a, a.load()
	case logMsg:
		if msg.id == a.focus {
			a.logLines = strings.Split(expandTabs(msg.text), "\n")
		}
		return a, nil
	case tea.MouseMsg:
		switch a.screen {
		case scrSpec:
			if a.pane == 0 {
				a.left.mouse(msg)
			} else {
				a.right.mouse(msg)
			}
		case scrPR:
			a.prScroll.mouse(msg)
		case scrLive:
			a.logScroll.mouse(msg)
		}
		return a, nil
	case tea.KeyMsg:
		return a.key(msg)
	}
	return a, nil
}

func (a *app) key(msg tea.KeyMsg) (tea.Model, tea.Cmd) {
	k := msg.String()
	if a.inputFor != "" {
		switch k {
		case "esc":
			a.inputFor = ""
			a.input.Blur()
			return a, nil
		case "enter":
			return a, a.submit()
		}
		var cmd tea.Cmd
		a.input, cmd = a.input.Update(msg)
		return a, cmd
	}
	if a.help {
		a.help = false
		return a, nil
	}
	switch k {
	case "ctrl+c", "q":
		return a, tea.Quit
	case "?":
		a.help = true
		return a, nil
	case "ctrl+r":
		return a, a.load()
	case "1", "2":
		a.screen = screen(k[0] - '1')
		return a, nil
	case "3", "4", "5":
		if id := a.selectedID(); id != "" {
			return a, a.open(id, screen(k[0]-'1'))
		}
		return a, nil
	case "esc", "backspace":
		if a.screen >= scrSpec {
			a.screen = scrNeeds
		}
		return a, nil
	}
	switch a.screen {
	case scrNeeds:
		return a, a.keyNeeds(k)
	case scrSpecs:
		return a, a.keySpecs(k)
	case scrSpec:
		return a, a.keySpec(k)
	case scrPR:
		return a, a.keyPR(k)
	case scrLive:
		a.logScroll.key(k, true)
	}
	return a, nil
}

func (a *app) keyNeeds(k string) tea.Cmd {
	if a.m == nil || len(a.m.NeedsYou) == 0 {
		return nil
	}
	n := a.m.NeedsYou[a.needSel]
	switch k {
	case "up", "k":
		a.needSel = max(0, a.needSel-1)
	case "down", "j":
		a.needSel = min(len(a.m.NeedsYou)-1, a.needSel+1)
	case "a":
		if n.Kind == "question" {
			a.ask("answer", n.ID, "Your answer to "+n.ID)
			return nil
		}
		return a.open(n.ID, scrSpec)
	case "enter", "right", "l":
		return a.open(n.ID, needScreen(n.Kind))
	}
	return nil
}

// needScreen is where an item of Needs you is settled.
func needScreen(kind string) screen {
	switch kind {
	case "review", "unproven", "error", "warning":
		return scrPR
	}
	return scrSpec
}

// rows of the Specs screen: approved specs, then drafts.
func (a *app) rows() []string {
	if a.m == nil {
		return nil
	}
	var ids []string
	for _, s := range a.m.Specs {
		ids = append(ids, s.ID)
	}
	for _, d := range a.m.Drafts {
		ids = append(ids, d.ID)
	}
	return ids
}

func (a *app) keySpecs(k string) tea.Cmd {
	rows := a.rows()
	if len(rows) == 0 {
		return nil
	}
	id := rows[a.specSel]
	switch k {
	case "up", "k":
		a.specSel = max(0, a.specSel-1)
	case "down", "j":
		a.specSel = min(len(rows)-1, a.specSel+1)
	case "enter", "right":
		if s := a.m.spec(id); s != nil && (s.Status == "pr" || s.Status == "merged" || s.Status == "error") {
			return a.open(id, scrPR)
		}
		return a.open(id, scrSpec)
	case "l":
		return a.open(id, scrLive)
	}
	return nil
}

// approvable: a draft with no open question, or a spec whose contract or citation changed.
func (a *app) approvable(id string) bool {
	if a.m == nil {
		return false
	}
	if d := a.m.draft(id); d != nil {
		return len(d.Questions) == 0
	}
	s := a.m.spec(id)
	return s != nil && s.Status == "changed"
}

func (a *app) keySpec(k string) tea.Cmd {
	switch k {
	case "tab", "left", "right", "h", "l":
		a.pane = 1 - a.pane
		return nil
	case "a":
		switch {
		case !a.approvable(a.focus):
			a.note("Nothing to approve: "+a.focus+" is not a draft waiting for approval.", false)
		case !a.readL || !a.readR:
			a.note("Read the contract and its tests to the end first (tab switches, G jumps to the end).", false)
		default:
			return a.run("approve", a.focus)
		}
		return nil
	case "e":
		editor := os.Getenv("EDITOR")
		if editor == "" {
			editor = "vi"
		}
		path := a.contractPath(a.focus)
		c := exec.Command("sh", "-c", editor+` "$1"`, "sh", path)
		return a.exec("edit", c)
	case "p":
		return a.open(a.focus, scrPR)
	}
	if a.pane == 0 {
		a.left.key(k, true)
	} else {
		a.right.key(k, true)
	}
	return nil
}

func (a *app) keyPR(k string) tea.Cmd {
	s := a.spec()
	if s == nil {
		a.prScroll.key(k, true)
		return nil
	}
	switch k {
	case "d":
		if s.Worktree == "" || s.BaseCommit == "" {
			a.note("No worktree for "+s.ID+": nothing to diff.", false)
			return nil
		}
		c := exec.Command("sh", "-c", `git -C "$1" diff --stat --patch "$2" HEAD | ${PAGER:-less -R}`, "sh", s.Worktree, s.BaseCommit)
		return a.exec("diff", c)
	case "o":
		if strings.HasPrefix(s.PR, "http") {
			opener := "xdg-open"
			if runtime.GOOS == "darwin" {
				opener = "open"
			}
			return a.exec("open", exec.Command(opener, s.PR))
		}
		if s.PR != "" {
			c := exec.Command("sh", "-c", `${PAGER:-less -R} "$1"`, "sh", s.PR)
			c.Dir = a.eng.Root
			return a.exec("PR", c)
		}
		a.note("No PR yet for "+s.ID+".", false)
		return nil
	case "t":
		if s.Try.Command == "" {
			a.note(s.ID+" has no try command in its spec.json.", false)
			return nil
		}
		a.lastCmd = a.eng.Line("try", s.ID, "--run")
		c := exec.Command("sh", "-c", `"$1" "$2" try "$3" --run; printf '\n[enter] back to the cockpit '; read _`,
			"sh", a.eng.Python, a.eng.Path, s.ID)
		c.Dir = a.eng.Root
		return a.exec("try", c)
	case "m":
		if s.Status != "pr" {
			a.note(s.ID+" has no PR to merge (status "+s.Status+").", false)
			return nil
		}
		if !s.tried() {
			a.ask("untried", s.ID, "You have not tried "+s.ID+" (t). Why merge it untried? (kept in its history)")
			return nil
		}
		return a.run("accept", s.ID)
	case "r":
		if s.Status == "merged" || s.Status == "rejected" {
			a.note(s.ID+" is "+s.Status+".", false)
			return nil
		}
		a.ask("reject", s.ID, "Why send "+s.ID+" back to its contract?")
		return nil
	case "a":
		if s.Status == "parked" {
			a.ask("answer", s.ID, "Your answer to "+s.ID)
		}
		return nil
	case "c":
		return a.open(s.ID, scrSpec)
	case "l":
		return a.open(s.ID, scrLive)
	}
	a.prScroll.key(k, true)
	return nil
}

func (a *app) ask(what, id, prompt string) {
	a.inputFor, a.inputID = what, id
	a.input.Placeholder = prompt
	a.input.SetValue("")
	a.input.Focus()
}

func (a *app) submit() tea.Cmd {
	text := strings.TrimSpace(a.input.Value())
	what, id := a.inputFor, a.inputID
	if text == "" {
		a.note("Empty: nothing sent. esc cancels.", false)
		return nil
	}
	a.inputFor = ""
	a.input.Blur()
	switch what {
	case "answer":
		return a.run("answer", id, text)
	case "reject":
		return a.run("reject", id, text)
	case "untried":
		return a.run("accept", id, "--untried", text)
	}
	return nil
}

func (a *app) note(text string, ok bool) { a.lastOut, a.lastOK = text, ok }

// open shows a spec on a screen, loading what that screen reads.
func (a *app) open(id string, to screen) tea.Cmd {
	if id != a.focus || to == scrSpec {
		a.left, a.right, a.pane = scroller{}, scroller{}, 0
		a.readL, a.readR = false, false
		a.contract = readLines(a.contractPath(id))
		a.tests = readTests(a.testsPath(id))
		a.prScroll = scroller{}
	}
	if id != a.focus {
		a.logLines, a.logScroll = nil, scroller{follow: true}
	}
	a.focus, a.screen = id, to
	if to == scrLive {
		a.logAt = time.Now()
		return a.loadLog(id)
	}
	return nil
}

func (a *app) contractPath(id string) string {
	if a.m != nil {
		if s := a.m.spec(id); s != nil {
			return s.ContractPath
		}
		if d := a.m.draft(id); d != nil {
			return d.ContractPath
		}
	}
	return ""
}

func (a *app) testsPath(id string) string {
	if a.m != nil {
		if s := a.m.spec(id); s != nil {
			return s.TestsPath
		}
		if d := a.m.draft(id); d != nil {
			return d.TestsPath
		}
	}
	return ""
}

func (a *app) spec() *Spec {
	if a.m == nil {
		return nil
	}
	return a.m.spec(a.focus)
}

// selectedID is the spec under the cursor of the list screens, or the focus.
func (a *app) selectedID() string {
	if a.m != nil {
		switch a.screen {
		case scrNeeds:
			if len(a.m.NeedsYou) > 0 {
				return a.m.NeedsYou[a.needSel].ID
			}
		case scrSpecs:
			if rows := a.rows(); len(rows) > 0 {
				return rows[a.specSel]
			}
		}
	}
	if a.focus != "" {
		return a.focus
	}
	if rows := a.rows(); len(rows) > 0 {
		return rows[0]
	}
	return ""
}

func (a *app) clampSelection() {
	a.needSel = min(a.needSel, max(0, len(a.m.NeedsYou)-1))
	a.specSel = min(a.specSel, max(0, len(a.rows())-1))
}

func firstLines(s string, n int) string {
	lines := strings.Split(strings.TrimSpace(s), "\n")
	if len(lines) > n {
		lines = append(lines[:n], fmt.Sprintf("(+%d lines)", len(lines)-n))
	}
	return strings.Join(lines, " · ")
}

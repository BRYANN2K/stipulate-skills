package main

import (
	"fmt"
	"os"
	"os/exec"
	"strings"
	"time"

	"github.com/charmbracelet/bubbles/cursor"
	"github.com/charmbracelet/bubbles/textinput"
	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
)

// Min terminal size.
const minW, minH = 80, 24

type screen int

const (
	scrHome screen = iota
	scrSpec
	scrPR
	scrLive
	scrWait
)

// model is the cockpit, built like sbx-burner's TUI: a value model, one
// sub-model per screen, and an embedded terminal for every command it runs
// for you. It keeps no project state of its own: what it shows comes from
// `stip.py status --json`, and what it does is a stip.py command.
type model struct {
	term *embTerm // the embedded terminal, while a command runs

	eng   Engine
	m     *Model
	err   string
	start time.Time
	seed  int64

	w, h  int
	frame int
	scr   screen

	home *homeModel
	spec *specModel
	pr   *prModel
	live *liveModel

	ask  *askModel // a one-line answer, while one is asked
	help bool      // the help box is drawn over the screen

	note   string // the status line: the last command and how it ended
	noteOK bool
	busy   []bgRunMsg // decisions running in the background
	wait   *waitModel // the decision the wait screen shows

	sig      string
	loadedAt time.Time
	loading  bool
}

type tickMsg struct{}
type modelMsg struct {
	m   *Model
	err error
	sig string
}
type cmdDoneMsg struct {
	line string
	err  error
}

func newModel(eng Engine) model {
	now := time.Now()
	return model{eng: eng, start: now, seed: now.UnixNano(), w: 120, h: 40,
		home: &homeModel{}, spec: &specModel{}, pr: &prModel{}, live: newLive()}
}

// The spinner and the logo turn at 80 ms, as in sbx-burner. A replay has no
// clock: it starts no timer, so it never sleeps on one.
func tick() tea.Cmd {
	if replaying {
		return nil
	}
	return tea.Tick(80*time.Millisecond, func(time.Time) tea.Msg { return tickMsg{} })
}

func (m model) Init() tea.Cmd { return tea.Batch(tick(), m.load()) }

func (m model) load() tea.Cmd {
	eng := m.eng
	return func() tea.Msg {
		sig := signature(eng.Root)
		mod, err := eng.Status()
		return modelMsg{mod, err, sig}
	}
}

func (m model) spin() string { return spinFrames[m.frame%len(spinFrames)] }

func (m model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	if nm, cmd, ok := m.updateTerm(msg); ok {
		return nm, cmd
	}
	switch msg := msg.(type) {
	case tea.WindowSizeMsg:
		m.w, m.h = msg.Width, msg.Height
		return m, nil
	case tickMsg:
		m.frame++
		var cmds []tea.Cmd
		// Every second: read the project again if a file of the engine changed.
		if m.frame%12 == 0 && !m.loading && (signature(m.eng.Root) != m.sig || time.Since(m.loadedAt) > 10*time.Second) {
			m.loading = true
			cmds = append(cmds, m.load())
		}
		if m.scr == scrLive && m.frame%25 == 0 {
			cmds = append(cmds, m.live.refresh(m))
		}
		return m, tea.Batch(append(cmds, tick())...)
	case modelMsg:
		m.loading, m.loadedAt = false, time.Now()
		if msg.err != nil {
			m.err = msg.err.Error()
			return m, nil
		}
		m.err, m.m, m.sig = "", msg.m, msg.sig
		m.home.clamp(m.m)
		m.spec.refresh(m.m) // a comment or a revision may have changed the open contract
		return m, nil
	case bgRunMsg:
		m.busy = append(m.busy, msg)
		if !msg.quiet {
			m.wait, m.scr = &waitModel{run: msg, started: time.Now()}, scrWait
		}
		return m, runBg(m.eng.Root, msg)
	case bgDoneMsg:
		var run bgRunMsg
		for i, b := range m.busy {
			if b.line == msg.line {
				run = b
				m.busy = append(m.busy[:i:i], m.busy[i+1:]...)
				break
			}
		}
		ok := msg.err == nil
		m.note, m.noteOK = outcome(msg.out, ok), ok
		if m.note == "" {
			m.note = msg.line + ": done"
			if !ok {
				m.note = msg.line + ": " + msg.err.Error()
			}
		}
		if ok {
			m.note = "✓ " + m.note
		} else {
			m.note = "✗ " + m.note
		}
		if m.scr == scrWait && m.wait != nil && m.wait.run.line == msg.line {
			if ok {
				m.scr, m.wait = m.wait.run.back, nil
			} else {
				m.wait.done, m.wait.reasons = true, reasonLines(msg.out, msg.err)
			}
		} else if !ok && run.quiet && m.scr == run.back && m.ask == nil {
			// a quiet command shows no wait screen, unless it fails
			m.wait, m.scr = &waitModel{run: run, started: time.Now(), done: true, reasons: reasonLines(msg.out, msg.err)}, scrWait
		}
		m.loading = true
		return m, m.load()
	case cmdDoneMsg:
		m.note, m.noteOK = msg.line, msg.err == nil
		if msg.err != nil {
			m.note += ": " + msg.err.Error()
		} else {
			m.note += ": done"
		}
		m.loading = true
		return m, m.load()
	case logMsg:
		m.live.got(msg)
		return m, nil
	case tea.KeyMsg:
		if m.ask != nil {
			return m.updateAsk(msg)
		}
		if m.help { // the help is over the screen: only closing it, or leaving, does something
			switch msg.String() {
			case "ctrl+c":
				return m, tea.Quit
			case "h", "esc", "q":
				m.help = false
			}
			return m, nil
		}
		switch msg.String() {
		case "ctrl+c":
			return m, tea.Quit
		case "q":
			if m.scr == scrHome {
				return m, tea.Quit
			}
			m.scr = scrHome
			return m, nil
		case "ctrl+r":
			m.loading = true
			return m, m.load()
		}
	}
	if m.m == nil {
		return m, nil
	}
	switch m.scr {
	case scrHome:
		return m.updateHome(msg)
	case scrSpec:
		return m.updateSpec(msg)
	case scrPR:
		return m.updatePR(msg)
	case scrLive:
		return m.updateLive(msg)
	case scrWait:
		return m.updateWait(msg)
	}
	return m, nil
}

func (m model) View() string {
	if m.w < minW || m.h < minH {
		return paintBG(sDim.Render("Terminal too small: the cockpit needs 80×24.")+"\n"+sDim.Render("q quit"), m.w)
	}
	if m.term != nil {
		return paintBG(m.term.view(m.w, m.h), m.w)
	}
	var v string
	switch {
	case m.m == nil && m.err != "":
		v = "\n  " + sRed.Render(m.err) + "\n\n" + keyBar(m.w, "quit", "ctrl+r", "retry") + "\n" + m.statusLine()
	case m.m == nil:
		v = "\n  " + sAmber.Render(m.spin()) + sDim.Render(" reading the project…") + "\n" + m.statusLine()
	default:
		switch m.scr {
		case scrHome:
			v = m.viewHome()
		case scrSpec:
			v = m.viewSpec()
		case scrPR:
			v = m.viewPR()
		case scrLive:
			v = m.viewLive()
		case scrWait:
			v = m.viewWait()
		}
	}
	return paintBG(m.withHelp(fit(v, m.w, m.h)), m.w)
}

// ---------- commands run for you ------------------------------------------------

// engineCmd runs a decision (approve, answer, reject, merge) from the
// project root, behind a wait screen that says what the engine is doing.
// Home comes back by itself when it succeeds, with the engine's own words
// in the status line; a failure stays on screen with its reasons. esc leaves
// the wait screen at once, and the decision keeps running.
func (m model) engineCmd(args ...string) tea.Cmd { return m.engineRun(bgRunMsg{}, args...) }

// engineRun is engineCmd with its own words (busy), the screen that comes
// back when it ends (back; Home by default), or no wait screen at all unless
// it fails (quiet: a comment is saved at once).
func (m model) engineRun(o bgRunMsg, args ...string) tea.Cmd {
	o.line = m.eng.Line(args...)
	o.argv = append([]string{m.eng.Python, m.eng.Path}, args...)
	if o.busy == "" {
		o.busy = busyText(args)
	}
	return func() tea.Msg { return o }
}

// bgRunMsg starts a decision in the background; bgDoneMsg is its end.
type bgRunMsg struct {
	line, busy string
	argv       []string
	back       screen // where its end leads
	quiet      bool
}

type bgDoneMsg struct {
	line, out string
	err       error
}

func runBg(root string, o bgRunMsg) tea.Cmd {
	return func() tea.Msg {
		c := exec.Command(o.argv[0], o.argv[1:]...)
		c.Dir = root
		out, err := c.CombinedOutput()
		return bgDoneMsg{line: o.line, out: string(out), err: err}
	}
}

// busyText says what a running decision is doing, for the status line.
func busyText(args []string) string {
	if len(args) < 2 {
		return strings.Join(args, " ")
	}
	switch args[0] {
	case "approve":
		return "approving " + args[1] + ": its tests run, they must fail"
	case "answer":
		return "answering " + args[1]
	case "open":
		return "opening the PR of " + args[1] + " anyway"
	case "reject":
		return "sending " + args[1] + " back"
	case "accept":
		return "merging " + args[1]
	case "try":
		if len(args) > 3 && (args[2] == "--ok" || args[2] == "--failed") {
			return "marking scenario " + args[3] + " of " + args[1] + " " + args[2][2:]
		}
	}
	return args[0] + " " + args[1]
}

// outcome is the engine's last words: its final line on success, every
// line on a failure (the reasons of a refusal).
func outcome(out string, ok bool) string {
	var lines []string
	for _, l := range strings.Split(out, "\n") {
		if l = strings.TrimSpace(l); l != "" {
			lines = append(lines, strings.TrimPrefix(l, "- "))
		}
	}
	if len(lines) == 0 {
		return ""
	}
	if ok {
		return lines[len(lines)-1]
	}
	out = lines[0]
	for _, l := range lines[1:] {
		if strings.HasSuffix(out, ":") {
			out += " " + l
		} else {
			out += " · " + l
		}
	}
	return out
}

// shellCmd runs a program for you in the embedded terminal (a diff, a try,
// the editor) and keeps the panel open until you close it.
func (m model) shellCmd(title, script string, args ...string) tea.Cmd {
	argv := append([]string{"sh", "-c", script, "sh"}, args...)
	return termCmd(title, argv, func(err error) tea.Msg { return cmdDoneMsg{title, err} })
}

// diff shows the spec's diff against where it started.
func (m model) diff(s *Spec) tea.Cmd {
	if s.Worktree == "" || s.BaseCommit == "" {
		return m.say("No worktree for "+s.ID+": nothing to diff.", false)
	}
	return m.shellCmd("diff "+s.ID, `git -C "$1" -c color.ui=never diff --stat --patch "$2" HEAD | less -S`, s.Worktree, s.BaseCommit)
}

// try runs the spec's try kit; the engine records that you tried it.
func (m model) try(s *Spec) tea.Cmd {
	if s.Try.Command == "" {
		return m.say(s.ID+" has no try command in its spec.json.", false)
	}
	return m.shellCmd(m.eng.Line("try", s.ID, "--run"), `cd "$1" && "$2" "$3" try "$4" --run`,
		m.eng.Root, m.eng.Python, m.eng.Path, s.ID)
}

// edit opens a file in $EDITOR, inside the cockpit.
func (m model) edit(path string) tea.Cmd {
	editor := os.Getenv("EDITOR")
	if editor == "" {
		editor = "vi"
	}
	return m.shellCmd("edit "+path, editor+` "$1"`, path)
}

// openPR opens a GitHub PR in the browser, or reads a local PR.md.
func (m model) openPR(s *Spec) tea.Cmd {
	switch {
	case strings.HasPrefix(s.PR, "http"):
		opener := "xdg-open"
		if isMac {
			opener = "open"
		}
		return m.shellCmd("open "+s.PR, opener+` "$1"`, s.PR)
	case s.PR != "":
		return m.shellCmd(s.PR, `cd "$1" && less "$2"`, m.eng.Root, s.PR)
	}
	return m.say("No PR yet for "+s.ID+".", false)
}

// merge accepts a PR: at once when every try scenario is ok (or the spec has
// none), no QA recipe failed and every checked criterion is held, with a reason
// otherwise. One prompt names them all. The engine keeps the reason and enforces the rule.
func (m model) merge(s *Spec) (model, tea.Cmd) {
	if s.Status != "pr" {
		return m, m.say(s.ID+" has no PR to merge (status "+s.Status+").", false)
	}
	var why []string
	if broken := s.Check.toExcuse(); broken != "" {
		why = append(why, broken+".")
	}
	if failed := qaFailed(s.QA); len(failed) > 0 {
		why = append(why, "QA failed: "+strings.Join(failed, ", ")+".")
	}
	n := len(s.Try.list())
	if ok, _ := s.Try.tally(); ok < n {
		why = append(why, fmt.Sprintf("%d of %d try scenarios are ok.", ok, n))
	}
	if len(why) > 0 {
		m.ask = newAsk("reason", s.ID, strings.Join(why, " ")+" Why merge "+s.ID+" anyway? It stays in its history.")
		return m, nil
	}
	return m, m.engineCmd("accept", s.ID)
}

// option is a flag and its free text. A text that starts with a dash is
// joined to the flag, or the engine would read it as another option.
func option(flag, text string) []string {
	if strings.HasPrefix(text, "-") {
		return []string{flag + "=" + text}
	}
	return []string{flag, text}
}

// freeText is a positional free text. One that starts with a dash goes after
// the end-of-options marker, or the engine would read it as an option.
func freeText(text string) []string {
	if strings.HasPrefix(text, "-") {
		return []string{"--", text}
	}
	return []string{text}
}

func (m model) reject(id string) (model, tea.Cmd) {
	m.ask = newAsk("reject", id, "Why send "+id+" back to its contract?")
	return m, nil
}

// say puts a message on the status line.
func (m model) say(text string, ok bool) tea.Cmd {
	return func() tea.Msg { return noteMsg{text, ok} }
}

type noteMsg struct {
	text string
	ok   bool
}

// ---------- the one-line answer ----------------------------------------------------

type askModel struct {
	kind, id, prompt string
	line             int // the line of contract.md a comment is about, or the try scenario a note is about
	input            textinput.Model
}

func newAsk(kind, id, prompt string) *askModel {
	ti := textinput.New()
	ti.Prompt = "› "
	ti.CharLimit = 600
	ti.Focus()
	if replaying {
		ti.Cursor.SetMode(cursor.CursorStatic)
	}
	return &askModel{kind: kind, id: id, prompt: prompt, input: ti}
}

func (m model) updateAsk(msg tea.KeyMsg) (tea.Model, tea.Cmd) {
	switch msg.String() {
	case "esc":
		m.ask = nil
		return m, nil
	case "enter":
		text := strings.TrimSpace(m.ask.input.Value())
		if text == "" {
			return m, nil
		}
		a := m.ask
		m.ask = nil
		switch a.kind {
		case "answer":
			return m, m.engineCmd(append([]string{"answer", a.id}, freeText(text)...)...)
		case "as-is":
			return m, m.engineCmd(append([]string{"answer", a.id, "--as-is"}, freeText(text)...)...)
		case "open":
			return m, m.engineCmd(append([]string{"open", a.id}, freeText(text)...)...)
		case "reject":
			return m, m.engineCmd(append([]string{"reject", a.id}, freeText(text)...)...)
		case "reason":
			return m, m.engineCmd(append([]string{"accept", a.id}, option("--reason", text)...)...)
		case "failed":
			return m, m.engineRun(bgRunMsg{back: scrPR, quiet: true},
				append([]string{"try", a.id, "--failed", itoa(a.line)}, option("--note", text)...)...)
		case "comment":
			return m, m.engineRun(bgRunMsg{back: scrSpec, quiet: true,
				busy: "saving your comment on line " + itoa(a.line) + " of " + a.id},
				append([]string{"comment", a.id, "--line", itoa(a.line)}, freeText(text)...)...)
		}
		return m, nil
	}
	var cmd tea.Cmd
	m.ask.input, cmd = m.ask.input.Update(msg)
	return m, cmd
}

// askBox is drawn above the key bar while an answer is asked.
func (m model) askBox() string {
	if m.ask == nil {
		return ""
	}
	return box(m.w, sAmber.Render(m.ask.prompt)+"\n"+m.ask.input.View()) + "\n" +
		keyBar(m.w, "quit", "enter", "send", "esc", "cancel")
}

// askH is the lines a screen's body leaves to the question: its box, however
// many lines the prompt takes. The key bar under it is there anyway.
func (m model) askH() int { return lipgloss.Height(m.askBox()) - 1 }

// ---------- the status line -----------------------------------------------------

// statusLine: the last command and how it ended on the left; the engine,
// its schema and the base branch on the right.
func (m model) statusLine() string {
	left := ""
	if m.note != "" {
		st := sSoft
		if !m.noteOK {
			st = sAmber
		}
		left = "  " + st.Render(m.note)
	}
	if len(m.busy) > 0 {
		texts := make([]string, len(m.busy))
		for i, b := range m.busy {
			texts[i] = b.busy
		}
		busy := sViolet.Render(m.spin() + " " + strings.Join(texts, " · "))
		if left != "" {
			busy += sDim.Render("  │") + left
		}
		left = "  " + busy
	}
	if m.err != "" && m.m != nil {
		left = "  " + sRed.Render(m.err)
	}
	right := sDim.Render("reading…")
	if m.m != nil {
		parts := []string{"stip " + m.m.Engine, "schema " + itoa(m.m.SchemaVersion), m.m.Base}
		if m.loading {
			parts = append(parts, m.spin()+" reading")
		}
		right = sDim.Render(strings.Join(parts, " │ "))
	}
	return header(m.w-1, left, right)
}

// updateNote applies a noteMsg anywhere.
func (m *model) updateNote(msg tea.Msg) bool {
	if n, ok := msg.(noteMsg); ok {
		m.note, m.noteOK = n.text, n.ok
		return true
	}
	return false
}

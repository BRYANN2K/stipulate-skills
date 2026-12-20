package main

import (
	"fmt"
	"os"
	"regexp"
	"strings"

	"github.com/charmbracelet/bubbles/cursor"
	"github.com/charmbracelet/bubbles/textinput"
	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"
)

// The contract screen has two views of one contract.
//
// The comment view: the contract with a line cursor on the left, how it is
// tested in plain words on the right. c comments the selected line, s sends
// the open comments to the LLM.
//
// The revised view, once the engine reports a revision: the whole contract
// as a diff on the left; the criteria, what the LLM spent and what it did
// with each comment on the right.
//
// The cockpit computes nothing here: comments, the test plan and the diff
// come from `status --json`, and every action is an engine command.

// cline is one line of the left pane: a line of contract.md, or a line the
// revision removed (n is then 0).
type cline struct {
	op   string // "-", "+" or " "
	text string
	n    int // its line in contract.md
}

type specModel struct {
	id      string
	path    string
	readErr string
	sig     string // what the lines were built from
	revised bool   // the engine reports a revision: the lines are its diff
	lines   []cline
	hunks   [][2]int // the changes of a revision: [first, last+1) lines
	cur     int      // the selected line
	spans   [][2]int // the rows of each line, at the last render
	toEnd   bool     // G: show the last row at the next render

	left, right  scroller
	pane         int
	seenL, seenR int // rows seen so far, for "read 35 %"
	readL, readR bool
}

// contractData is what the screen draws for an id, from a spec or a draft.
type contractData struct {
	path     string
	title    string
	inputs   []string
	criteria []Criterion
	comments []Comment
	rev      *Revision
	changed  bool // an approved spec whose contract changed since
}

func (m *Model) contract(id string) contractData {
	var d contractData
	dr := m.draft(id)
	if s := m.spec(id); s != nil {
		d = contractData{s.ContractPath, s.Title, s.Inputs, s.Criteria, s.Comments, s.Revision, s.Status == "changed"}
		if dr != nil { // a spec sent back to its draft: the draft holds the comments
			if len(d.comments) == 0 {
				d.comments = dr.Comments
			}
			if d.rev == nil {
				d.rev = dr.Revision
			}
		}
	} else if dr != nil {
		d = contractData{dr.ContractPath, dr.Title, dr.Inputs, dr.Criteria, dr.Comments, dr.Revision, false}
	}
	return d
}

func openComments(cs []Comment) int {
	n := 0
	for _, c := range cs {
		if c.open() {
			n++
		}
	}
	return n
}

func plural(n int, one, many string) string {
	if n == 1 {
		return "1 " + one
	}
	return itoa(n) + " " + many
}

func (s *specModel) load(m *Model, id string) {
	*s = specModel{id: id}
	s.refresh(m)
}

// refresh reads the contract again. The cursor and what was read are kept
// unless the contract or its revision changed.
func (s *specModel) refresh(m *Model) {
	if s.id == "" || m == nil {
		return
	}
	d := m.contract(s.id)
	s.path, s.readErr = d.path, ""
	raw, err := os.ReadFile(s.path)
	if err != nil {
		s.readErr = "Cannot read " + s.path + ": " + err.Error()
	}
	text := strings.TrimRight(expandTabs(string(raw)), "\n")
	var b strings.Builder
	b.WriteString(text)
	if d.rev != nil {
		fmt.Fprintf(&b, "\x00%v %d", d.rev.N, len(d.rev.Diff))
		for _, l := range d.rev.Diff {
			b.WriteString("\n" + l.Op + l.Text)
		}
	}
	if sig := b.String(); sig != s.sig || s.lines == nil {
		keep := specModel{id: s.id, path: s.path, readErr: s.readErr, sig: sig, pane: s.pane}
		*s = keep
		s.build(text, d.rev)
	}
}

// build makes the lines of the left pane: the revision's diff, or the file.
func (s *specModel) build(text string, rev *Revision) {
	s.lines, s.hunks, s.revised = []cline{}, nil, rev != nil
	if rev != nil && len(rev.Diff) > 0 {
		n := 0
		for _, l := range rev.Diff {
			op := l.Op
			if op != "-" && op != "+" {
				op = " "
			}
			line := cline{op: op, text: expandTabs(l.Text)}
			if op != "-" {
				n++
				line.n = n
			}
			s.lines = append(s.lines, line)
		}
	} else if s.readErr == "" {
		for i, l := range strings.Split(text, "\n") {
			s.lines = append(s.lines, cline{op: " ", text: l, n: i + 1})
		}
	}
	start := -1
	for i, l := range s.lines {
		if l.op != " " && start < 0 {
			start = i
		}
		if l.op == " " && start >= 0 {
			s.hunks = append(s.hunks, [2]int{start, i})
			start = -1
		}
	}
	if start >= 0 {
		s.hunks = append(s.hunks, [2]int{start, len(s.lines)})
	}
	s.cur = s.edge(1)
}

func (s *specModel) selectable(i int) bool {
	return i >= 0 && i < len(s.lines) && strings.TrimSpace(s.lines[i].text) != ""
}

// edge is the first (dir 1) or last (dir -1) line the cursor can sit on.
func (s *specModel) edge(dir int) int {
	i := 0
	if dir < 0 {
		i = len(s.lines) - 1
	}
	for ; i >= 0 && i < len(s.lines); i += dir {
		if s.selectable(i) {
			return i
		}
	}
	return 0
}

// move steps the cursor to the previous or next non-blank line.
func (s *specModel) move(dir int) bool {
	for i := s.cur + dir; i >= 0 && i < len(s.lines); i += dir {
		if s.selectable(i) {
			s.cur = i
			return true
		}
	}
	return false
}

// page moves the cursor by about n rows of the screen.
func (s *specModel) page(n int) {
	row := func() int {
		if s.cur < len(s.spans) {
			return s.spans[s.cur][0]
		}
		return s.cur
	}
	dir, from := 1, row()
	if n < 0 {
		dir, n = -1, -n
	}
	for s.move(dir) {
		if d := row() - from; d >= n || -d >= n {
			break
		}
	}
}

// hunk is the change holding line i, or -1.
func (s *specModel) hunk(i int) int {
	for h, r := range s.hunks {
		if i >= r[0] && i < r[1] {
			return h
		}
	}
	return -1
}

// nextChange puts the cursor on the next change, back to the first after the last.
func (s *specModel) nextChange() bool {
	if len(s.hunks) == 0 {
		return false
	}
	next := s.hunks[0][0]
	for _, r := range s.hunks {
		if r[0] > s.cur {
			next = r[0]
			break
		}
	}
	s.cur = next
	if !s.selectable(s.cur) {
		s.move(1)
	}
	return true
}

func (s *specModel) cursorKey(k string) {
	page := max(1, s.left.inner()-1)
	switch k {
	case "up", "k":
		s.move(-1)
	case "down", "j":
		s.move(1)
	case "pgup", "ctrl+u":
		s.page(-page)
	case "pgdown", "ctrl+d", " ":
		s.page(page)
	case "home", "g":
		s.cur = s.edge(1)
	case "end", "G":
		s.cur, s.toEnd = s.edge(-1), true
	}
}

// approvable: a draft with no open question, or a spec whose contract or citation changed.
func approvable(m *Model, id string) bool {
	if d := m.draft(id); d != nil && m.spec(id) == nil {
		return len(d.Questions) == 0
	}
	s := m.spec(id)
	return s != nil && s.Status == "changed"
}

func newComment(id string, line int) *askModel {
	ti := textinput.New()
	ti.Prompt = "❯ "
	ti.PromptStyle, ti.TextStyle = sAmber, sText
	ti.CharLimit = 600
	ti.Focus()
	if replaying {
		ti.Cursor.SetMode(cursor.CursorStatic)
	}
	return &askModel{kind: "comment", id: id, line: line, input: ti}
}

func (m model) updateSpec(msg tea.Msg) (tea.Model, tea.Cmd) {
	if m.updateNote(msg) {
		return m, nil
	}
	sp := m.spec
	d := m.m.contract(sp.id)
	switch msg := msg.(type) {
	case tea.MouseMsg:
		if sp.pane == 1 {
			sp.right.mouse(msg)
		} else if msg.Action == tea.MouseActionPress {
			switch msg.Button {
			case tea.MouseButtonWheelUp:
				sp.page(-3)
			case tea.MouseButtonWheelDown:
				sp.page(3)
			}
		}
		return m, nil
	case tea.KeyMsg:
		switch k := msg.String(); k {
		case "esc":
			m.scr = scrHome
		case "h":
			m.help = true
		case "tab", "left", "right":
			sp.pane = 1 - sp.pane
		case "c":
			switch {
			case sp.cur >= len(sp.lines):
				return m, m.say("No line to comment in "+sp.id+"'s contract.", false)
			case sp.lines[sp.cur].n == 0:
				return m, m.say("The revision removed this line: comment on a line of the new version.", false)
			}
			sp.pane = 0
			m.ask = newComment(sp.id, sp.lines[sp.cur].n)
		case "s":
			n := openComments(d.comments)
			if n == 0 {
				return m, m.say("No open comment on "+sp.id+": c comments the selected line.", false)
			}
			return m, m.engineRun(bgRunMsg{back: scrSpec,
				busy: "the LLM revises " + sp.id + " from your " + plural(n, "comment", "comments")}, "revise", sp.id)
		case "u":
			if d.rev == nil {
				return m, m.say("Nothing to undo: "+sp.id+" has no revision.", false)
			}
			return m, m.engineRun(bgRunMsg{back: scrSpec, busy: "undoing the revision of " + sp.id}, "revise", sp.id, "--undo")
		case "n":
			if d.rev == nil {
				return m, nil
			}
			sp.pane = 0
			if !sp.nextChange() {
				return m, m.say("The LLM changed nothing in "+sp.id+".", false)
			}
		case "a":
			switch {
			case !approvable(m.m, sp.id):
				return m, m.say("Nothing to approve: "+sp.id+" is not a draft waiting for approval.", false)
			case d.rev != nil && !sp.readL:
				return m, m.say("To approve this version, read the diff to the end: G jumps there.", false)
			case d.rev == nil && (!sp.readL || !sp.readR):
				return m, m.say("To approve, read both to the end: tab switches, G jumps there.", false)
			}
			return m, m.engineCmd("approve", sp.id)
		case "e":
			return m, m.edit(sp.path)
		case "p":
			return m.open(sp.id, "pr")
		default:
			if sp.pane == 0 {
				sp.cursorKey(k)
			} else {
				sp.right.key(k, true)
			}
		}
	}
	return m, nil
}

func (m model) viewSpec() string {
	sp := m.spec
	w := m.w
	d := m.m.contract(sp.id)
	revised := d.rev != nil
	commenting := m.ask != nil && m.ask.kind == "comment"

	bodyH := max(6, m.h-4)
	leftW := w / 2
	rightW := w - leftW
	lw, rw := leftW-5, rightW-5

	// The panes first: drawing them is how the screen learns what was read.
	var ask *askModel
	if commenting {
		ask = m.ask
	}
	l := sp.leftView(sp.leftRows(lw, d.comments, ask), lw, bodyH-4)
	name := func(s string, focused bool) string {
		if focused {
			return sText.Render(s)
		}
		return sDim.Render(s)
	}
	lt := name("CONTRACT", sp.pane == 0)
	var right string
	if revised {
		changes := len(sp.hunks)
		if d.rev.Changes > 0 {
			changes = int(d.rev.Changes)
		}
		lt = spread(lt, sDim.Render(plural(changes, "change", "changes")+" · ")+sSoft.Render("n")+sDim.Render(" next change"), lw)
		r := sp.right.view(revisedRows(d, sp.lines, rw, sp.pane == 1), rw, bodyH-2)
		right = strings.Join(r, "\n")
	} else {
		lt += "  " + sFaint.Render(basename(sp.path))
		tests := map[string]bool{}
		for _, c := range d.criteria {
			for _, t := range c.Tests {
				tests[t] = true
			}
		}
		rt := spread(name("HOW IT IS TESTED", sp.pane == 1), sDim.Render(plural(len(d.criteria), "criterion", "criteria")+
			" · "+plural(len(tests), "test", "tests")), rw)
		r := sp.right.view(testRows(d.criteria, rw), rw, bodyH-4)
		sp.seenR = max(sp.seenR, min(sp.right.total, sp.right.offset+sp.right.inner()))
		sp.readR = sp.readR || sp.right.offset >= sp.right.maxOffset()
		right = rt + "\n\n" + strings.Join(r, "\n")
	}

	// The crumb: where you are on the left, what is left to do on the right.
	status, word := sBlue.Render("draft"), "contract"
	if s := m.m.spec(sp.id); s != nil {
		_, status = statusMark(m, s)
	}
	can := approvable(m.m, sp.id)
	if can {
		word = "approve?"
	}
	open := openComments(d.comments)
	dot := sDim.Render(" · ")
	var facts []string
	if revised {
		word = "revised"
		applied := 0
		for _, c := range d.comments {
			if c.State == "applied" {
				applied++
			}
		}
		facts = append(facts, sViolet.Render("revised by the LLM"), sDim.Render(plural(applied, "comment", "comments")+" applied"))
		if open > 0 {
			facts = append(facts, sAmber.Render(plural(open, "comment", "comments"))+dot+sendHint(open))
		}
		switch {
		case can && sp.readL:
			facts = append(facts, sSoft.Render("a")+sDim.Render(" approve this version"))
		case can:
			facts = append(facts, sAmber.Render("read to the end to approve"))
		}
	} else {
		read := fmt.Sprintf("read %d %%", sp.readPct())
		switch {
		case !can:
			facts = append(facts, sDim.Render(read))
		case sp.readL && sp.readR:
			facts = append(facts, sViolet.Render("read to the end")+dot+sSoft.Render("a")+sDim.Render(" approves"))
		default:
			facts = append(facts, sAmber.Render(read))
		}
		if open > 0 {
			facts = append(facts, sAmber.Render(plural(open, "comment", "comments")), sendHint(open))
		} else {
			facts = append(facts, sSoft.Render("c")+sDim.Render(" comments the selected line"))
		}
	}

	var b strings.Builder
	b.WriteString(header(w, crumb("stip", sp.id, word)+"  "+status+sDim.Render("  ·  "+d.title), strings.Join(facts, dot)) + "\n")
	cites := sDim.Render("  cites  none")
	if len(d.inputs) > 0 {
		cites = sDim.Render("  cites  ") + sText.Render(strings.Join(d.inputs, "  ·  "))
	}
	b.WriteString(cites + "\n")
	b.WriteString(lipgloss.JoinHorizontal(lipgloss.Top,
		col(leftW, bodyH, lt+"\n\n"+strings.Join(l, "\n"), "left"),
		col(rightW, bodyH, right, "right")) + "\n")
	switch {
	case commenting:
		b.WriteString(keyBar(w, "back", "enter", "save the comment", "esc", "cancel") + "\n")
	case revised:
		keys := []string{"↑↓", "line", "n", "next change", "a", "approve this version", "c", "comment again"}
		if open > 0 {
			keys = append(keys, "s", "send to the LLM")
		}
		b.WriteString(keyBar(w, "back", append(keys, "u", "undo", "e", "edit", "esc", "back", "h", "help")...) + "\n")
	default:
		b.WriteString(keyBar(w, "back", "↑↓", "line", "c", "comment", "s", "send to the LLM", "tab", "contract ↔ tests",
			"a", "approve", "e", "edit", "esc", "back", "h", "help") + "\n")
	}
	b.WriteString(m.statusLine())
	return b.String()
}

func sendHint(open int) string {
	them := "them"
	if open == 1 {
		them = "it"
	}
	return sSoft.Render("s") + sDim.Render(" sends "+them+" to the LLM")
}

// readPct is the share of both panes seen so far.
func (s *specModel) readPct() int {
	total := s.left.total + s.right.total
	if total == 0 || (s.readL && s.readR) {
		return 100
	}
	return min(99, (s.seenL+s.seenR)*100/total)
}

// spread puts left and right at both ends of a line of w cells.
func spread(left, right string, w int) string {
	pad := w - lipgloss.Width(left) - lipgloss.Width(right)
	if pad < 2 {
		return left + "  " + right
	}
	return left + strings.Repeat(" ", pad) + right
}

// ---------- the left pane: the contract, line by line ---------------------------------

// leftRows draws every line of the contract, each wrapped to w, with its
// open comments under it and the input under the selected line while a
// comment is typed. It records the rows of each line in spans.
func (s *specModel) leftRows(w int, comments []Comment, ask *askModel) []string {
	if s.readErr != "" && len(s.lines) == 0 {
		s.spans = nil
		var rows []string
		for _, l := range wrap(s.readErr, w) {
			rows = append(rows, sRed.Render(l))
		}
		return rows
	}
	gutter := 0
	if s.revised {
		gutter = 2
	}
	maxN := 0
	for _, l := range s.lines {
		maxN = max(maxN, l.n)
	}
	under := map[int][]Comment{}
	for _, c := range comments {
		if c.open() && maxN > 0 {
			n := min(max(1, int(c.Line)), maxN)
			under[n] = append(under[n], c)
		}
	}
	var rows []string
	if s.revised && len(s.hunks) == 0 {
		for _, l := range wrap("The LLM changed nothing: see its reasons under your comments.", w) {
			rows = append(rows, sAmber.Render(l))
		}
		rows = append(rows, "")
	}
	s.spans = make([][2]int, len(s.lines))
	curHunk := s.hunk(s.cur)
	indent := strings.Repeat(" ", gutter+2)
	for i, l := range s.lines {
		start := len(rows)
		selected := i == s.cur || (curHunk >= 0 && s.hunk(i) == curHunk)
		for j, r := range contractLine(l.text, w-gutter, l.op) {
			if gutter > 0 {
				lead := "  "
				if j == 0 && l.op == "-" {
					lead = sRed.Render("− ")
				} else if j == 0 && l.op == "+" {
					lead = sGreen.Render("+ ")
				}
				r = lead + r
			}
			if selected && s.selectable(i) {
				r = selRow(r, w)
			}
			rows = append(rows, r)
		}
		for _, c := range under[l.n] {
			if l.n == 0 {
				break
			}
			for j, t := range wrap(c.Text, w-len(indent)-6) {
				lead := sAmber.Render("◆ you ")
				if j > 0 {
					lead = "      "
				}
				rows = append(rows, indent+lead+sText.Render(t))
			}
		}
		if ask != nil && i == s.cur {
			ask.input.Width = max(8, w-len(indent)-4)
			rows = append(rows, indent+ask.input.View(),
				indent+"  "+sDim.Render("comment on this line · enter saves · esc cancels"))
		}
		s.spans[i] = [2]int{start, len(rows)}
	}
	return rows
}

// leftView shows h rows around the cursor: the selected line, its change
// when it has one, its comments and its input always stay on screen.
func (s *specModel) leftView(rows []string, w, h int) []string {
	sc := &s.left
	sc.total, sc.height, sc.follow = len(rows), max(1, h), false
	in := sc.inner()
	if s.cur < len(s.spans) {
		a, b := s.spans[s.cur][0], s.spans[s.cur][1]
		if hk := s.hunk(s.cur); hk >= 0 { // the whole change, when it fits
			if ha, hb := s.spans[s.hunks[hk][0]][0], s.spans[s.hunks[hk][1]-1][1]; hb-ha <= in {
				a, b = ha, hb
			}
		}
		if s.cur == s.edge(1) {
			a = 0
		}
		if s.cur == s.edge(-1) {
			b = len(rows)
		}
		if b-sc.offset > in {
			sc.offset = b - in
		}
		if a < sc.offset {
			sc.offset = a
		}
	}
	if s.toEnd {
		sc.offset, s.toEnd = sc.maxOffset(), false
	}
	view := sc.view(rows, w, h)
	s.seenL = max(s.seenL, min(sc.total, sc.offset+in))
	s.readL = s.readL || sc.offset >= sc.maxOffset()
	if rest := sc.total - sc.offset - in; rest > 0 && len(s.hunks) > 0 {
		unchanged := true
		for i, l := range s.lines {
			if l.op != " " && s.spans[i][1] > sc.offset+in {
				unchanged = false
			}
		}
		if unchanged {
			view[len(view)-1] = sDim.Render(fmt.Sprintf("  ↓ %d more lines, unchanged", rest))
		}
	}
	return view
}

// contractLine draws one line of contract.md, wrapped to w: a heading
// without its #, a bullet with its own "- " (a diff shows the file's
// characters), **bold** and `code` as the agents write them. A removed line
// is red, an added one green, the rest soft.
func contractLine(text string, w int, op string) []string {
	base, mark := sSoft, sDim
	switch op {
	case "-":
		base, mark = sRed, sRed
	case "+":
		base, mark = sGreen, sGreen
	}
	lead := ""
	if m := mdBullet.FindStringSubmatch(text); m != nil {
		lead = m[1] + text[len(m[1]):len(m[1])+1] + " "
		text = text[len(m[0]):]
	} else if h := mdHeading.FindString(text); h != "" && op == " " {
		base = sViolet
		if strings.Count(h, "#") == 1 {
			base = sText
		}
	}
	rows := renderMarkdown(text, max(10, w-len(lead)), base)
	for i := range rows {
		if i == 0 {
			rows[i] = mark.Render(lead) + rows[i]
		} else {
			rows[i] = strings.Repeat(" ", len(lead)) + rows[i]
		}
	}
	return rows
}

// selRow gives a drawn row the selection background over w cells, kept
// through the colours the row already has.
func selRow(row string, w int) string {
	if pad := w - lipgloss.Width(row); pad > 0 {
		row += strings.Repeat(" ", pad)
	}
	if !colorOn {
		return row
	}
	const bg = "\x1b[48;2;36;36;36m"
	return bg + resetRE.ReplaceAllStringFunc(row, func(m string) string { return m + bg }) + "\x1b[0m"
}

// ---------- the right pane -------------------------------------------------------------

// testRows is HOW IT IS TESTED: each criterion's id and title, its numbered
// steps, then each expected result after "→".
func testRows(criteria []Criterion, w int) []string {
	if len(criteria) == 0 {
		return []string{sDim.Render("no acceptance criterion yet")}
	}
	var rows []string
	for i, c := range criteria {
		if i > 0 {
			rows = append(rows, "")
		}
		idW := max(6, lipgloss.Width(c.ID)+2)
		for j, l := range wrap(c.name(), w-idW) {
			id := ""
			if j == 0 {
				id = c.ID
			}
			rows = append(rows, sSoft.Render(padRight(id, idW))+sBold.Render(l))
		}
		rows = append(rows, planRows(c, w-idW, strings.Repeat(" ", idW), sSoft, sDim, sViolet)...)
	}
	return rows
}

// planRows are a criterion's steps and expected results, behind a lead.
func planRows(c Criterion, w int, lead string, text, num, arrow lipgloss.Style) []string {
	var rows []string
	item := func(mark string, body string) {
		for j, l := range wrap(body, w-3) {
			m := "   "
			if j == 0 {
				m = mark
			}
			rows = append(rows, lead+m+text.Render(l))
		}
	}
	if len(c.Steps) == 0 {
		rows = append(rows, lead+sAmber.Render("no steps written"))
	}
	for i, st := range c.Steps {
		item(num.Render(padRight(itoa(i+1), 3)), st)
	}
	for _, e := range c.Expect {
		item(arrow.Render("→  "), e)
	}
	return rows
}

var criterionLine = regexp.MustCompile(`^\s*(?:[-*+]\s+)?\**([A-Za-z]+-\d+)\**\s*:`)

// revisedRows is the right pane of the revised view: ACCEPTANCE CRITERIA,
// THE LLM and YOUR COMMENTS.
func revisedRows(d contractData, lines []cline, w int, focused bool) []string {
	added := map[string]bool{} // the criteria whose line the revision added or rewrote
	for _, l := range lines {
		if m := criterionLine.FindStringSubmatch(l.text); m != nil && l.op == "+" {
			added[m[1]] = true
		}
	}
	fresh := 0
	for _, c := range d.criteria {
		if added[c.ID] {
			fresh++
		}
	}
	title := sDim
	if focused {
		title = sText
	}
	var rows []string
	add := func(l ...string) { rows = append(rows, l...) }

	count := sDim.Render(plural(len(d.criteria), "criterion", "criteria"))
	if fresh > 0 {
		count += sDim.Render(" · ") + sGreen.Render(itoa(fresh)+" new")
	}
	add(spread(title.Render("ACCEPTANCE CRITERIA"), count, w), "")
	idW := 6
	for _, c := range d.criteria {
		idW = max(idW, lipgloss.Width(c.ID)+2)
	}
	for _, c := range d.criteria {
		if !added[c.ID] {
			add("  " + sDim.Render(padRight(c.ID, idW)) + sSoft.Render(truncate(c.name(), w-2-idW)))
			continue
		}
		plus := sGreen.Render("+ ")
		for j, l := range wrap(c.name(), w-2-idW) {
			id := ""
			if j == 0 {
				id = c.ID
			}
			add(plus + sGreen.Render(padRight(id, idW)+l))
		}
		lead := plus + strings.Repeat(" ", idW)
		add(planRows(c, w-2-idW, lead, sGreen, sGreen, sGreen)...)
		for _, t := range c.Tests {
			add(lead + sGreen.Render(truncate(t, w-2-idW)))
		}
		if len(c.Tests) > 0 {
			add(lead + sDim.Render("fails today, as it must"))
		} else {
			add(lead + sAmber.Render("no test names it yet"))
		}
	}

	const keyW = 10
	blank := strings.Repeat(" ", keyW)
	rev := d.rev
	parts := []string{sText.Render("stip-define")}
	if rev.N > 0 {
		parts = append(parts, sDim.Render(plural(int(rev.N), "run", "runs")))
	}
	parts = append(parts, sSoft.Render(fmt.Sprintf("$%.2f", rev.Cost)))
	if rev.Seconds >= 59.5 {
		parts = append(parts, sDim.Render(minutes(rev.Seconds)))
	} else if rev.Seconds > 0 {
		parts = append(parts, sDim.Render(fmt.Sprintf("%d s", int(rev.Seconds+0.5))))
	}
	add("", title.Render(padRight("THE LLM", keyW))+strings.Join(parts, sDim.Render(" · ")))
	if rev.Tokens != nil {
		add(blank + tokenLine(*rev.Tokens, " · "))
	}
	if d.changed {
		for _, l := range wrap("the previous approval no longer holds", w-keyW) {
			add(blank + sAmber.Render(l))
		}
	}

	applied := 0
	for _, c := range d.comments {
		if c.State == "applied" {
			applied++
		}
	}
	add("", spread(title.Render("YOUR COMMENTS"), sViolet.Render(itoa(applied)+" applied"), w))
	if len(d.comments) == 0 {
		add("", sDim.Render("none"))
	}
	for _, c := range d.comments {
		sign, outcome, st := sGreen.Render("✓"), c.Outcome, sDim
		switch {
		case c.open():
			sign, outcome = sAmber.Render("◆"), "not sent yet: s sends it to the LLM"
		case c.State != "applied":
			sign, st = sRed.Render("✗"), sAmber
			if outcome == "" {
				outcome = "not applied"
			}
		}
		where := "line " + itoa(int(c.Line))
		if c.Section != "" {
			where = c.Section + ", " + where
		}
		add("", sign+" "+sDim.Render(truncate(where, w-2)))
		for _, l := range wrap("“"+c.Text+"”", w-2) {
			add("  " + sText.Render(l))
		}
		for j, l := range wrap(outcome, w-4) {
			lead := "    "
			if j == 0 {
				lead = "  " + st.Render("→ ")
			}
			add(lead + st.Render(l))
		}
	}
	return rows
}

// ---------- the help --------------------------------------------------------------------

// contractHelp is the help of the contract screen, for the view it shows.
func contractHelp(revised bool) []string {
	title := func(s string) string { return sBold.Render(s) }
	row := func(k, v string) string { return "  " + sSoft.Render(padRight(k, 12)) + sDim.Render(v) }
	if revised {
		return []string{
			title("Help") + sDim.Render(" · the revised contract: what the LLM changed"),
			"",
			title("The diff"),
			row("CONTRACT", "the whole contract. − in red is a line the LLM removed,"),
			row("", "+ in green a line it wrote; the rest did not change."),
			row("", "The change under the cursor is highlighted."),
			"",
			title("The right column"),
			row("CRITERIA", "one line per criterion. + marks one the LLM added or"),
			row("", "rewrote, with its steps, its results and its test."),
			row("THE LLM", "what the revision cost: runs, $, time, tokens."),
			row("COMMENTS", "✓ applied, with what the LLM did; ✗ not applied, with"),
			row("", "its reason; ◆ a new comment, not sent yet."),
			"",
			title("Keys"),
			row("↑↓", "the previous or next line · pgup pgdn by page"),
			row("n", "the next change"),
			row("G", "the end of the diff: a approves only once it was read"),
			row("a", "approve this version: stip.py approve <id>"),
			row("c", "comment the selected line again, then s sends it"),
			row("u", "undo the revision: stip.py revise <id> --undo"),
			row("tab", "the right column, to scroll it"),
			row("e", "open contract.md in your editor"),
			row("h esc", "close this help") + sDim.Render("  ·  ") + sSoft.Render("q") + sDim.Render(" back to the home"),
		}
	}
	return []string{
		title("Help") + sDim.Render(" · the contract: read it, comment it, approve it"),
		"",
		title("The screen"),
		row("CONTRACT", "the draft, line by line. Your comments show under"),
		row("", "their line as ◆ you."),
		row("HOW IT IS", "each criterion in plain words: its numbered steps,"),
		row("TESTED", "then each expected result after →."),
		row("read 35 %", "how much of both you have seen. a approves at 100 %."),
		"",
		title("Comment, then send"),
		row("c", "comment the selected line; enter saves, esc cancels."),
		row("", "It runs stip.py comment <id> --line <n> \"<text>\"."),
		row("s", "send the open comments to the LLM: stip.py revise <id>."),
		row("", "It rewrites the draft; the screen then shows its diff."),
		"",
		title("Keys"),
		row("↑↓", "the previous or next line · pgup pgdn by page"),
		row("g G", "the first line · the last line"),
		row("tab", "contract ↔ tests: ↑↓ then scroll the tests"),
		row("a", "approve, once both were read to the end"),
		row("e p", "open contract.md in your editor · the spec's PR"),
		row("h esc", "close this help") + sDim.Render("  ·  ") + sSoft.Render("q") + sDim.Render(" back to the home"),
	}
}

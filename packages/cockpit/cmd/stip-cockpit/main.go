// Command stip-cockpit is the tech lead's view of a Stip 3 project: what
// needs you, every spec, a contract beside its tests, a PR with its evidence,
// and an agent's live log.
//
// It is optional. It reads `stip.py status --json` and acts only through the
// engine's own commands, so whatever it does can be done in a terminal.
package main

import (
	"flag"
	"fmt"
	"os"
	"path/filepath"

	tea "github.com/charmbracelet/bubbletea"
)

var version = "0.1.0-dev"

func main() {
	rootFlag := flag.String("root", "", "the project (default: the nearest folder above with .stip/config.json)")
	engineFlag := flag.String("engine", "", "the engine to run (default: <root>/.stip/stip.py)")
	python := flag.String("python", "python3", "the Python interpreter")
	once := flag.Bool("once", false, "print one frame of the home screen and exit")
	width := flag.Int("width", 120, "the width of the --once frame")
	showVersion := flag.Bool("version", false, "print the version")
	flag.Parse()
	if *showVersion {
		fmt.Println("stip-cockpit", version)
		return
	}
	root, err := findRoot(*rootFlag)
	if err != nil {
		fail(err)
	}
	enginePath := *engineFlag
	if enginePath == "" {
		enginePath = filepath.Join(root, ".stip", "stip.py")
	}
	if abs, err := filepath.Abs(enginePath); err == nil {
		enginePath = abs
	}
	eng := Engine{Python: *python, Path: enginePath, Root: root}
	info, _ := os.Stdout.Stat()
	setupColor(info != nil && info.Mode()&os.ModeCharDevice != 0)
	a := newApp(eng)
	if *once {
		m, err := eng.Status()
		if err != nil {
			fail(err)
		}
		a.m, a.w, a.h = m, *width, 40
		fmt.Println(a.View())
		return
	}
	if _, err := tea.NewProgram(a, tea.WithAltScreen(), tea.WithMouseCellMotion()).Run(); err != nil {
		fail(err)
	}
}

func fail(err error) {
	fmt.Fprintln(os.Stderr, "stip-cockpit:", err)
	os.Exit(1)
}

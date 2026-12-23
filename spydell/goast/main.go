// Read only the supplied bytes. No loading, type checking or execution of the project.
package main

import (
	"encoding/json"
	"go/ast"
	"go/parser"
	"go/token"
	"os"
	"strings"
)

type input struct{ Code, Test, Name string }
type decl struct {
	Symbol      string
	First, Last int
	WholeLines  bool
}

func ident(expr ast.Expr) string {
	switch e := expr.(type) {
	case *ast.Ident:
		return e.Name
	case *ast.SelectorExpr:
		return e.Sel.Name
	case *ast.StarExpr:
		return ident(e.X)
	case *ast.IndexExpr:
		return ident(e.X)
	case *ast.IndexListExpr:
		return ident(e.X)
	case *ast.ParenExpr:
		return ident(e.X)
	}
	return ""
}

func calls(node ast.Node, names map[string]bool) {
	if node == nil {
		return
	}
	ast.Inspect(node, func(n ast.Node) bool {
		if c, ok := n.(*ast.CallExpr); ok {
			names[ident(c.Fun)] = true
		}
		return true
	})
}

func main() {
	var in input
	if json.NewDecoder(os.Stdin).Decode(&in) != nil {
		os.Exit(1)
	}
	fs := token.NewFileSet()
	parse := func(s string) *ast.File {
		file, err := parser.ParseFile(fs, "", s, parser.SkipObjectResolution)
		if err != nil {
			os.Exit(1)
		}
		return file
	}
	defs := []decl{}
	for _, d := range parse(in.Code).Decls {
		f, ok := d.(*ast.FuncDecl)
		if !ok || f.Body == nil {
			continue
		}
		name := f.Name.Name
		if f.Recv != nil {
			name = ident(f.Recv.List[0].Type) + "." + name
		}
		start := fs.PositionFor(f.Pos(), false)
		end := fs.PositionFor(f.End(), false)
		// Physical byte offsets ignore //line directives and preserve UTF-8 boundaries.
		prefix := in.Code[start.Offset-start.Column+1 : start.Offset]
		suffix, _, _ := strings.Cut(in.Code[end.Offset:], "\n")
		whole := strings.TrimSpace(prefix) == "" && strings.TrimSpace(suffix) == ""
		defs = append(defs, decl{name, start.Line, end.Line, whole})
	}
	all, conditions := map[string]bool{}, map[string]bool{}
	if in.Name != "" {
		found := 0
		for _, d := range parse(in.Test).Decls {
			f, ok := d.(*ast.FuncDecl)
			if !ok || f.Recv != nil || f.Name.Name != in.Name || f.Body == nil {
				continue
			}
			found++
			calls(f.Body, all)
			ast.Inspect(f.Body, func(n ast.Node) bool {
				if s, ok := n.(*ast.IfStmt); ok {
					calls(s.Init, conditions)
					calls(s.Cond, conditions)
				}
				return true
			})
		}
		if found != 1 {
			os.Exit(1)
		}
	}
	json.NewEncoder(os.Stdout).Encode(map[string]any{"defs": defs, "calls": all, "conditions": conditions})
}

"""Replace only filesystem operations in the browser build."""
from pathlib import Path

def edit(filename, old, new):
    path = Path(filename)
    source = path.read_text()
    if source.count(old) != 1:
        raise SystemExit(f"Browser adapter no longer matches {filename}: {old}")
    path.write_text(source.replace(old, new))

edit("trinket.go", "os.ReadFile(path)", "browser_read(path)")
edit("evaluator.go", '"path/filepath"\n', '')
edit("evaluator.go", """if root.source != "" && !filepath.IsAbs(path) {
		path = filepath.Join(filepath.Dir(root.source), path)
	}
	path, err := filepath.Abs(path)
	if err != nil {
		return nil, normal, err
	}
	path, err = filepath.EvalSymlinks(path)""", "path, err := browser_resolve(root.source, path)")

edit("functions.go", '"path/filepath"\n', '')
edit("functions.go", '"os"\n', '')
edit("functions.go", """absolute, err := filepath.Abs(path)
			if err != nil {
				return nil, err
			}
			return filepath.EvalSymlinks(absolute)""", """_, err := browser_read(path)
			return path, err""")
for operation, replacement in [
    ("os.ReadFile(path)", "browser_read(path)"),
    ("os.WriteFile(path, []byte(text), 0666)", "browser_write(path, []byte(text))"),
    ("os.WriteFile(path, append(text, '\\n'), 0666)", "browser_write(path, append(text, '\\n'))"),
]:
    path = Path("functions.go")
    source = path.read_text()
    if operation not in source:
        raise SystemExit(f"Browser adapter missing {operation}")
    path.write_text(source.replace(operation, replacement))

edit("functions.go", "return builtin_function(names, operation.run), nil", """return &function{parameters: names, builtin: func(scope *environment, args []any) (any, flow, error) {
		switch name {
		case "io.resolve", "io.read", "io.readJSON", "io.write", "io.writeJSON":
			filename, ok := args[0].(string)
			if !ok {
				return nil, normal, fmt.Errorf("%s expects a string path", name)
			}
			for scope.parent != nil {
				scope = scope.parent
			}
			path, err := browser_resolve(scope.source, filename)
			if err != nil {
				return nil, normal, err
			}
			args[0] = path
		}
		value, err := operation.run(args)
		return value, normal, err
	}}, nil""")

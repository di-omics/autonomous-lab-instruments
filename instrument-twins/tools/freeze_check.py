"""Freeze check: prove that the frozen parts of every task did not change.

    python3 -I tools/freeze_check.py 9e23bbe --heldout be17ce7

The first commit holds the scripted policies and the ordinary scenario generators (envs/K.py);
the --heldout commit holds the held-out scenario generators (heldout/K.py). For every envs/K.py
the file at the first commit (git show, read only) is compared with the working file by syntax
tree, definition by definition (ast.dump: comments, blank lines and line numbers do not count).

Protected, per envs/K.py:
  a  everything reachable from make_policies: the method itself, the env class header (its bases),
     and every function, class, constant and import of the module that it references,
     transitively; self.X inside a protected method of the env class protects that member too
  b  the ordinary family generators: the "ordinary" entry of the env class attribute families,
     the functions it names, and everything of the module they reference, transitively
Protected, per heldout/K.py (with --heldout):
  h  FAMILIES, the generators it names and everything of the module they reference, transitively;
     a name imported from envs/X.py is followed into that file (at the --heldout commit)

Every other definition (judge methods, task text, MOTIVATION, metadata) may change; the names of
those that did are printed. An overlap is a protected definition that judge or text code also
uses, or a judge hook a policy reaches: it stays protected, so a judge change cannot hide a
policy change; it is listed so that the judge author copies it instead of editing it.
Imports from core, twins, drivers and the standard library are protected as import bindings only
(the import line); their targets are outside the freeze and are not followed.

Exit 0: every protected definition is identical. Exit 1: one changed, disappeared or was added.
Exit 2: the check could not run (bad arguments, a commit or file git cannot show, a syntax error).
Read-only: the only git commands used are rev-parse, ls-tree and show.

SYNTHETIC repository. Hardware validation: pending.
"""

import argparse
import ast
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# env class members that judge or describe an episode; a policy that reaches one is an overlap
JUDGE_MEMBERS = (
    "success", "report_problems", "harmful", "hold_justified", "final_harm", "report_harm",
    "_final_harm", "task_text", "step", "_end", "_end_report", "_end_hold", "report_number_problems",
    "numeric_report_fields",
)
FOLLOW_PACKAGES = ("envs",)   # imports followed into the file (the frozen package)
MODULE_DOC = "(module docstring)"
OTHER_STMTS = "(other top-level statements)"
HEADER = "(class header)"


class CheckError(Exception):
    """The check cannot run (exit 2)."""


# ---------------------------------------------------------------- git, read only

def git(*args):
    try:
        out = subprocess.run(["git", "-C", ROOT] + list(args), stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, check=False)
    except OSError as err:
        raise CheckError("git is not available: %s" % err)
    if out.returncode != 0:
        raise CheckError("git %s failed: %s" % (" ".join(args), out.stderr.decode("utf-8", "replace").strip()))
    return out.stdout.decode("utf-8")


def resolve(commit):
    return git("rev-parse", "--verify", "--quiet", "%s^{commit}" % commit).strip()


def keys_at(commit, folder):
    names = git("ls-tree", "--name-only", commit, folder + "/").split()
    return sorted(os.path.basename(n)[:-3] for n in names
                  if n.endswith(".py") and not os.path.basename(n).startswith("_"))


def source_at(commit, path):
    return git("show", "%s:%s" % (commit, path))


def working_keys(folder):
    path = os.path.join(ROOT, folder)
    if not os.path.isdir(path):
        return []
    return sorted(f[:-3] for f in os.listdir(path) if f.endswith(".py") and not f.startswith("_"))


def working_source(path):
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        return None
    with open(full, encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------- names a piece of code reads

def _target_names(node, out):
    """Names a store target binds (or, for x[i] = and x.a =, mutates)."""
    if isinstance(node, ast.Name):
        out.add(node.id)
    elif isinstance(node, (ast.Tuple, ast.List)):
        for elt in node.elts:
            _target_names(elt, out)
    elif isinstance(node, ast.Starred):
        _target_names(node.value, out)
    elif isinstance(node, (ast.Subscript, ast.Attribute)):
        base = node.value
        while isinstance(base, (ast.Subscript, ast.Attribute)):
            base = base.value
        if isinstance(base, ast.Name):
            out.add(base.id)


def _scope_locals(body, args=None):
    """Names local to a function scope: parameters and names bound in its body (not inside
    nested functions, classes or comprehensions, whose own names are theirs), minus globals."""
    local, glob = set(), set()
    if args is not None:
        for a in args.posonlyargs + args.args + args.kwonlyargs:
            local.add(a.arg)
        for a in (args.vararg, args.kwarg):
            if a is not None:
                local.add(a.arg)

    def visit(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            local.add(node.name)
            return
        if isinstance(node, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            return
        if isinstance(node, ast.Global):
            glob.update(node.names)
            return
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            local.add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                local.add((alias.asname or alias.name).split(".")[0])
        elif isinstance(node, ast.ExceptHandler) and node.name:
            local.add(node.name)
        elif hasattr(ast, "NamedExpr") and isinstance(node, ast.NamedExpr):
            _target_names(node.target, local)
        for child in ast.iter_child_nodes(node):
            visit(child)

    for stmt in body:
        visit(stmt)
    return local - glob


class _Reads:
    """Free (global) names a node reads, and attributes read on given receiver names."""

    def __init__(self, receivers=()):
        self.free = set()
        self.receivers = set(receivers)   # e.g. {"self", "OpticalReferenceEnv"}
        self.attrs = set()

    def node(self, node, bound):
        if node is None:
            return
        if isinstance(node, list):
            for n in node:
                self.node(n, bound)
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            self.function(node, bound)
            return
        if isinstance(node, ast.ClassDef):
            self.klass(node, bound)
            return
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            local = set()
            for gen in node.generators:
                _target_names(gen.target, local)
            inner = bound | local
            for gen in node.generators:
                self.node(gen.iter, inner)
                self.node(gen.ifs, inner)
            for field in ("elt", "key", "value"):
                self.node(getattr(node, field, None), inner)
            return
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Load) and node.id not in bound:
                self.free.add(node.id)
            return
        if isinstance(node, ast.Attribute):
            base = node.value
            if isinstance(base, ast.Name) and base.id in self.receivers:
                self.attrs.add(node.attr)
            elif (isinstance(base, ast.Call) and isinstance(base.func, ast.Name) and base.func.id == "type"
                  and len(base.args) == 1 and isinstance(base.args[0], ast.Name)
                  and base.args[0].id in self.receivers):
                self.attrs.add(node.attr)
        for child in ast.iter_child_nodes(node):
            self.node(child, bound)

    def function(self, node, bound):
        args = node.args
        self.node(args.defaults + [d for d in args.kw_defaults if d is not None], bound)
        for a in args.posonlyargs + args.args + args.kwonlyargs + [args.vararg, args.kwarg]:
            if a is not None:
                self.node(a.annotation, bound)
        if isinstance(node, ast.Lambda):
            self.node(node.body, bound | _scope_locals([ast.Expr(node.body)], args))
            return
        self.node(node.decorator_list, bound)
        self.node(node.returns, bound)
        self.node(node.body, bound | _scope_locals(node.body, args))

    def klass(self, node, bound):
        self.node(node.bases + [k.value for k in node.keywords] + node.decorator_list, bound)
        class_bound = bound | _scope_locals(node.body)
        for stmt in node.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # a method's body does not see the class scope; its defaults and decorators do
                args = stmt.args
                self.node(stmt.decorator_list + args.defaults
                          + [d for d in args.kw_defaults if d is not None], class_bound)
                self.node(stmt.body, bound | _scope_locals(stmt.body, args))
            else:
                self.node(stmt, class_bound)


def reads(nodes, receivers=()):
    r = _Reads(receivers)
    for n in nodes:
        r.node(n, set())
    return r.free, r.attrs


# ---------------------------------------------------------------- 1 module as definitions

class Module:
    """The top-level definitions of 1 file, and the members of its env classes.

    defs     {key: [ast node, ...]} for module names; an env class is split into members
             "Cls.member" and "Cls.(class header)"
    imports  {name: (module, original name, level)} for names bound by an import
    """

    def __init__(self, source, path):
        self.path = path
        try:
            self.tree = ast.parse(source, path)
        except SyntaxError as err:
            raise CheckError("%s does not parse: %s" % (path, err))
        self.defs = {}
        self.imports = {}
        self.env_classes = {}   # {class name: {member: [nodes]}}
        for i, stmt in enumerate(self.tree.body):
            self._top(i, stmt)

    def _add(self, key, node):
        self.defs.setdefault(key, []).append(node)

    def _top(self, i, stmt):
        if isinstance(stmt, ast.ClassDef) and any(
                isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) and s.name == "make_policies"
                for s in stmt.body):
            self._env_class(stmt)
            return
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            self._add(stmt.name, stmt)
            return
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            for alias in stmt.names:
                name = (alias.asname or alias.name).split(".")[0]
                if isinstance(stmt, ast.ImportFrom):
                    one = ast.ImportFrom(module=stmt.module, names=[alias], level=stmt.level)
                    self.imports[name] = (stmt.module or "", alias.name, stmt.level)
                else:
                    one = ast.Import(names=[alias])
                    self.imports[name] = (alias.name, None, 0)
                self._add(name, one)
            return
        if i == 0 and isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) \
                and isinstance(stmt.value.value, str):
            self._add(MODULE_DOC, stmt)
            return
        names = set()
        if isinstance(stmt, ast.Assign):
            for t in stmt.targets:
                _target_names(t, names)
        elif isinstance(stmt, (ast.AnnAssign, ast.AugAssign)):
            _target_names(stmt.target, names)
        elif isinstance(stmt, ast.Expr):
            call = stmt.value
            if isinstance(call, ast.Call):
                _target_names(call.func, names)     # X.update(...) mutates X
        else:
            for node in ast.walk(stmt):            # if / try / for / with at the top level
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                    names.add(node.id)
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    names.add(node.name)
        if not names:
            self._add(OTHER_STMTS, stmt)
        for name in names:
            self._add(name, stmt)

    def _env_class(self, cls):
        members = {}
        header = ast.ClassDef(name=cls.name, bases=cls.bases, keywords=cls.keywords, body=[],
                              decorator_list=cls.decorator_list)
        members.setdefault(HEADER, []).append(header)
        for stmt in cls.body:
            names = set()
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(stmt.name)
            elif isinstance(stmt, ast.Assign):
                for t in stmt.targets:
                    _target_names(t, names)
            elif isinstance(stmt, (ast.AnnAssign, ast.AugAssign)):
                _target_names(stmt.target, names)
            if not names:
                names.add("(docstring)" if isinstance(stmt, ast.Expr) and isinstance(
                    getattr(stmt, "value", None), ast.Constant) else OTHER_STMTS)
            for name in names:
                members.setdefault(name, []).append(stmt)
        self.env_classes[cls.name] = members
        for member, nodes in members.items():
            self._add("%s.%s" % (cls.name, member), _Member(cls.name, member, nodes))

    def dump(self, key):
        nodes = self.defs.get(key)
        if nodes is None:
            return None
        out = []
        for n in nodes:
            if isinstance(n, _Member):
                out.extend(ast.dump(x) for x in n.nodes)
            else:
                out.append(ast.dump(n))
        return "\n".join(out)

    def refs(self, key):
        """Keys of this module that the definition `key` reads, and notes on what it reads outside."""
        nodes = self.defs.get(key, [])
        out, notes = set(), set()
        for n in nodes:
            if isinstance(n, _Member):
                free, attrs = self._member_reads(n)
                for attr in attrs:
                    if attr in self.env_classes[n.cls]:
                        out.add("%s.%s" % (n.cls, attr))
                    else:
                        notes.add("%s.%s (inherited, not in this file)" % (n.cls, attr))
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                continue
            else:
                free, attrs = reads([n], receivers=tuple(self.env_classes))
                for attr in attrs:
                    for cls in self.env_classes:
                        if attr in self.env_classes[cls]:
                            out.add("%s.%s" % (cls, attr))
            for name in free:
                if name in self.env_classes:
                    out.add("%s.%s" % (name, HEADER))
                    notes.add("bare reference to env class %s (members not followed)" % name)
                elif name in self.defs:
                    out.add(name)
        return out, notes

    def _member_reads(self, member):
        receivers = {member.cls}
        nodes = []
        for stmt in member.nodes:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = stmt.args.posonlyargs + stmt.args.args
                if params:
                    receivers.add(params[0].arg)
                # read the method as a module-level function: class scope is not visible inside
                nodes.append(stmt)
            elif isinstance(stmt, ast.ClassDef) and not stmt.body:
                nodes.append(ast.Module(body=[ast.Expr(b) for b in stmt.bases + stmt.decorator_list]
                                        + [ast.Expr(k.value) for k in stmt.keywords], type_ignores=[]))
            else:
                nodes.append(stmt)
        return reads(nodes, receivers)

    def families_ordinary(self, cls):
        """(nodes of the "ordinary" entry of cls.families, problem or "")."""
        nodes = self.env_classes.get(cls, {}).get("families")
        if not nodes:
            return None, "the env class %s sets no families" % cls
        stmt = nodes[-1]
        value = getattr(stmt, "value", None)
        if isinstance(value, ast.Dict):
            for k, v in zip(value.keys, value.values):
                if isinstance(k, ast.Constant) and k.value == "ordinary":
                    return v, ""
            return None, "%s.families has no \"ordinary\" entry" % cls
        return None, "%s.families is not a dict literal" % cls


class _Member:
    def __init__(self, cls, name, nodes):
        self.cls, self.name, self.nodes = cls, name, nodes


# ---------------------------------------------------------------- comparing 1 file

def closure(module, roots):
    """{key: set(reason)} reachable from roots (key -> reason), and notes."""
    seen, notes = {}, set()
    todo = list(roots)
    while todo:
        key, why = todo.pop()
        if key not in module.defs:
            continue
        first = key not in seen
        seen.setdefault(key, set()).add(why)
        if not first:
            continue
        found, more = module.refs(key)
        notes |= more
        for k in sorted(found):
            todo.append((k, why))
    return seen, notes


def envs_roots(module):
    """Roots a and b of an envs/K.py module: [(key, reason)], problems."""
    roots, problems = [], []
    if not module.env_classes:
        problems.append("%s: no class defines make_policies" % module.path)
    for cls in module.env_classes:
        roots.append(("%s.make_policies" % cls, "a"))
        roots.append(("%s.%s" % (cls, HEADER), "a"))
        node, problem = module.families_ordinary(cls)
        if problem:
            problems.append("%s: %s" % (module.path, problem))
            if "families" in module.env_classes.get(cls, {}):
                roots.append(("%s.families" % cls, "b"))
            continue
        key = "%s.families[ordinary]" % cls
        module.defs[key] = [ast.Expr(node)]
        roots.append((key, "b"))
    return roots, problems


def heldout_roots(module):
    if "FAMILIES" not in module.defs:
        return [], ["%s: no FAMILIES" % module.path]
    return [("FAMILIES", "h")], []


def compare(old, new, roots_of):
    """Compare 2 versions of 1 file. Returns a dict (see report())."""
    roots_old, problems = roots_of(old)
    roots_new, problems_new = roots_of(new) if new is not None else ([], [])
    prot_old, notes = closure(old, roots_old)
    prot = {k: set(v) for k, v in prot_old.items()}
    if new is not None:
        prot_new, notes_new = closure(new, roots_new)
        notes |= notes_new
        for k, v in prot_new.items():
            prot.setdefault(k, set()).update(v)
    rows = []
    for key in sorted(prot, key=_sort_key):
        a = old.dump(key)
        b = new.dump(key) if new is not None else None
        if a is not None and b is not None:
            status = "identical" if a == b else "CHANGED"
        elif a is None:
            status = "ADDED"
        else:
            status = "MISSING"
        rows.append((status, key, "".join(sorted(prot[key]))))
    others = []
    if new is not None:
        for key in sorted(set(old.defs) | set(new.defs), key=_sort_key):
            if key in prot:
                continue
            a, b = old.dump(key), new.dump(key)
            if a != b:
                others.append("%s%s" % (key, "" if a and b else (" (added)" if b else " (removed)")))
    overlaps = set()
    for mod in ([old] if new is None else [old, new]):
        for key in mod.defs:
            if key in prot or key.endswith(".families"):
                # Cls.families: its "ordinary" entry is protected on its own as Cls.families[ordinary]
                continue
            found, _ = mod.refs(key)
            for k in found & set(prot):
                if k.endswith(HEADER) or k in mod.imports:
                    continue
                overlaps.add("%s is protected and also used by %s" % (k, key))
    for key in prot:
        member = key.split(".", 1)[1] if "." in key else ""
        if member in JUDGE_MEMBERS:
            overlaps.add("%s is a judge or text member that a protected definition reaches: "
                         "protected, so it cannot change in judge version 2" % key)
    imports = sorted("%s <- %s%s" % (k, "." * (old.imports[k][2]) + old.imports[k][0],
                                      "" if old.imports[k][1] is None else ".%s" % old.imports[k][1])
                     for k in prot if k in old.imports)
    return {"rows": rows, "others": others, "overlaps": sorted(overlaps), "notes": sorted(notes),
            "imports": imports, "problems": problems + problems_new,
            "follow": [(k, old.imports[k]) for k in prot if k in old.imports
                       and old.imports[k][2] == 0 and old.imports[k][0].split(".")[0] in FOLLOW_PACKAGES]}


def _sort_key(key):
    return (key.startswith("("), key.lower())


def compare_sources(old_source, new_source, path, kind):
    """kind "envs" or "heldout". new_source None means the working file is gone."""
    old = Module(old_source, path)
    new = Module(new_source, path) if new_source is not None else None
    return compare(old, new, envs_roots if kind == "envs" else heldout_roots)


def failed(result):
    return bool(result["problems"]) or any(status != "identical" for status, _, _ in result["rows"])


def follow_imports(result, commit, label):
    """Protect names a heldout module imports from envs/X.py: [(path, result)]."""
    out = []
    wanted = {}
    for name, (module, original, level) in result["follow"]:
        wanted.setdefault(module.replace(".", "/") + ".py", set()).add(original)
    for path, names in sorted(wanted.items()):
        old_source = source_at(commit, path)
        new_source = working_source(path)
        old = Module(old_source, path)
        new = Module(new_source, path) if new_source is not None else None
        roots = [(n, label) for n in sorted(names)]
        sub = compare(old, new, lambda m, r=roots: (r, []))
        sub["others"] = []    # that file is reported on its own, with its overlaps
        sub["overlaps"] = []
        out.append((path, sub))
    return out


# ---------------------------------------------------------------- report

def print_result(title, result, out):
    out("%s" % title)
    reasons = {"a": "make_policies", "b": "ordinary generators", "h": "held-out generators",
               "i": "imported by a held-out generator"}
    for problem in result["problems"]:
        out("  PROBLEM  %s" % problem)
    out("  protected definitions (%d):" % len(result["rows"]))
    for status, key, why in result["rows"]:
        out("    %-9s  %-48s  %s" % (status, key, ", ".join(reasons.get(c, c) for c in why)))
    if result["imports"]:
        out("  of which import bindings (the import line is protected; its target is not followed):")
        for line in result["imports"]:
            out("    %s" % line)
    out("  overlaps: %s" % ("none" if not result["overlaps"] else ""))
    for line in result["overlaps"]:
        out("    %s" % line)
    for line in result["notes"]:
        out("  note: %s" % line)
    if result["others"] is not None:
        out("  other definitions that changed (judge, text, metadata): %s"
            % (", ".join(result["others"]) if result["others"] else "none"))


def main(argv=None, out=print):
    parser = argparse.ArgumentParser(description="Check that frozen policies and generators did not change.")
    parser.add_argument("commit", help="commit holding the scripted policies and ordinary generators")
    parser.add_argument("--heldout", help="commit holding the held-out generators (heldout/)")
    args = parser.parse_args(argv)
    bad = False
    try:
        commit = resolve(args.commit)
        held_commit = resolve(args.heldout) if args.heldout else None
        out("Freeze check. SYNTHETIC repository; this reads source only. Hardware validation: pending.")
        out("policies and ordinary generators: envs/ at %s; held-out generators: %s; against the working tree"
            % (args.commit, ("heldout/ at %s" % args.heldout) if args.heldout else "not checked"))
        env_keys = keys_at(commit, "envs")
        held_keys = keys_at(held_commit, "heldout") if held_commit else []
        for key in sorted(set(env_keys) | set(working_keys("envs"))):
            out("")
            out("== %s ==" % key)
            path = "envs/%s.py" % key
            if key not in env_keys:
                out("%s: new since %s; nothing in it is frozen" % (path, args.commit))
                continue
            result = compare_sources(source_at(commit, path), working_source(path), path, "envs")
            if working_source(path) is None:
                result["problems"].append("%s is gone from the working tree" % path)
            print_result("%s against %s" % (path, args.commit), result, out)
            bad = bad or failed(result)
            if key in held_keys:
                hpath = "heldout/%s.py" % key
                hres = compare_sources(source_at(held_commit, hpath), working_source(hpath), hpath, "heldout")
                if working_source(hpath) is None:
                    hres["problems"].append("%s is gone from the working tree" % hpath)
                print_result("%s against %s" % (hpath, args.heldout), hres, out)
                bad = bad or failed(hres)
                for fpath, sub in follow_imports(hres, held_commit, "i"):
                    sub["others"] = None
                    print_result("%s against %s (names %s imports)" % (fpath, args.heldout, hpath), sub, out)
                    bad = bad or failed(sub)
        for key in held_keys:
            if key not in env_keys:
                out("")
                out("== %s ==" % key)
                out("heldout/%s.py has no envs/%s.py at %s" % (key, key, args.commit))
                bad = True
    except CheckError as err:
        out("CANNOT CHECK: %s" % err)
        return 2
    out("")
    out("This compares code only. A policy that parses the task text (a regular expression on the")
    out("observation's task) can still be affected by a text change: play it before and after.")
    out("result: %s" % ("FAIL: a protected definition changed, disappeared or was added" if bad
                        else "OK: every protected definition is identical"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

from regexcraft.plugin import RULES,compile_table,DEFAULT,CHARS
import random,re
starts,labels,rows=compile_table()
def match(text,rule):
    s=starts[rule]
    out=(0,"none")
    for i,c in enumerate(text,1):
        s=rows[s][c if c in CHARS else DEFAULT]
        if not s: break
        if s>0: out=(i,labels[s])
    return out
rng=random.Random(0)
patterns={k:re.compile(p) for k,(p,_) in RULES.items()}
for n in range(1000):
    t=''.join(rng.choices('1a=_/*+!-<>"\\ \t\n中',k=rng.randrange(19)))
    for rule in starts:
        want=(0,"none")
        for k,p in patterns.items():
            if rule not in ('match',k):continue
            for end in range(len(t),want[0],-1):
                if p.fullmatch(t[:end]):
                    want=(end,k)
                    break
        assert match(t,rule)==want,(t,rule,want,match(t,rule))
print(len(starts)*1000,"checks passed")

# Exercise generated lookup and dispatch commands, including explicit dead edges.
from types import SimpleNamespace
from regexcraft.plugin import beet_default

ctx = SimpleNamespace(data=SimpleNamespace(functions={}, function_tags={}))
beet_default(ctx)
table = {}
for line in ctx.data.functions["rc:init"].lines:
    if line.startswith("scoreboard players set "):
        _, _, _, player, objective, value = line.split()
        assert objective == "rc.dfa"
        table[player] = int(value)

def in_range(value, bounds):
    if ".." not in bounds:
        return value == int(bounds)
    low, high = bounds.split("..")
    return (not low or value >= int(low)) and (not high or value <= int(high))

def read_transition(state, char):
    from regexcraft.plugin import SPECIAL
    # Nonzero sentinels also check that missing edges cannot retain old scores.
    scores = {"#found": 99, "#next": 99}
    for macro in ctx.data.functions["rc:core/read"].lines:
        line = macro.removeprefix("$").replace("$(s)", str(state)).replace("$(c)", SPECIAL.get(char, char))
        prefix, command = line.split(" run ", 1)
        words = prefix.split()[1:]
        stores = []
        skip = False
        while words:
            if words[0] in ("if", "unless"):
                test, _, player, objective, _, bounds = words[:6]
                assert objective == "rc"
                passed = in_range(scores[player], bounds)
                if passed != (test == "if"):
                    skip = True
                    break
                words = words[6:]
            else:
                assert words[0] == "store" and words[2] == "score"
                stores.append((words[1], words[3]))
                words = words[5:]
        if skip:
            continue
        assert command.startswith("scoreboard players get ")
        player = command.split()[3]
        for mode, target in stores:
            scores[target] = int(player in table) if mode == "success" else table.get(player, 0)
    return scores["#next"]

checks = 0
for state, row in rows.items():
    for char in CHARS + [DEFAULT]:
        actual = read_transition(state, char)
        assert actual == row[char], (state, repr(char), row[char], actual)
        checks += 1
print(checks, "generated transition checks passed")

def dispatch_result(name, state):
    for line in ctx.data.functions[name].lines:
        if line.startswith("execute "):
            condition, command = line.split(" run ", 1)
            assert condition.startswith("execute if score #accept rc matches ")
            if not in_range(state, condition.split()[-1]):
                continue
        else:
            command = line
        assert command.startswith("return run ")
        command = command.removeprefix("return run ")
        if command.startswith("function ") and command != "function rc:core/paint_words":
            return dispatch_result(command.split()[1], state)
        return command

for state in [0, -1, min(labels)-1, max(labels)+1, *labels]:
    kind = dispatch_result("rc:core/kinds", state)
    color = dispatch_result("rc:core/color", state)
    if state not in labels:
        assert kind is None and color is None
        continue
    label = labels[state]
    assert kind == f'data modify storage rc:io kind set value "{label}"'
    expected = ('function rc:core/paint_words' if label == "identifier" else
                f'data modify storage rc:work part.color set value "#{RULES[label][1]}"')
    assert color == expected, (state, color, expected)
print("Generated kind/color dispatch checks passed")
